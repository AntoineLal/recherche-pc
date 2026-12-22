"""Une annonce trouvée dans une liste : ce qu'on en sait avant d'ouvrir sa page."""
from __future__ import annotations

import html as html_lib
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime

from recherche_pc.fenetre import PARIS

_FRANCE = {"fr", "fra", "france", "gp", "guadeloupe", "mq", "martinique", "gf", "guyane", "guyane francaise", "re",
           "la reunion", "reunion", "yt", "mayotte", "monaco", "mc", "nc", "nouvelle caledonie", "pf",
           "polynesie francaise", "french guiana", "new caledonia", "french polynesia"}
_MOIS = {nom: n for n, noms in enumerate(
    ["janvier january jan janv", "février february feb févr", "mars march mar", "avril april apr avr", "mai may",
     "juin june jun", "juillet july jul juil", "août august aug", "septembre september sep sept",
     "octobre october oct", "novembre november nov", "décembre december dec déc"], start=1) for nom in noms.split()}


@dataclass
class Annonce:
    url: str
    cle: str = ""                       # ce que la mémoire retient ; l'adresse par défaut
    intitule: str = ""
    lieu: str = ""
    pays: str = ""
    contrat: str = ""
    entreprise: str = ""
    publie_le: datetime | None = None
    description: str = ""               # déjà connue : inutile d'ouvrir la page
    source_id: str = ""
    code_postal: str = ""
    page: str = ""                      # adresse à lire, si ce n'est pas celle que l'on montre (interfaces JSON)
    ville_url: str = ""                 # ville lue dans l'adresse, quand la liste ne donne pas le pays

    def __post_init__(self):
        self.cle = self.cle or self.url


def replier(t: str) -> str:
    t = unicodedata.normalize("NFD", t or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def en_france(pays) -> bool | None:
    """True, False, ou None si le pays n'est pas donné."""
    if isinstance(pays, dict):
        pays = pays.get("name") or pays.get("addressCountry") or ""
    nom = replier(str(pays or ""))
    return None if not nom else nom in _FRANCE


def lire_date(t: str | None) -> datetime | None:
    """Les formats de date rencontrés sur les sites : 2026-12-21…, 2026/12/21, 22/12/2026, 22 Dec 2026, Tue Dec 22 … 2026."""
    t = (t or "").strip()
    if not t:
        return None
    m = re.match(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", t)
    if m:
        a, mois, j = int(m[1]), int(m[2]), int(m[3])
    elif m := re.match(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", t):
        a, mois, j = int(m[3]), int(m[2]), int(m[1])
    elif (m := re.match(r"(\d{1,2})(?:er)? ([^\W\d]+)\.? (\d{4})", t)) and m[2].lower() in _MOIS:
        a, mois, j = int(m[3]), _MOIS[m[2].lower()], int(m[1])
    elif (m := re.match(r"\w{3} (\w{3}) (\d{1,2}) .*?(\d{4})$", t)) and m[1].lower() in _MOIS:
        a, mois, j = int(m[3]), _MOIS[m[1].lower()], int(m[2])
    else:
        return None
    try:
        return datetime(a, mois, j, tzinfo=PARIS)
    except ValueError:
        return None


def texte_html(html: str) -> str:
    """Texte lisible d'un morceau de HTML, lignes gardées ; décode aussi le HTML échappé (une ou deux fois)."""
    for _ in range(2):
        if re.search(r"&lt;/?\w|&amp;(?:lt|nbsp|amp|#)", html):
            html = html_lib.unescape(html)
    html = re.sub(r"<(script|style|noscript)[\s>].*?</\1>", " ", html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r"<li[^>]*>", "\n- ", html, flags=re.IGNORECASE)
    html = re.sub(r"<(?:br|/p|/div|/li|/ul|/h\d|/tr)[^>]*>", "\n", html, flags=re.IGNORECASE)
    t = html_lib.unescape(re.sub(r"<[^>]+>", " ", html)).replace("\xa0", " ").replace("\u200b", "")
    lignes = [re.sub(r"[ \t\r\f\v]+", " ", x).strip() for x in t.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lignes)).strip()


def ligne_html(html: str) -> str:
    return " ".join(texte_html(html).split())
