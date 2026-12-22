from datetime import date

import pytest

from recherche_pc.annonce import en_france, lire_date, texte_html


@pytest.mark.parametrize("texte", ["2026-12-21T05:00:00.000+0000", "2026/12/21", "21/12/2026", "21-12-2026", "21 Dec 2026",
                                   "21 décembre 2026", "Mon Dec 21 02:00:00 UTC 2026"])
def test_formats_de_date(texte):
    assert lire_date(texte).date() == date(2026, 12, 21)


@pytest.mark.parametrize("texte", ["", None, "hier", "2026-13-45"])
def test_date_illisible(texte):
    assert lire_date(texte) is None


def test_pays():
    assert en_france("FR") and en_france("France") and en_france("Guyane française") and en_france({"name": "France"})
    assert en_france("Germany") is False and en_france("") is None and en_france(None) is None


def test_texte_html_decode_le_html_echappe():
    assert texte_html("&lt;p&gt;Bonjour&amp;nbsp;à tous&lt;/p&gt;&lt;ul&gt;&lt;li&gt;SQL&lt;/li&gt;&lt;/ul&gt;") == "Bonjour à tous\n\n- SQL"
