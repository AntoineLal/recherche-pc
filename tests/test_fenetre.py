from datetime import datetime
from zoneinfo import ZoneInfo

from recherche_pc.fenetre import debut_de_collecte

PARIS = ZoneInfo("Europe/Paris")


def test_deux_semaines_a_minuit_heure_de_paris():
    attendu = datetime(2026, 12, 7, 0, 0, tzinfo=PARIS)
    assert debut_de_collecte(datetime(2026, 12, 21, 10, 0, tzinfo=PARIS)) == attendu
    # 23 h 30 UTC le 20 = 0 h 30 le 21 à Paris
    assert debut_de_collecte(datetime(2026, 12, 20, 23, 30, tzinfo=ZoneInfo("UTC"))) == attendu
