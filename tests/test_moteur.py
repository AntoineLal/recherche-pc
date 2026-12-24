"""Le moteur : relié, lancé et arrêté d'ici ou du NAS, relancé si la clé change, honnête quand le NAS ne répond pas."""
import json
import time

import pytest

from recherche_pc import moteur as m
from recherche_pc.file_locale import FileLocale
from recherche_pc.nas import NASInjoignable, NASRefus, ReponseDepot
from recherche_pc.offre import Offre
from recherche_pc.suivi import lire_etat


class FauxNAS:
    def __init__(self):
        self.erreur, self.etats, self.commandes, self.reponses, self.offres, self.cles = None, [], [], [], [], []

    def __call__(self, url, cle):
        self.cles.append(cle)
        return self

    def _joindre(self):
        if self.erreur:
            raise self.erreur

    def lire_commandes(self):
        self._joindre()
        prises, self.commandes = self.commandes, []
        return prises

    def repondre_commande(self, id, statut, resultat=""):
        self.reponses.append((id, statut))

    def envoyer_etat(self, etat):
        self._joindre()
        self.etats.append(etat)

    def envoyer_evenements(self, lot):
        self._joindre()
        return len(lot)

    def deposer(self, lot):
        self._joindre()
        self.offres += lot
        return ReponseDepot(len(lot), 0)


def attendre(condition, delai=8):
    fin = time.monotonic() + delai
    while not condition():
        assert time.monotonic() < fin, "trop long"
        time.sleep(0.02)


@pytest.fixture
def monde(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "choisir_mode", lambda demande: "leger")
    config = tmp_path / "config.local.json"
    config.write_text(json.dumps({"nas_url": "https://nas.example", "cle_pc": "k1", "passages_par_jour": 0}), encoding="utf-8")
    nas, passages = FauxNAS(), []

    def passage(cfg, mode, arret, suivi, sites):
        passages.append(sites)
        suivi.passage_debut("1", "leger")
        arret.wait(10)
        suivi.passage_fin("arrete" if arret.is_set() else "termine", 3, 2)
        return 0, "fini"
    moteur = m.Moteur(config, passage=passage, client_factory=nas)
    moteur.demarrer()
    yield moteur, nas, passages, config
    moteur.arreter()


def test_lancer_et_arreter_depuis_la_fenetre(monde):
    moteur, nas, passages, _ = monde
    attendre(lambda: moteur.resume()["pret"])
    assert moteur.lancer(["orange"]) == ""
    assert "déjà" in moteur.lancer()
    attendre(lambda: passages == [["orange"]])
    assert moteur.resume()["en_cours"]
    assert moteur.arreter_passage() == ""
    attendre(lambda: not moteur.resume()["en_cours"])
    assert "Aucune" in moteur.arreter_passage()


def test_commande_du_nas_avec_ses_sites(monde):
    moteur, nas, passages, _ = monde
    nas.commandes = [{"id": 4, "action": "lancer", "sites": ["axa"]}]
    moteur.verifier_nas()
    attendre(lambda: passages == [["axa"]])
    moteur.arreter_passage()
    attendre(lambda: (4, "faite") in nas.reponses)


def test_l_etat_porte_la_fiche_et_reste_vivant_au_repos(monde, tmp_path):
    moteur, nas, _, _ = monde
    attendre(lambda: nas.etats)
    assert nas.etats[0]["machine"]["nom"] and nas.etats[0]["auto"] == 0 and nas.etats[0]["a_relire"] == []
    e = lire_etat(tmp_path / "donnees")
    assert e["vivant"] and e["etat"]["nas"]["ok"] is True and e["etat"]["passage"] is None


def test_nas_injoignable_ou_cle_refusee_sont_dits(monde, tmp_path):
    moteur, nas, _, _ = monde
    attendre(lambda: moteur.resume()["pret"])
    etat = lambda: lire_etat(tmp_path / "donnees")["etat"]["nas"]
    nas.erreur = NASInjoignable("x")
    moteur.verifier_nas()
    attendre(lambda: etat()["ok"] is False)
    assert etat()["cle_refusee"] is False
    nas.erreur = NASRefus(401)
    moteur.verifier_nas()
    attendre(lambda: etat()["cle_refusee"])
    assert moteur.lancer() == ""            # la recherche reste possible : les offres attendent sur le PC


def test_offres_en_attente_renvoyees_sans_passage(monde, tmp_path):
    moteur, nas, _, _ = monde
    attendre(lambda: moteur.resume()["pret"])
    file = FileLocale(tmp_path / "donnees" / "file")
    file.ajouter([Offre("acme", "1", "I", "E", "d" * 300, "https://a.example/1", "Paris", "2026-12-24")])
    assert file.offres() == 1
    moteur.verifier_nas()
    attendre(lambda: file.offres() == 0)
    assert len(nas.offres) == 1


def test_cle_changee_puis_pc_delie(monde):
    moteur, nas, _, config = monde
    attendre(lambda: nas.cles == ["k1"])
    config.write_text(json.dumps({"nas_url": "https://nas.example", "cle_pc": "k2", "passages_par_jour": 0}), encoding="utf-8")
    moteur.config_changee()
    attendre(lambda: nas.cles == ["k1", "k2"] and moteur.resume()["pret"])
    config.write_text(json.dumps({"nas_url": "https://nas.example"}), encoding="utf-8")
    moteur.config_changee()
    attendre(lambda: not moteur.resume()["pret"])
    assert "relié" in moteur.lancer()
