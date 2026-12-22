from datetime import datetime
from zoneinfo import ZoneInfo

from recherche_pc.offre import SEUIL_DESCRIPTION_PARTIELLE, Offre, completer_drapeaux, cle_identite, valider

PARIS = ZoneInfo("Europe/Paris")


def offre(**surcharge):
    base = dict(source="francetravail", source_id="123", intitule="Ingénieur calcul", entreprise="Acme",
                description="x" * 300, url="https://ex.com/offres/123", lieu="Toulouse",
                publie_le="2026-12-20T08:30:00+01:00")
    base.update(surcharge)
    return Offre(**base)


def test_url_vide_est_une_erreur():
    assert any("url" in e for e in valider(offre(url="")))


def test_url_sans_http_est_une_erreur():
    assert valider(offre(url="ftp://x"))


def test_description_vide_est_une_erreur():
    assert any("description" in e for e in valider(offre(description="")))


def test_champ_obligatoire_vide_est_une_erreur():
    assert any("intitule" in e for e in valider(offre(intitule="  ")))


def test_description_courte_est_partielle_mais_valide():
    o = completer_drapeaux(offre(description="x" * 50))
    assert valider(o) == [] and o.description_partielle is True


def test_description_longue_non_partielle():
    assert completer_drapeaux(offre(description="x" * SEUIL_DESCRIPTION_PARTIELLE)).description_partielle is False


def test_meme_offre_deux_sources_cles_differentes():
    a, b = offre(source="A"), offre(source="B")
    assert cle_identite(a) != cle_identite(b)


def test_cle_identite_format():
    assert cle_identite(offre()) == "francetravail:123"
