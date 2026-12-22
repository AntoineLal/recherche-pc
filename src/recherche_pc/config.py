"""Configuration de la machine : adresse du NAS, clé du PC, mode, dossier de données."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

MODES = ("auto", "complet", "leger")


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    nas_url: str
    cle_pc: str
    mode: str
    dossier_donnees: Path


def charger_config(chemin: Path) -> Config:
    chemin = Path(chemin)
    try:
        # utf-8-sig : accepte le BOM que Windows (Notepad, PowerShell) ajoute parfois
        brut = json.loads(chemin.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as err:
        raise ConfigError(f"config illisible : {err}") from err
    for cle in ("nas_url", "cle_pc"):
        if not str(brut.get(cle, "")).strip():
            raise ConfigError(f"champ manquant : {cle}")
    mode = brut.get("mode", "auto")
    if mode not in MODES:
        raise ConfigError(f"mode inconnu : {mode}")
    dossier = chemin.parent / brut.get("dossier_donnees", "donnees")
    return Config(brut["nas_url"].rstrip("/"), brut["cle_pc"], mode, dossier)


def ecrire_appairage(chemin: Path, nas_url: str, cle: str) -> None:
    """Enregistre le NAS et la clé remise à l'appairage. Les autres réglages ne bougent pas."""
    chemin = Path(chemin)
    donnees = json.loads(chemin.read_text(encoding="utf-8-sig")) if chemin.exists() else {}
    donnees.setdefault("mode", "auto")
    donnees.setdefault("dossier_donnees", "donnees")
    donnees["nas_url"] = nas_url.rstrip("/")
    donnees["cle_pc"] = cle
    tmp = chemin.with_suffix(".tmp")
    tmp.write_text(json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, chemin)


def deconnecter(chemin: Path) -> None:
    """Retire la clé : le PC repasse en « non relié » (le NAS reste renseigné)."""
    chemin = Path(chemin)
    if not chemin.exists():
        return
    donnees = json.loads(chemin.read_text(encoding="utf-8-sig"))
    donnees.pop("cle_pc", None)
    chemin.write_text(json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")