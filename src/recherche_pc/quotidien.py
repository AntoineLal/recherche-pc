"""Passages automatiques. Un par jour : dès que le PC est allumé, s'il n'y en a pas encore eu aujourd'hui (heure de Paris).
Plusieurs : espacés de 24 h divisées par leur nombre, pour voir les offres dans les heures qui suivent leur parution."""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from recherche_pc.fenetre import PARIS

DELAI_DEMARRAGE = 120.0      # laisse Windows et le réseau finir de démarrer


def _maintenant() -> datetime:
    return datetime.now(timezone.utc)


class Quotidien:
    """Appelable : True quand un passage est dû. Un passage arrêté à la main compte ; relire quelques sites ne compte pas."""

    def __init__(self, dossier_donnees: Path, horloge=_maintenant, chrono=time.monotonic, frequence=lambda: 1):
        rapports = Path(dossier_donnees) / "rapports"
        self.entier, self.dernier = rapports / "dernier-passage.json", rapports / "passage-en-cours.json"
        self.horloge, self.chrono, self.frequence = horloge, chrono, frequence
        self.depart = chrono()
        self._essaye: datetime | None = None    # un passage qui plante avant d'écrire son bilan ne doit pas repartir en boucle

    def __call__(self) -> bool:
        if self.chrono() - self.depart < DELAI_DEMARRAGE:
            return False
        maintenant, du = self.horloge(), self._du()
        if du is None or maintenant < du:
            return False
        self._essaye = maintenant
        return True

    def prochain(self) -> str | None:
        """Quand le prochain passage partira, si le PC est allumé ; None s'ils ne partent qu'à la demande."""
        du = self._du()
        return None if du is None else max(du, self.horloge()).astimezone(timezone.utc).isoformat(timespec="seconds")

    def _du(self) -> datetime | None:
        n = self.frequence()
        if not n:
            return None
        faits = [d for d in (self._debut_du_dernier(), self._essaye) if d]
        if not faits:
            return datetime.min.replace(tzinfo=timezone.utc)
        dernier = max(faits)
        if n > 1:
            return dernier + timedelta(hours=24 / n)
        return datetime.combine(dernier.astimezone(PARIS).date() + timedelta(days=1), datetime.min.time(), tzinfo=PARIS)

    def _debut_du_dernier(self) -> datetime | None:
        for chemin in (self.entier, self.dernier):          # le second seul : programme d'avant
            try:
                p = json.loads(chemin.read_text(encoding="utf-8"))
                if not p.get("cible"):
                    return datetime.fromisoformat(p["debut"])
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                continue
        return None
