from recherche_pc.file_locale import FileLocale
from recherche_pc.offre import Offre
from datetime import datetime
from zoneinfo import ZoneInfo


def lot(n):
    return [Offre(source="s", source_id=str(i), intitule=f"poste {i}", entreprise="E", description="d" * 300,
                  url=f"https://ex.com/{i}", publie_le="2026-12-20T08:30:00+01:00") for i in range(n)]


def test_ajouter_puis_lister_dans_l_ordre(tmp_path):
    f = FileLocale(tmp_path)
    a = f.ajouter(lot(1))
    b = f.ajouter(lot(2))
    assert f.lots() == [a, b]


def test_relecture_par_une_nouvelle_instance(tmp_path):
    chemin = FileLocale(tmp_path).ajouter(lot(2))
    assert FileLocale(tmp_path).lire(chemin) == lot(2)


def test_retirer_un_seul_lot(tmp_path):
    f = FileLocale(tmp_path)
    a = f.ajouter(lot(1))
    f.ajouter(lot(1))
    f.retirer(a)
    assert len(f.lots()) == 1


def test_file_vide(tmp_path):
    assert FileLocale(tmp_path).lots() == []
