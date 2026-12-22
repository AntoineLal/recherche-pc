"""Détection d'un CAPTCHA ou d'un mur anti-bot. Le programme s'arrête là : il ne contourne rien."""
from __future__ import annotations

import re

REFUS = ("cf-challenge", "just a moment...", "sorry, you have been blocked")
CAPTCHA = ("captcha", "verify you are human")
PAGE_COURTE = 1500  # caractères : au-delà, la page a un vrai contenu et un captcha n'y garde qu'un formulaire


def detecter_blocage(status: int, html: str) -> str | None:
    if status in (403, 429):
        return "mur anti-bot"
    sans_code = re.sub(r"<(script|style)[\s>].*?</\1>", " ", html.lower(), flags=re.DOTALL)
    if any(m in sans_code for m in REFUS):
        return "mur anti-bot"
    visible = " ".join(re.sub(r"<[^>]+>", " ", sans_code).split())
    if len(visible) < PAGE_COURTE and any(m in sans_code for m in CAPTCHA):
        return "captcha"
    return None
