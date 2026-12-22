"""Lecture HTTP polie : robots.txt respecté, une requête à la fois par site, avec un délai entre deux.

Le programme s'annonce sous son nom. Un refus (403, 429, CAPTCHA) arrête le site : rien n'est contourné.
"""
from __future__ import annotations

import re
import threading
import time
from urllib.parse import urlsplit

import httpx

from recherche_pc import USER_AGENT
from recherche_pc.blocage import detecter_blocage
from recherche_pc.http_lecture import autorise
from recherche_pc.navigateur import Navigateur

DELAI = 1.0            # secondes entre deux requêtes vers un même site, sauf si son robots.txt demande plus
DELAI_MAX = 15.0


class SiteBloque(Exception):
    """Le site refuse la lecture automatique (robots.txt, mur anti-bot, CAPTCHA)."""


class ArretDemande(Exception):
    pass


def delai_robots(robots_txt: str) -> float:
    """« Crawl-delay » du groupe général, 0 si le site n'en demande pas."""
    agent, delai = "", 0.0
    for ligne in robots_txt.splitlines():
        cle, _, valeur = ligne.split("#")[0].partition(":")
        cle, valeur = cle.strip().lower(), valeur.strip()
        if cle == "user-agent":
            agent = valeur
        elif cle == "crawl-delay" and agent == "*" and re.fullmatch(r"\d+(\.\d+)?", valeur):
            delai = float(valeur)
    return min(delai, DELAI_MAX)


class LecteurWeb:
    def __init__(self, arret: threading.Event | None = None, transport: httpx.BaseTransport | None = None,
                 delai: float = DELAI):
        self.arret = arret or threading.Event()
        self.delai = delai
        self._http = httpx.Client(headers={"User-Agent": USER_AGENT, "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.5"},
                                  timeout=httpx.Timeout(30.0, connect=10.0), follow_redirects=True, transport=transport)
        self._robots: dict[str, str] = {}
        self._prochain: dict[str, float] = {}
        self._verrou = threading.Lock()

    def _verifier(self, url: str) -> None:
        """Lève SiteBloque si robots.txt interdit l'adresse, puis attend le délai dû au site."""
        hote = urlsplit(url).netloc
        if hote not in self._robots:
            try:
                r = self._http.get(f"https://{hote}/robots.txt")
                self._robots[hote] = r.text if r.status_code == 200 else ""
            except httpx.HTTPError:
                self._robots[hote] = ""
        if not autorise(self._robots[hote], url):
            raise SiteBloque(f"robots.txt interdit {url}")
        delai = max(self.delai, delai_robots(self._robots[hote]))
        with self._verrou:
            maintenant = time.monotonic()
            debut = max(maintenant, self._prochain.get(hote, 0.0))
            self._prochain[hote] = debut + delai
        if self.arret.wait(debut - maintenant) if debut > maintenant else self.arret.is_set():
            raise ArretDemande

    def permis(self, url: str) -> None:
        self._verifier(url)

    def navigateur(self) -> Navigateur:
        return Navigateur()

    def lire(self, url: str) -> tuple[int, str]:
        """(statut, texte) ; (0, "") si le site ne répond pas après deux essais."""
        self._verifier(url)
        for essai in range(2):
            try:
                r = self._http.get(url)
            except httpx.HTTPError:
                if essai == 0 and not self.arret.wait(2.0):
                    continue
                return 0, ""
            if r.status_code >= 500 and essai == 0 and not self.arret.wait(3.0):
                continue
            texte = r.text
            blocage = detecter_blocage(r.status_code, texte if len(texte) < 3_000_000 else "")
            if blocage:
                raise SiteBloque(f"{blocage} sur {url}")
            return r.status_code, texte
        return 0, ""

    def fermer(self) -> None:
        self._http.close()
