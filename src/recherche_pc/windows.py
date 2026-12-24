"""Ce que le programme demande à Windows : démarrer avec la session, ne pas s'endormir pendant un passage."""
from __future__ import annotations

import ctypes
import os
import sys
from contextlib import contextmanager
from pathlib import Path

NOM = "recherche-pc"
_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
_CONTINU, _SYSTEME = 0x80000000, 0x00000001


@contextmanager
def eveille():
    """Pas de mise en veille automatique tant que ce fil travaille. L'écran peut s'éteindre, et fermer le capot endort toujours."""
    actif = sys.platform == "win32"
    if actif:
        ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(_CONTINU | _SYSTEME))
    try:
        yield
    finally:
        if actif:
            ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(_CONTINU))


def _raccourci() -> Path:
    """Celui que posait scripts/demarrage-auto.ps1."""
    return Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs/Startup" / f"{NOM}.lnk"


def demarrage_possible() -> bool:
    return sys.platform == "win32" and bool(getattr(sys, "frozen", False))      # en développement, il n'y a pas d'exécutable


def demarre_avec_windows() -> bool:
    if sys.platform != "win32":
        return False
    import winreg  # noqa: PLC0415
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN) as cle:
            winreg.QueryValueEx(cle, NOM)
            return True
    except OSError:
        return _raccourci().exists()


def regler_demarrage(actif: bool) -> None:
    import winreg  # noqa: PLC0415
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _RUN) as cle:
        if actif:
            if not _raccourci().exists():
                winreg.SetValueEx(cle, NOM, 0, winreg.REG_SZ, f'"{sys.executable}" --discret')
            return
        try:
            winreg.DeleteValue(cle, NOM)
        except FileNotFoundError:
            pass
    _raccourci().unlink(missing_ok=True)
