import pytest

from recherche_pc.mode import choisir_mode


@pytest.mark.parametrize("demande, chromium, attendu", [
    ("auto", True, "complet"), ("auto", False, "leger"), ("complet", False, "leger"), ("leger", True, "leger")])
def test_mode_selon_chromium(demande, chromium, attendu):
    assert choisir_mode(demande, chromium) == attendu


def test_demande_inconnue_leve_erreur():
    with pytest.raises(ValueError):
        choisir_mode("rapide", True)
