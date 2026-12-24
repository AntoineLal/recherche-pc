"""Suivi local : ce que le programme fait, écrit dans un fichier lu par la page locale et par le NAS.

Deux fichiers dans le dossier de données :
- etat-local.json : l'état courant (mode, NAS, passage, source et URL en cours, sources terminées) ;
- journal.jsonl : une ligne par évènement (horodatage UTC, niveau, source, texte).
"""
from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

DELAI_VIVANT_S = 120
JOURNAL_AFFICHE = 200


def _maintenant() -> datetime:
    return datetime.now(timezone.utc)


def _iso(d: datetime) -> str:
    return d.astimezone(timezone.utc).isoformat(timespec="seconds")


def compteurs(r) -> dict:
    return {k: getattr(r, k) for k in ("listees", "nouvelles", "deja_vues", "a_verifier", "en_echec")}


class Suivi:
    def __init__(self, dossier: Path, horloge=_maintenant, reprendre: bool = False):
        """`reprendre` : retrouve le dernier passage au démarrage du programme."""
        self.dossier = Path(dossier)
        self.dossier.mkdir(parents=True, exist_ok=True)
        self.etat_chemin = self.dossier / "etat-local.json"
        self.journal_chemin = self.dossier / "journal.jsonl"
        self._horloge = horloge
        self._verrou = threading.RLock()     # plusieurs sites sont lus à la fois
        self._ecrit = 0.0
        self.etat: dict = {
            "mode": None,
            "nas": {"url": None, "dernier_contact": None, "ok": None, "erreur": "", "cle_refusee": False},
            "ollama": None,
            "passage": None,
            "source": None,
            "url": None,
            "sources": {},
            "mis_a_jour": _iso(horloge()),
        }
        if reprendre and (avant := _lire(self.etat_chemin)):
            self.etat.update(passage=avant.get("passage"), sources=avant.get("sources") or {})
            if (self.etat["passage"] or {}).get("etat") == "en_cours":          # programme fermé pendant un passage
                self.etat["passage"].update(etat="arrete", fin=avant.get("mis_a_jour"))
            for s in self.etat["sources"].values():
                if s.get("etat") == "en cours":
                    s["etat"] = "incomplète"

    def _ecrire(self) -> None:
        with self._verrou:
            self.etat["mis_a_jour"] = _iso(self._horloge())
            tmp = self.etat_chemin.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.etat, ensure_ascii=False, indent=2), encoding="utf-8")
            for essai in range(5):
                try:
                    os.replace(tmp, self.etat_chemin)
                    break
                except PermissionError:      # Windows : la page locale est en train de lire le fichier
                    time.sleep(0.05 * (essai + 1))
            self._ecrit = time.monotonic()

    def mode(self, mode: str, nas_url: str, ollama: bool | None) -> None:
        self.etat["mode"] = mode
        self.etat["nas"]["url"] = nas_url
        self.etat["ollama"] = ollama
        self._ecrire()

    def nas(self, ok: bool, erreur: str = "", cle_refusee: bool = False) -> None:
        """Dernier contact avec le NAS. Écrit aussi l'heure de l'état : c'est ce qui dit que le programme tourne."""
        with self._verrou:
            self.etat["nas"].update(ok=ok, cle_refusee=cle_refusee, erreur="" if ok else erreur)
            if ok:
                self.etat["nas"]["dernier_contact"] = _iso(self._horloge())
            self._ecrire()

    def passage_debut(self, passage_id: str, mode: str, cible: int | None = None) -> None:
        """`cible` : nombre de sites relus quand ce n'est pas un passage entier."""
        self.etat["passage"] = {"id": passage_id, "etat": "en_cours", "mode": mode,
                                "debut": _iso(self._horloge()), "fin": None, "cible": cible,
                                "envoyees": 0, "nouvelles": 0, "refusees": 0}
        self.etat["sources"] = {}
        self.etat["source"] = None
        self.etat["url"] = None
        self._ecrire()
        self.noter("info", f"passage {passage_id} démarré (mode {mode}" + (f", {cible} site(s))" if cible else ")"))

    def source_debut(self, source_id: str) -> None:
        with self._verrou:
            self.etat["source"] = source_id
            self.etat["url"] = None
            self.etat["sources"][source_id] = {"etat": "en cours"}
            self._ecrire()

    def avance(self, source_id: str, url: str, res) -> None:
        """Compteurs en direct. Écrit au plus une fois par seconde."""
        with self._verrou:
            self.etat["source"], self.etat["url"] = source_id, url
            self.etat["sources"][source_id] = {"etat": "en cours", **compteurs(res)}
            if time.monotonic() - self._ecrit >= 1.0:
                self._ecrire()

    def source_fin(self, source_id: str, etat: str, compteurs: dict, motif: str = "") -> None:
        with self._verrou:
            self.etat["sources"][source_id] = {"etat": etat, **compteurs, "motif": motif}
            if self.etat["source"] == source_id:        # montrer un autre site encore en lecture
                self.etat["source"] = next((s for s, v in self.etat["sources"].items() if v["etat"] == "en cours"), None)
                self.etat["url"] = None
            self._ecrire()
        texte = f"{etat} : {compteurs.get('nouvelles', 0)} nouvelle(s), {compteurs.get('deja_vues', 0)} déjà vue(s)"
        self.noter("info" if etat == "complète" else "attention", texte + (f" ({motif})" if motif else ""), source_id)

    def sources_prevues(self, ids: list[str]) -> None:
        """Tous les sites du passage, dès le début : l'avancement se lit sur le total."""
        with self._verrou:
            for id in ids:
                self.etat["sources"].setdefault(id, {"etat": "en attente"})
            self._ecrire()

    def passage_fin(self, etat: str, envoyees: int = 0, nouvelles: int = 0, refusees: int = 0) -> None:
        if self.etat["passage"]:
            self.etat["passage"].update(envoyees=envoyees, nouvelles=nouvelles, refusees=refusees)
            self.etat["passage"]["etat"] = etat
            self.etat["passage"]["fin"] = _iso(self._horloge())
        self.etat["source"] = None
        self.etat["url"] = None
        self._ecrire()
        self.noter("info", f"passage terminé : {etat}")

    def noter(self, niveau: str, texte: str, source: str | None = None) -> None:
        ligne = {"ts": _iso(self._horloge()), "niveau": niveau, "source": source, "texte": texte}
        with self._verrou, self.journal_chemin.open("a", encoding="utf-8") as f:
            f.write(json.dumps(ligne, ensure_ascii=False) + "\n")


def _lire(chemin: Path) -> dict | None:
    try:
        d = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def lire_etat(dossier: Path, horloge=_maintenant) -> dict:
    """Ce que la page locale affiche : l'état, la fraîcheur, et les dernières lignes du journal."""
    dossier = Path(dossier)
    etat = _lire(dossier / "etat-local.json")
    journal = []
    jc = dossier / "journal.jsonl"
    if jc.exists():
        lignes = jc.read_text(encoding="utf-8").splitlines()[-JOURNAL_AFFICHE:]
        journal = [json.loads(x) for x in lignes if x.strip()]
    age = None
    if etat:
        mis = datetime.fromisoformat(etat["mis_a_jour"])
        age = int((horloge() - mis).total_seconds())
    return {"etat": etat, "age_s": age, "vivant": age is not None and age <= DELAI_VIVANT_S, "journal": journal}
