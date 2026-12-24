"""Configuration de la machine : adresse du NAS, clé du PC, mode, dossier de données."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

MODES = ("auto", "complet", "leger")
PASSAGES_PAR_JOUR = (0, 1, 2, 3, 4)       # 0 : seulement à la demande


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    nas_url: str
    cle_pc: str
    mode: str
    dossier_donnees: Path
    passages_par_jour: int = 1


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
    passages = brut.get("passages_par_jour", 1)
    return Config(brut["nas_url"].rstrip("/"), brut["cle_pc"], mode, dossier, passages if passages in PASSAGES_PAR_JOUR else 1)


def _ecrire(chemin: Path, donnees: dict) -> None:
    tmp = chemin.with_suffix(".tmp")
    tmp.write_text(json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, chemin)


def ecrire_reglages(chemin: Path, reglages: dict) -> None:
    """Mode et nombre de passages par jour, choisis dans l'appli. ValueError si une valeur n'est pas permise."""
    permis = {"mode": MODES, "passages_par_jour": PASSAGES_PAR_JOUR}
    for nom, valeur in reglages.items():
        if nom not in permis or isinstance(valeur, (bool, float)) or valeur not in permis[nom]:
            raise ValueError(f"réglage invalide : {nom}")
    chemin = Path(chemin)
    _ecrire(chemin, {**json.loads(chemin.read_text(encoding="utf-8-sig")), **reglages})


def ecrire_appairage(chemin: Path, nas_url: str, cle: str) -> None:
    """Enregistre le NAS et la clé remise à l'appairage. Les autres réglages ne bougent pas."""
    chemin = Path(chemin)
    donnees = json.loads(chemin.read_text(encoding="utf-8-sig")) if chemin.exists() else {}
    donnees.setdefault("mode", "auto")
    donnees.setdefault("dossier_donnees", "donnees")
    donnees["nas_url"] = nas_url.rstrip("/")
    donnees["cle_pc"] = cle
    _ecrire(chemin, donnees)


def deconnecter(chemin: Path) -> None:
    """Retire la clé : le PC repasse en « non relié » (le NAS reste renseigné)."""
    chemin = Path(chemin)
    if not chemin.exists():
        return
    donnees = json.loads(chemin.read_text(encoding="utf-8-sig"))
    donnees.pop("cle_pc", None)
    _ecrire(chemin, donnees)
