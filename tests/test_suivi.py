import json
from datetime import datetime, timedelta, timezone

from recherche_pc.rapport import ResultatSource
from recherche_pc.suivi import Suivi, lire_etat

T0 = datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc)


class Horloge:
    def __init__(self):
        self.t = T0

    def __call__(self):
        return self.t


def test_etat_ecrit_et_relu(tmp_path):
    h = Horloge()
    s = Suivi(tmp_path, horloge=h)
    s.mode("leger", "https://nas.example", None)
    s.nas(True)
    etat = lire_etat(tmp_path, horloge=h)["etat"]
    assert etat["mode"] == "leger"
    assert etat["nas"]["ok"] is True
    assert etat["nas"]["dernier_contact"] == "2026-12-21T10:00:00+00:00"


def test_passage_source_url_et_fin(tmp_path):
    h = Horloge()
    s = Suivi(tmp_path, horloge=h)
    s.passage_debut("p1", "complet")
    s.source_debut("acme")
    s.avance("acme", "https://acme.example/offres/1", ResultatSource("acme", "en cours", nouvelles=1))
    s._ecrire()
    e = lire_etat(tmp_path, horloge=h)["etat"]
    assert e["passage"]["etat"] == "en_cours"
    assert e["source"] == "acme"
    assert e["url"] == "https://acme.example/offres/1" and e["sources"]["acme"]["nouvelles"] == 1
    s.source_fin("acme", "complète", {"nouvelles": 2})
    s.passage_fin("termine")
    e = lire_etat(tmp_path, horloge=h)["etat"]
    assert e["sources"]["acme"]["etat"] == "complète"
    assert e["sources"]["acme"]["nouvelles"] == 2
    assert e["passage"]["etat"] == "termine"
    assert e["url"] is None


def test_journal_en_lignes_json(tmp_path):
    s = Suivi(tmp_path, horloge=Horloge())
    s.noter("erreur", "NAS injoignable")
    s.noter("info", "fin", "acme")
    lignes = [json.loads(x) for x in (tmp_path / "journal.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [l["niveau"] for l in lignes] == ["erreur", "info"]
    assert lignes[1]["source"] == "acme"


def test_vivant_seulement_si_mis_a_jour_recemment(tmp_path):
    h = Horloge()
    Suivi(tmp_path, horloge=h).mode("leger", "https://n", None)
    h.t = T0 + timedelta(seconds=60)
    assert lire_etat(tmp_path, horloge=h)["vivant"] is True
    h.t = T0 + timedelta(seconds=130)
    assert lire_etat(tmp_path, horloge=h)["vivant"] is False


def test_sans_fichier_pas_d_etat(tmp_path):
    r = lire_etat(tmp_path / "vide", horloge=Horloge())
    assert r["etat"] is None and r["vivant"] is False and r["journal"] == []


def test_dernier_passage_retrouve_au_demarrage(tmp_path):
    s = Suivi(tmp_path, horloge=Horloge())
    s.passage_debut("p1", "complet")
    s.sources_prevues(["acme", "beta"])
    s.source_debut("acme")
    apres = Suivi(tmp_path, horloge=Horloge(), reprendre=True).etat          # programme coupé net pendant le passage
    assert apres["passage"]["etat"] == "arrete" and apres["passage"]["fin"]
    assert apres["sources"]["acme"]["etat"] == "incomplète"
