"""Fiche de ce PC : ce qu'il est et ce qu'il lui reste de libre. Affichée dans l'appli, envoyée au NAS d'Emploi seulement."""
from __future__ import annotations

import os
import platform
import shutil
import socket
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import psutil
except ImportError:             # la fiche est alors plus courte, le reste marche
    psutil = None

GO = 1024 ** 3
_LANCE_LE = datetime.now(timezone.utc)


def _registre(chemin: str, nom: str) -> str:
    try:
        import winreg  # noqa: PLC0415 : Windows seulement
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, chemin) as cle:
            return str(winreg.QueryValueEx(cle, nom)[0]).strip()
    except (ImportError, OSError):
        return ""


def _systeme() -> str:
    if sys.platform != "win32":
        return f"{platform.system()} {platform.release()}"
    build = sys.getwindowsversion().build
    edition = _registre(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "DisplayVersion")
    return " ".join(x for x in ("Windows", "11" if build >= 22000 else "10", edition, f"(build {build})") if x)


def _adresse() -> str | None:
    """Adresse sur le réseau local : celle que Windows choisirait pour sortir. Aucun paquet n'est envoyé."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
    except OSError:
        return None


def _iso(d: datetime) -> str:
    return d.astimezone(timezone.utc).isoformat(timespec="seconds")


_fixe: dict | None = None


def fiche(dossier: Path) -> dict:
    """Seulement ce qui a pu être lu."""
    global _fixe
    if _fixe is None:
        _fixe = {"nom": platform.node(), "systeme": _systeme(), "coeurs": os.cpu_count(), "programme_le": _iso(_LANCE_LE),
                 "processeur": _registre(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString")
                 or platform.processor()}
    f = {**_fixe, "adresse": _adresse()}
    try:
        disque = shutil.disk_usage(dossier if Path(dossier).exists() else Path(dossier).anchor or ".")
        f |= {"disque_go": round(disque.total / GO, 1), "disque_libre_go": round(disque.free / GO, 1)}
    except OSError:
        pass
    if psutil:
        try:
            memoire = psutil.virtual_memory()
            f |= {"coeurs": psutil.cpu_count(logical=False) or f["coeurs"], "charge_pct": psutil.cpu_percent(),
                  "memoire_go": round(memoire.total / GO, 1), "memoire_libre_go": round(memoire.available / GO, 1),
                  "programme_mo": round(psutil.Process().memory_info().rss / 1024 ** 2),
                  "allume_le": _iso(datetime.fromtimestamp(psutil.boot_time(), timezone.utc))}
            if batterie := psutil.sensors_battery():
                f |= {"alimentation": "secteur" if batterie.power_plugged else "batterie", "batterie_pct": round(batterie.percent)}
            else:
                f["alimentation"] = "secteur"
        except (OSError, psutil.Error, AttributeError):
            pass
    return {c: v for c, v in f.items() if v not in (None, "")}
