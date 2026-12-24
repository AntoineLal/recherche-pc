"""Rapport de collecte : ce qui a été lu, par source, et ce qui ne l'a pas été."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date

ETATS = ("en cours", "complète", "incomplète", "bloquée", "connexion requise", "non lue (mode léger)", "en erreur")


@dataclass
class ResultatSource:
    id: str
    etat: str
    listees: int = 0
    nouvelles: int = 0
    deja_vues: int = 0
    en_echec: int = 0
    a_verifier: int = 0
    date_estimee: int = 0
    motif: str = ""
    anciennes: int = 0  # annonces trop anciennes, ou de date inconnue au premier passage


def _totaux(resultats: list[ResultatSource]) -> dict[str, int]:
    champs = ("listees", "nouvelles", "deja_vues", "en_echec", "a_verifier", "date_estimee", "anciennes")
    return {c: sum(getattr(r, c) for r in resultats) for c in champs}


def rediger(mode: str, resultats: list[ResultatSource], jour: date) -> str:
    non_lues = [r.id for r in resultats if r.etat == "non lue (mode léger)"]
    incompletes = [r for r in resultats if r.etat != "complète"]
    t = _totaux(resultats)
    lignes = [f"# Rapport de collecte — {jour.isoformat()}", "", f"Mode : **{mode}**", ""]
    if non_lues:
        lignes.append(f"Sources non lues (mode léger) : {', '.join(non_lues)}")
    if not resultats:
        lignes.append("Aucune source active : rien n'a été lu (liste vide, ou NAS injoignable sans copie locale).")
    elif incompletes:
        lignes.append(f"Sources non complètes : {len(incompletes)}")
    else:
        lignes.append("Tout est couvert pour cette fenêtre : toutes les sources sont complètes.")
    lignes += ["", "## Totaux", "",
               f"- listées : {t['listees']} · nouvelles : {t['nouvelles']} · déjà vues : {t['deja_vues']}",
               f"- en échec : {t['en_echec']} · à vérifier : {t['a_verifier']} · date estimée : {t['date_estimee']} · "
               f"trop anciennes : {t['anciennes']}",
               "", "## Sources", "",
               "| Source | État | Listées | Nouvelles | Déjà vues | En échec | À vérifier | Motif |",
               "|---|---|---|---|---|---|---|---|"]
    for r in resultats:
        lignes.append(f"| {r.id} | {r.etat} | {r.listees} | {r.nouvelles} | {r.deja_vues} | {r.en_echec} | "
                      f"{r.a_verifier} | {r.motif} |")
    return "\n".join(lignes) + "\n"


def donnees(mode: str, resultats: list[ResultatSource], jour: date, cible: int | None = None) -> dict:
    return {**({"cible": cible} if cible else {}), "mode": mode, "jour": jour.isoformat(), "totaux": _totaux(resultats),
            "sources": [asdict(r) for r in resultats]}
