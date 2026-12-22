import io
import re
import zipfile
from pathlib import Path

from scripts.construire_paquet import construire

RACINE = Path(__file__).resolve().parents[1]


def roue_factice(dossier: Path) -> None:
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as w:
        w.writestr("httpx/__init__.py", "__version__ = '0.27.0'\n")
        w.writestr("httpx-0.27.0.dist-info/METADATA", "Name: httpx\n")
    (dossier / "httpx-0.27.0-py3-none-any.whl").write_bytes(tampon.getvalue())


def projet_factice(tmp_path):
    racine = tmp_path / "projet"
    (racine / "src" / "recherche_pc").mkdir(parents=True)
    (racine / "src" / "recherche_pc" / "__init__.py").write_text("x = 1\n", encoding="utf-8")
    (racine / "config.local.json").write_text('{"cle_pc": "SECRET-TEST"}', encoding="utf-8")
    (racine / "config.exemple.json").write_text('{"cle_pc": "A-REMPLIR"}', encoding="utf-8")
    (racine / "lancer.bat").write_text("@echo off\n", encoding="utf-8")
    python = tmp_path / "python"
    python.mkdir()
    (python / "python.exe").write_bytes(b"MZ")
    (python / "python312._pth").write_text("python312.zip\n.\n#import site\n", encoding="utf-8")
    wheels = tmp_path / "wheels"
    wheels.mkdir()
    roue_factice(wheels)
    return racine, python, wheels


def test_archive_sans_config_locale_ni_cle(tmp_path):
    racine, python, wheels = projet_factice(tmp_path)
    sortie = construire(tmp_path / "out" / "recherche-pc.zip", python, wheels, racine=racine)
    with zipfile.ZipFile(sortie) as z:
        noms = z.namelist()
        assert "config.local.json" not in noms
        assert "src/recherche_pc/__init__.py" in noms
        assert "python/python.exe" in noms
        for nom in noms:
            assert b"SECRET-TEST" not in z.read(nom)


def test_roues_decompressees_dans_site_packages(tmp_path):
    racine, python, wheels = projet_factice(tmp_path)
    sortie = construire(tmp_path / "recherche-pc.zip", python, wheels, racine=racine)
    with zipfile.ZipFile(sortie) as z:
        assert "python/Lib/site-packages/httpx/__init__.py" in z.namelist()


def test_pth_active_site_et_pointe_sur_src(tmp_path):
    racine, python, wheels = projet_factice(tmp_path)
    sortie = construire(tmp_path / "recherche-pc.zip", python, wheels, racine=racine)
    with zipfile.ZipFile(sortie) as z:
        pth = z.read("python/python312._pth").decode("utf-8")
    assert "\nimport site" in pth
    assert "..\\src" in pth


def test_lancer_bat_sans_chemin_absolu():
    contenu = (RACINE / "lancer.bat").read_text(encoding="utf-8")
    assert re.search(r"[A-Za-z]:\\", contenu) is None
    assert "-m recherche_pc run" in contenu
    assert all(ord(c) < 128 for c in contenu)  # cmd lit mal les octets accentués

