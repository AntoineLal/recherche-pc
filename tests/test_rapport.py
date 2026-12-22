from datetime import date

from recherche_pc.rapport import ResultatSource, donnees, rediger

JOUR = date(2026, 12, 21)


def test_source_incomplete_interdit_tout_est_couvert():
    texte = rediger("complet", [ResultatSource("ft", "complète", nouvelles=3),
                                ResultatSource("apec", "incomplète", motif="pagination coupée")], JOUR)
    assert "tout est couvert" not in texte.lower()
    assert "incomplète" in texte


def test_source_non_lue_apparait_dans_l_en_tete():
    texte = rediger("leger", [ResultatSource("site-js", "non lue (mode léger)")], JOUR)
    entete = texte.split("## Sources")[0]
    assert "site-js" in entete and "Sources non lues" in entete
    assert "leger" in entete


def test_toutes_complètes_le_dit_et_totaux_justes():
    texte = rediger("complet", [ResultatSource("a", "complète", nouvelles=2, listees=5),
                                ResultatSource("b", "complète", nouvelles=4, listees=6)], JOUR)
    assert "Tout est couvert" in texte
    assert "nouvelles : 6" in texte


def test_aucune_source_ne_dit_pas_tout_est_couvert():
    texte = rediger("leger", [], JOUR)
    assert "Tout est couvert" not in texte
    assert "Aucune source active" in texte


def test_donnees_json_contient_les_sources():
    d = donnees("complet", [ResultatSource("a", "bloquée", motif="captcha")], JOUR)
    assert d["mode"] == "complet"
    assert d["sources"][0]["etat"] == "bloquée"
    assert d["jour"] == "2026-12-21"
