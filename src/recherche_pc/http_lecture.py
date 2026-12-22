"""Règles robots.txt et données structurées (JSON-LD) d'une page."""
from __future__ import annotations

import json
import re
from urllib.parse import urlsplit

from recherche_pc import USER_AGENT

_JSON_LD = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.DOTALL | re.IGNORECASE)


def autorise(robots_txt: str, url: str) -> bool:
    """RFC 9309 : groupe du programme sinon « * », règle la plus longue gagne, jokers * et $, Allow à égalité."""
    groupes: dict[str, list[tuple[bool, str]]] = {}
    agents: list[str] = []
    dans_les_regles = False
    for ligne in robots_txt.lstrip("\ufeff").splitlines():
        cle, sep, valeur = ligne.split("#")[0].partition(":")
        cle, valeur = cle.strip().lower(), valeur.strip()
        if not sep:
            continue
        if cle == "user-agent":
            if dans_les_regles:
                agents, dans_les_regles = [], False
            agents.append(valeur.lower())
            groupes.setdefault(valeur.lower(), [])
        elif cle in ("allow", "disallow"):
            dans_les_regles = True
            for agent in agents:
                if valeur:
                    groupes[agent].append((cle == "allow", valeur))
    nom = USER_AGENT.split("/")[0].lower()
    regles = groupes.get(nom, groupes.get("*", []))
    parties = urlsplit(url)
    chemin = (parties.path or "/") + (f"?{parties.query}" if parties.query else "")
    applicables = []
    for permet, motif in regles:
        expression = re.escape(motif).replace(r"\*", ".*")
        if expression.endswith(r"\$"):
            expression = expression[:-2] + "$"
        if re.match(expression, chemin):
            applicables.append((len(motif), permet))
    return max(applicables)[1] if applicables else True


def _objets(node) -> list[dict]:
    if isinstance(node, list):
        return [x for n in node for x in _objets(n)]
    if isinstance(node, dict):
        if "@graph" in node:
            return _objets(node["@graph"])
        return [node]
    return []


def jobpostings(html: str) -> list[dict]:
    trouvees: list[dict] = []
    for bloc in _JSON_LD.findall(html):
        try:
            donnees = json.loads(bloc, strict=False)
        except json.JSONDecodeError:
            continue
        for o in _objets(donnees):
            type_ = o.get("@type")
            types = type_ if isinstance(type_, list) else [type_]
            if "JobPosting" in types:
                trouvees.append(o)
    return trouvees
