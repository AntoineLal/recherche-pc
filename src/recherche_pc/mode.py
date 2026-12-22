"""Mode : complet si Chromium est là (toutes les listes), sinon léger (les sites qui demandent un navigateur sont sautés)."""
from __future__ import annotations

from recherche_pc.navigateur import chromium_installe

DEMANDES = ("auto", "complet", "leger")


def choisir_mode(demande: str, chromium: bool | None = None) -> str:
    if demande not in DEMANDES:
        raise ValueError(f"demande de mode inconnue : {demande}")
    present = chromium_installe() if chromium is None else chromium
    return "leger" if demande == "leger" or not present else "complet"
