import pytest

from recherche_pc.config import ConfigError, charger_config


def ecrire(tmp_path, contenu):
    f = tmp_path / "config.json"
    f.write_text(contenu, encoding="utf-8")
    return f


def test_cle_manquante_leve_erreur(tmp_path):
    with pytest.raises(ConfigError):
        charger_config(ecrire(tmp_path, '{"nas_url": "https://nas.example"}'))


def test_bom_windows_accepte(tmp_path):
    f = tmp_path / "config.json"
    f.write_bytes('\ufeff{"nas_url": "https://x", "cle_pc": "k"}'.encode("utf-8"))
    assert charger_config(f).cle_pc == "k"


def test_mode_par_defaut_auto(tmp_path):
    cfg = charger_config(ecrire(tmp_path, '{"nas_url": "https://x/", "cle_pc": "k"}'))
    assert cfg.mode == "auto"
    assert cfg.nas_url == "https://x"


def test_mode_inconnu_leve_erreur(tmp_path):
    with pytest.raises(ConfigError):
        charger_config(ecrire(tmp_path, '{"nas_url": "https://x", "cle_pc": "k", "mode": "rapide"}'))


def test_dossier_donnees_relatif_au_fichier(tmp_path):
    cfg = charger_config(ecrire(tmp_path, '{"nas_url": "https://x", "cle_pc": "k"}'))
    assert cfg.dossier_donnees == tmp_path / "donnees"
