"""Télémétrie : état, journal. Ce qui n'a pas pu partir reste local et repart au prochain envoi."""
import json
import threading

from recherche_pc.nas import NASInjoignable, NASRefus
from recherche_pc.telemetrie import Telemetrie


class FauxClient:
    def __init__(self):
        self.etats, self.lots, self.hors_ligne = [], [], False

    def envoyer_etat(self, etat):
        if self.hors_ligne:
            raise NASInjoignable("hors ligne")
        self.etats.append(etat)

    def envoyer_evenements(self, lot):
        if self.hors_ligne:
            raise NASInjoignable("hors ligne")
        self.lots.append(lot)
        return len(lot)


def ecrire_journal(dossier, n):
    dossier.mkdir(parents=True, exist_ok=True)
    lignes = [json.dumps({"ts": f"2026-12-21T10:00:0{i}+00:00", "niveau": "info", "source": "acme",
                          "texte": f"ligne {i}"}) for i in range(n)]
    (dossier / "journal.jsonl").write_text("\n".join(lignes) + "\n", encoding="utf-8")


def test_etat_envoye_avec_la_source_en_cours(tmp_path):
    client = FauxClient()
    etat = {"mode": "leger", "ollama": None, "passage": {"id": 1000}, "source": "acme",
            "url": "https://acme.example/1", "sources": {"acme": {"etat": "en cours"}}}
    assert Telemetrie(client, tmp_path).pousser_etat(etat) is True
    envoye = client.etats[0]
    assert envoye["source_courante"] == "acme" and envoye["passage_id"] == 1000
    assert envoye["sources"] == [{"id": "acme", "etat": "en cours"}]


def test_etat_hors_ligne_renvoie_faux_sans_lever(tmp_path):
    client = FauxClient()
    client.hors_ligne = True
    assert Telemetrie(client, tmp_path).pousser_etat({"mode": "leger", "sources": {}}) is False


def test_journal_envoye_une_fois_puis_repris(tmp_path):
    ecrire_journal(tmp_path, 3)
    client = FauxClient()
    t = Telemetrie(client, tmp_path)
    assert t.pousser_journal() == 3
    assert t.pousser_journal() == 0
    assert [e["texte"] for e in client.lots[0]] == ["ligne 0", "ligne 1", "ligne 2"]


def test_journal_hors_ligne_repart_plus_tard(tmp_path):
    ecrire_journal(tmp_path, 2)
    client = FauxClient()
    client.hors_ligne = True
    t = Telemetrie(client, tmp_path)
    assert t.pousser_journal() == 0
    client.hors_ligne = False
    assert t.pousser_journal() == 2


def test_journal_elague_sans_perdre_ce_qui_n_est_pas_parti(tmp_path, monkeypatch):
    import recherche_pc.telemetrie as t
    monkeypatch.setattr(t, "JOURNAL_GARDE", 2)
    ecrire_journal(tmp_path, 9)
    client = FauxClient()
    tel = Telemetrie(client, tmp_path)
    tel._ecrire_marque(5)
    tel.elaguer()
    assert tel.pousser_journal() == 4 and client.lots[0][0]["texte"] == "ligne 5"
