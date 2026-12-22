"""Navigateur Chromium en lecture seule, pour les rares listes qui n'existent pas sans lui."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from recherche_pc import USER_AGENT

TYPES_BLOQUES = ("image", "font", "media")


class NavigateurAbsent(Exception):
    pass


def filtrer_ressources(route, request) -> None:
    """Coupe les images, polices et médias : seul le contenu sert."""
    if request.resource_type in TYPES_BLOQUES:
        route.abort()
    else:
        route.continue_()


def dossier_chromium() -> Path:
    return Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
                or Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ms-playwright")


def chromium_installe() -> bool:
    return any(dossier_chromium().glob("chromium*"))


def situer_chromium(fige: bool | None = None) -> None:
    """Version empaquetée : Playwright chercherait Chromium dans le dossier de l'exécutable, où il n'est pas."""
    if getattr(sys, "frozen", False) if fige is None else fige:
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(dossier_chromium()))


class Navigateur:
    """S'ouvre et se ferme pour chaque liste : rien ne reste en mémoire entre deux."""

    def reponses_json(self, url: str, motif: str, bouton: str = "", clics: int = 0) -> list[dict]:
        """Ouvre la page et renvoie les réponses JSON qu'elle a reçues ; `bouton` est son « voir plus »."""
        from playwright.sync_api import Error as ErreurPlaywright
        from playwright.sync_api import sync_playwright

        situer_chromium()
        recues: list[dict] = []
        try:
            with sync_playwright() as pw:
                chromium = pw.chromium.launch(headless=True)
                try:
                    page = chromium.new_context(user_agent=USER_AGENT).new_page()
                    page.route("**/*", filtrer_ressources)
                    attendue = lambda r: motif in r.url and r.request.method == "POST" and r.ok
                    with page.expect_response(attendue, timeout=30_000) as r:
                        page.goto(url, wait_until="domcontentloaded", timeout=30_000)
                    recues.append(r.value.json())
                    for _ in range(clics):
                        cible = page.locator(bouton).first
                        if not cible.count() or not cible.is_visible():
                            break
                        page.wait_for_timeout(1000)
                        with page.expect_response(attendue, timeout=15_000) as r:
                            cible.evaluate("e => e.click()")      # la bannière de cookies recouvre parfois le bouton
                        recues.append(r.value.json())
                finally:
                    chromium.close()
        except ErreurPlaywright as err:
            if "Executable doesn't exist" in str(err):
                raise NavigateurAbsent("Chromium n'est pas installé sur ce PC") from err
        return recues
