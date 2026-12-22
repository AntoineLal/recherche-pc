"""Un passage par jour, tout seul : dès que le PC est allumé, s'il n'y en a pas encore eu aujourd'hui (heure de Paris)."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

from recherche_pc.fenetre import PARIS

DELAI_DEMARRAGE = 120.0      # laisse Windows et le réseau finir de démarrer


def _maintenant() -> datetime:
    return datetime.now(timezone.utc)


class Quotidien:
    """Appelable : True quand le passage du jour est dû. Un passage arrêté à la main compte : il n'est pas relancé."""

    def __init__(self, dossier_donnees: Path, horloge=_maintenant, chrono=time.monotonic):
        self.dernier = Path(dossier_donnees) / "rapports" / "passage-en-cours.json"
        self.horloge, self.chrono = horloge, chrono
        self.depart = chrono()
        self._essaye = None         # un passage qui plante avant d'écrire son bilan ne doit pas repartir en boucle

    def __call__(self) -> bool:
        aujourdhui = self.horloge().astimezone(PARIS).date()
        if self.chrono() - self.depart < DELAI_DEMARRAGE or self._essaye == aujourdhui:
            return False
        if self._jour_du_dernier() == aujourdhui:
            return False
        self._essaye = aujourdhui
        return True

    def _jour_du_dernier(self):
        try:
            debut = json.loads(self.dernier.read_text(encoding="utf-8"))["debut"]
            return datetime.fromisoformat(debut).astimezone(PARIS).date()
        except (OSError, ValueError, KeyError, TypeError):
            return None
