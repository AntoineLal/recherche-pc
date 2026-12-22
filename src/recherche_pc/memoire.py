"""Mémoire du PC : les annonces déjà lues, pour ne jamais ouvrir deux fois la même page.

Une annonce est retenue quand son sort est réglé : envoyée au NAS (ou mise en file), trop ancienne, à l'étranger.
Une page qui n'a pas pu être lue n'est pas retenue : elle sera relue au prochain passage.
"""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

GARDE_JOURS = 120


class Memoire:
    def __init__(self, chemin: Path):
        Path(chemin).parent.mkdir(parents=True, exist_ok=True)
        self._verrou = threading.Lock()
        self._cx = sqlite3.connect(str(chemin), check_same_thread=False, isolation_level=None)
        self._cx.execute("PRAGMA journal_mode = WAL")
        self._cx.execute("PRAGMA synchronous = NORMAL")
        self._cx.executescript(
            "CREATE TABLE IF NOT EXISTS vues (source TEXT, cle TEXT, issue TEXT, le TEXT, PRIMARY KEY (source, cle));"
            "CREATE TABLE IF NOT EXISTS villes (source TEXT, ville TEXT, france INTEGER, PRIMARY KEY (source, ville));"
            "CREATE TABLE IF NOT EXISTS reglages (nom TEXT PRIMARY KEY, valeur INTEGER);")
        limite = (datetime.now(timezone.utc) - timedelta(days=GARDE_JOURS)).isoformat(timespec="seconds")
        self._cx.execute("DELETE FROM vues WHERE le < ?", (limite,))

    def duree(self, jours: int | None, defaut: int) -> int:
        """Retient la durée utile et la renvoie ; `None` (NAS injoignable) garde la dernière connue.

        Si elle s'allonge, les annonces écartées comme trop anciennes sont oubliées : elles redeviennent utiles.
        """
        with self._verrou:
            r = self._cx.execute("SELECT valeur FROM reglages WHERE nom = 'jours'").fetchone()
            avant = r[0] if r else defaut
            if jours is None:
                return avant
            if jours > avant:
                self._cx.execute("DELETE FROM vues WHERE issue = 'ancienne'")
            self._cx.execute("INSERT OR REPLACE INTO reglages VALUES ('jours', ?)", (jours,))
        return jours

    def connues(self, source: str) -> set[str]:
        with self._verrou:
            return {r[0] for r in self._cx.execute("SELECT cle FROM vues WHERE source = ?", (source,))}

    def retenir(self, source: str, cles, issue: str) -> None:
        le = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._verrou:
            self._cx.execute("BEGIN")
            self._cx.executemany("INSERT OR REPLACE INTO vues VALUES (?, ?, ?, ?)", [(source, c, issue, le) for c in cles])
            self._cx.execute("COMMIT")

    def ville_en_france(self, source: str, ville: str) -> bool | None:
        """Ce que les annonces déjà lues ont appris de cette ville ; None si on ne sait pas."""
        with self._verrou:
            r = self._cx.execute("SELECT france FROM villes WHERE source = ? AND ville = ?", (source, ville)).fetchone()
        return None if r is None else bool(r[0])

    def apprendre_ville(self, source: str, ville: str, france: bool) -> None:
        """Un même nom peut désigner deux villes : dès qu'une annonce est en France, la ville reste lue."""
        with self._verrou:
            self._cx.execute("INSERT INTO villes VALUES (?, ?, ?) ON CONFLICT DO UPDATE SET france = max(france, excluded.france)",
                             (source, ville, int(france)))

    def fermer(self) -> None:
        with self._verrou:
            self._cx.close()
