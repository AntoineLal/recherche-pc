"""Santé des sites : le dernier résultat de chacun, gardé d'un passage à l'autre.

Sert à relire seulement ce qui n'a pas abouti, et à voir un site qui change sans prévenir : il répond, mais ne liste plus rien.
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

HABITUEL_MINIMUM = 5        # en dessous, zéro annonce n'a rien d'anormal
A_RELIRE = ("incomplète", "en erreur", "en cours")      # un site qui refuse (403) n'est jamais relancé tout seul


class Sante:
    def __init__(self, dossier: Path):
        self.chemin = Path(dossier) / "sante.json"
        self._verrou = threading.Lock()

    def lire(self) -> dict[str, dict]:
        try:
            d = json.loads(self.chemin.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return d if isinstance(d, dict) else {}

    def noter(self, res) -> str:
        """Retient le résultat d'un site. Renvoie l'alerte à afficher, vide si tout va bien."""
        with self._verrou:
            tout = self.lire()
            avant = tout.get(res.id, {})
            habituel, alerte = avant.get("habituel"), ""
            if res.etat == "complète":
                if res.listees:
                    habituel = res.listees if habituel is None else round(0.7 * habituel + 0.3 * res.listees)
                elif (habituel or 0) >= HABITUEL_MINIMUM:
                    alerte = f"aucune annonce listée, contre {habituel} d'habitude : le site a peut-être changé"
            bon = res.etat == "complète" and not alerte
            maintenant = datetime.now(timezone.utc).isoformat(timespec="seconds")
            tout[res.id] = {"etat": res.etat, "motif": res.motif, "alerte": alerte, "le": maintenant, "listees": res.listees,
                            "nouvelles": res.nouvelles, "deja_vues": res.deja_vues, "habituel": habituel,
                            "dernier_bon": maintenant if bon else avant.get("dernier_bon"),
                            "echecs": 0 if bon else avant.get("echecs", 0) + (res.motif != "arrêt demandé")}
            self._ecrire(tout)
        return alerte

    def garder(self, ids) -> None:
        """Oublie les sites que le NAS ne demande plus."""
        with self._verrou:
            tout, ids = self.lire(), set(ids)
            if set(tout) - ids:
                self._ecrire({k: v for k, v in tout.items() if k in ids})

    def a_relire(self) -> list[str]:
        return sorted(k for k, v in self.lire().items() if v.get("etat") in A_RELIRE or v.get("alerte"))

    def _ecrire(self, tout: dict) -> None:
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.chemin.with_suffix(".tmp")
        tmp.write_text(json.dumps(tout, ensure_ascii=False), encoding="utf-8")
        try:
            os.replace(tmp, self.chemin)
        except PermissionError:         # la page locale lit le fichier : le prochain site réécrira tout
            pass
