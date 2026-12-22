"""Fenêtre de collecte : les offres qu'au moins un profil du NAS peut encore retenir, JOURS jours au plus."""
from __future__ import annotations

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
JOURS = 14


def jours_utiles(jours: int | None) -> int:
    """Durée demandée par le NAS, bornée ; JOURS s'il ne la donne pas. 2 = aujourd'hui et hier."""
    return min(jours, JOURS) if isinstance(jours, int) and jours > 0 else JOURS


def debut_de_collecte(maintenant: datetime, jours: int | None = None) -> datetime:
    """Un jour de marge en plus de la durée utile. La mémoire évite de relire les mêmes annonces."""
    return datetime.combine(maintenant.astimezone(PARIS).date() - timedelta(days=jours_utiles(jours)), time(0, 0), tzinfo=PARIS)
