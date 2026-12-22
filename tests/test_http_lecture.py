from pathlib import Path

from recherche_pc.http_lecture import autorise, jobpostings

FIX = Path(__file__).parent / "fixtures"


def test_robots_interdit_le_chemin_disallow():
    robots = "User-agent: *\nDisallow: /prive\n"
    assert autorise(robots, "https://ex.com/prive/x") is False
    assert autorise(robots, "https://ex.com/offres/1") is True


def test_jobposting_json_ld_lu():
    html = (FIX / "offre.html").read_text(encoding="utf-8")
    trouvees = jobpostings(html)
    assert len(trouvees) == 1
    assert trouvees[0]["datePosted"] == "2026-12-20T08:00:00+01:00"


def test_robots_jokers_et_regle_la_plus_precise():
    robots = "User-agent: *\nAllow: /*/careers\nDisallow: /*/careers/*qtvc=\nDisallow: /\n"
    assert autorise(robots, "https://ex.com/fr_FR/careers/SearchJobs") is True
    assert autorise(robots, "https://ex.com/fr_FR/careers/x?qtvc=1") is False
    assert autorise(robots, "https://ex.com/autre") is False


def test_robots_groupe_du_programme_prioritaire():
    robots = "User-agent: *\nDisallow: /\n\nUser-agent: recherche-pc\nDisallow: /prive\n"
    assert autorise(robots, "https://ex.com/offres") is True
