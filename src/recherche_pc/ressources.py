"""Plafond CPU à 75 % (Job Object Windows). Le programme se limite lui-même."""
from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

CPU_PLAFOND_POURCENT = 75

_JOB_OBJECT_CPU_RATE_CONTROL_INFORMATION = 15
_CPU_RATE_CONTROL_ENABLE = 0x1
_CPU_RATE_CONTROL_HARD_CAP = 0x4


class RessourceIndisponible(Exception):
    pass


class _CpuRateInfo(ctypes.Structure):
    _fields_ = [("ControlFlags", wintypes.DWORD), ("CpuRate", wintypes.DWORD)]


def valeur_plafond_cpu(pourcent: int) -> int:
    """Windows exprime le plafond en centièmes de pour cent : 75 % donne 7500."""
    if not 1 <= pourcent <= 100:
        raise ValueError("plafond CPU hors de 1 à 100 %")
    return pourcent * 100


class PlafondCPU:
    def __init__(self):
        self._job = None

    def attacher_processus_courant(self, pourcent: int = CPU_PLAFOND_POURCENT) -> None:
        """Place ce processus dans un job à plafond dur. Son enfant (Chromium) en hérite."""
        if sys.platform != "win32":
            raise RessourceIndisponible("plafond CPU : Windows seulement")
        noyau = ctypes.windll.kernel32
        # Signatures déclarées : sans elles, ctypes tronque les handles 64 bits et lève OverflowError.
        noyau.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
        noyau.CreateJobObjectW.restype = wintypes.HANDLE
        noyau.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
        noyau.SetInformationJobObject.restype = wintypes.BOOL
        noyau.GetCurrentProcess.argtypes = []
        noyau.GetCurrentProcess.restype = wintypes.HANDLE
        noyau.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        noyau.AssignProcessToJobObject.restype = wintypes.BOOL
        job = noyau.CreateJobObjectW(None, None)
        if not job:
            raise RessourceIndisponible("CreateJobObject a échoué")
        info = _CpuRateInfo(ControlFlags=_CPU_RATE_CONTROL_ENABLE | _CPU_RATE_CONTROL_HARD_CAP,
                            CpuRate=valeur_plafond_cpu(pourcent))
        if not noyau.SetInformationJobObject(job, _JOB_OBJECT_CPU_RATE_CONTROL_INFORMATION,
                                             ctypes.byref(info), ctypes.sizeof(info)):
            raise RessourceIndisponible("SetInformationJobObject a échoué")
        if not noyau.AssignProcessToJobObject(job, noyau.GetCurrentProcess()):
            raise RessourceIndisponible("AssignProcessToJobObject a échoué")
        self._job = job
