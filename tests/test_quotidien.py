"""Passage quotidien, durée utile et champs Talentsoft."""
import json
from datetime import datetime, timezone

import pytest

from recherche_pc.controleur import Controleur
from recherche_pc.fenetre import debut_de_collecte
from recherche_pc.lecteurs import _champs_talentsoft
from recherche_pc.memoire import Memoire
from recherche_pc.nas import NASInjoignable
from recherche_pc.passage import _duree_utile
from recherche_pc.quotidien import DELAI_DEMARRAGE, Quotidien

MIDI = datetime(2026, 12, 22, 11, 0, tzinfo=timezone.utc)


def quotidien(tmp_path, dernier=None, maintenant=MIDI, ecoule=DELAI_DEMARRAGE):
    if dernier:
        (tmp_path / "rapports").mkdir(exist_ok=True)
        (tmp_path / "rapports" / "passage-en-cours.json").write_text(json.dumps({"debut": dernier}), encoding="utf-8")
    temps = iter([0.0] + [ecoule] * 9)
    return Quotidien(tmp_path, horloge=lambda: maintenant, chrono=lambda: next(temps))


def test_du_une_seule_fois_par_jour(tmp_path):
    q = quotidien(tmp_path, "2026-12-21T10:00:00+00:00")
    assert q() is True and q() is False


def test_pas_du_si_deja_fait_aujourd_hui(tmp_path):
    assert quotidien(tmp_path, "2026-12-22T06:00:00+00:00")() is False


def test_le_jour_est_celui_de_paris(tmp_path):
    assert quotidien(tmp_path, "2026-12-21T23:30:00+00:00")() is False      # 0 h 30 le 22 à Paris


def test_du_au_tout_premier_lancement_mais_pas_des_la_premiere_minute(tmp_path):
    assert quotidien(tmp_path)() is True
    assert quotidien(tmp_path, ecoule=5)() is False


class Client:
    def __init__(self, jours=None):
        self.jours = jours

    def lire_jours(self):
        if isinstance(self.jours, Exception):
            raise self.jours
        return self.jours

    def lire_commandes(self):
        return []


class Telemetrie:
    def pousser_etat(self, etat):
        pass

    def pousser_journal(self):
        pass


def test_le_controleur_ne_lance_pas_deux_passages(tmp_path):
    ctrl = Controleur(Client(), Telemetrie(), lambda a, s: (a.wait(5), (0, ""))[1])
    assert ctrl.lancer_seul() is True and ctrl.lancer_seul() is False
    ctrl._arret.set()
    ctrl._fil.join(5)


def test_duree_utile_donnee_par_le_nas_puis_gardee(tmp_path):
    m = Memoire(tmp_path / "m.db")
    assert _duree_utile(Client(2), m) == 2
    assert _duree_utile(Client(NASInjoignable("x")), m) == 2
    assert _duree_utile(Client(None), m) == 14          # NAS d'avant : durée d'origine
    assert _duree_utile(Client(90), m) == 14


def test_duree_allongee_les_anciennes_redeviennent_utiles(tmp_path):
    m = Memoire(tmp_path / "m.db")
    m.duree(2, 14)
    m.retenir("s", ["a"], "ancienne")
    m.retenir("s", ["b"], "envoyée")
    m.duree(2, 14)
    assert m.connues("s") == {"a", "b"}
    m.duree(7, 14)
    assert m.connues("s") == {"b"}


def test_debut_garde_un_jour_de_marge():
    assert debut_de_collecte(MIDI, 2).date().isoformat() == "2026-12-20"
    assert debut_de_collecte(MIDI).date().isoformat() == "2026-12-08"


@pytest.mark.parametrize("valeurs, ordre, attendu", [
    (["CDI", "Vélizy"], None, {"contrat": "CDI", "lieu": "Vélizy"}),
    (["CDI"], None, {"contrat": "CDI", "lieu": ""}),
    (["Italie", "TORINO", "GEODIS RT"], ["pays", "lieu", "entreprise"], {"pays": "Italie", "lieu": "TORINO", "entreprise": "GEODIS RT"}),
    (["CDI", "Essonne (91)", "Saclay"], ["contrat", "departement", "lieu"], {"contrat": "CDI", "lieu": "Saclay", "code_postal": "91000"}),
    (["Rueil Malmaison", "CDD"], ["lieu", "contrat"], {"contrat": "CDD", "lieu": "Rueil Malmaison"})])
def test_champs_talentsoft(valeurs, ordre, attendu):
    assert _champs_talentsoft(valeurs, ordre) == attendu


def frequence(tmp_path, n, dernier, maintenant=MIDI, nom="dernier-passage.json", **plus):
    (tmp_path / "rapports").mkdir(exist_ok=True)
    (tmp_path / "rapports" / nom).write_text(json.dumps({"debut": dernier, **plus}), encoding="utf-8")
    temps = iter([0.0] + [DELAI_DEMARRAGE] * 9)
    return Quotidien(tmp_path, horloge=lambda: maintenant, chrono=lambda: next(temps), frequence=lambda: n)


def test_plusieurs_passages_par_jour(tmp_path):
    q = frequence(tmp_path, 4, "2026-12-22T05:30:00+00:00")
    assert q.prochain() == "2026-12-22T11:30:00+00:00" and q() is False
    assert frequence(tmp_path, 4, "2026-12-22T04:59:00+00:00")() is True


def test_a_la_demande_seulement(tmp_path):
    q = frequence(tmp_path, 0, "2026-12-01T05:30:00+00:00")
    assert q() is False and q.prochain() is None


def test_relire_quelques_sites_ne_compte_pas(tmp_path):
    assert frequence(tmp_path, 1, "2026-12-22T09:00:00+00:00", nom="passage-en-cours.json", cible=3)() is True
    assert frequence(tmp_path, 1, "2026-12-22T09:00:00+00:00").prochain() == "2026-12-22T23:00:00+00:00"      # minuit à Paris
