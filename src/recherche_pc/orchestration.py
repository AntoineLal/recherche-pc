"""Un passage : les sites sont lus en parallèle, chaque offre part au NAS aussitôt, le bilan est tenu à jour en direct."""
from __future__ import annotations

import json
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from recherche_pc.config import Config
from recherche_pc.depot import vider_file
from recherche_pc.envoi import EnvoiDirect
from recherche_pc.fenetre import PARIS
from recherche_pc.file_locale import FileLocale
from recherche_pc.nas import ClientNAS, NASInjoignable, NASRefus, SourceConfig
from recherche_pc.rapport import ResultatSource, donnees, rediger
from recherche_pc.suivi import Suivi, compteurs

SITES_EN_PARALLELE = 80     # tous à la fois : chacun ne reçoit toujours qu'une requête à la fois, avec son délai
BILAN_TOUTES_LES = 20.0

Collecteur = Callable[[SourceConfig, Callable, ResultatSource], ResultatSource]


def _sources(config: Config, client: ClientNAS, suivi: Suivi | None = None) -> list[SourceConfig]:
    """Liste des sources du NAS, avec une copie locale : si le NAS est injoignable, on garde la copie."""
    copie = Path(config.dossier_donnees) / "sources.json"
    try:
        sources = client.lire_sources()
    except (NASInjoignable, NASRefus) as err:
        if suivi:
            suivi.nas(False, str(err))
            suivi.noter("attention", "NAS injoignable : liste des sources prise dans la copie locale")
        if not copie.exists():
            return []
        return [SourceConfig(**d) for d in json.loads(copie.read_text(encoding="utf-8"))]
    if suivi:
        suivi.nas(True)
    copie.parent.mkdir(parents=True, exist_ok=True)
    copie.write_text(json.dumps([asdict(s) for s in sources], ensure_ascii=False), encoding="utf-8")
    return sources


class Bilan:
    """Le passage tel que le NAS le voit : déposé au début, toutes les 20 secondes, puis à la fin."""

    def __init__(self, client: ClientNAS, chemin: Path, debut: datetime, mode: str):
        self.client, self.chemin, self.debut, self.mode = client, chemin, debut, mode
        self.id = int(debut.timestamp())
        self._stop = threading.Event()
        self._fil: threading.Thread | None = None

    def clore_precedent(self) -> None:
        """Un passage coupé net (fenêtre fermée) resterait « en cours » sur le NAS : on le déclare arrêté."""
        if not self.chemin.exists():
            return
        try:
            p = json.loads(self.chemin.read_text(encoding="utf-8"))
        except ValueError:
            return
        if p.get("etat") == "en_cours":
            self._deposer({**p, "etat": "arrete", "fin": p.get("maj") or p["debut"]})

    def envoyer(self, resultats: list[ResultatSource], etat: str = "en_cours") -> str:
        jour = self.debut.astimezone(PARIS).date()
        maj = datetime.now(self.debut.tzinfo).isoformat(timespec="seconds")
        markdown = rediger(self.mode, resultats, jour)
        self._deposer({"id": self.id, "debut": self.debut.isoformat(timespec="seconds"), "maj": maj,
                       "fin": None if etat == "en_cours" else maj, "mode": self.mode, "etat": etat,
                       "resume": donnees(self.mode, resultats, jour), "rapport_md": markdown})
        return markdown

    def _deposer(self, passage: dict) -> None:
        self.chemin.write_text(json.dumps(passage, ensure_ascii=False), encoding="utf-8")
        try:
            self.client.envoyer_passage(passage)
        except (NASInjoignable, NASRefus):
            pass  # le bilan local reste ; le suivant repartira

    def suivre(self, resultats: list[ResultatSource]) -> None:
        def boucle():
            while not self._stop.wait(BILAN_TOUTES_LES):
                self.envoyer(resultats)
        self._fil = threading.Thread(target=boucle, daemon=True, name="bilan")
        self._fil.start()

    def arreter_suivi(self) -> None:
        self._stop.set()
        if self._fil:
            self._fil.join()


def executer(config: Config, maintenant: datetime, client: ClientNAS, collecter: Collecteur, file: FileLocale,
             memoire, dossier_rapports: Path, mode: str, suivi: Suivi | None = None,
             arret: threading.Event | None = None) -> tuple[Path, EnvoiDirect]:
    arret = arret or threading.Event()
    dossier_rapports = Path(dossier_rapports)
    dossier_rapports.mkdir(parents=True, exist_ok=True)
    bilan = Bilan(client, dossier_rapports / "passage-en-cours.json", maintenant, mode)
    bilan.clore_precedent()
    if suivi:
        suivi.passage_debut(bilan.id, mode)
    vider_file(client, file)
    sources = [s for s in _sources(config, client, suivi) if s.activee]
    resultats = [ResultatSource(s.id, "en cours") for s in sources]
    envoi = EnvoiDirect(client, file, memoire, suivi)
    bilan.envoyer(resultats)
    bilan.suivre(resultats)

    def un_site(source: SourceConfig, res: ResultatSource) -> None:
        if arret.is_set():
            res.etat, res.motif = "incomplète", "arrêt demandé"
            return
        if suivi:
            suivi.source_debut(source.id)
        try:
            collecter(source, envoi.ajouter, res)
        except Exception as err:  # une source en panne ne doit pas faire perdre les autres
            res.etat, res.motif = "en erreur", f"{type(err).__name__} : {err}"[:200]
        if suivi:
            suivi.source_fin(source.id, res.etat, compteurs(res), res.motif)

    try:
        with ThreadPoolExecutor(min(SITES_EN_PARALLELE, len(sources) or 1), thread_name_prefix="site") as equipe:
            list(equipe.map(un_site, sources, resultats))
    finally:
        envoi.fermer()
        bilan.arreter_suivi()
    etat = "arrete" if arret.is_set() else "termine"
    markdown = bilan.envoyer(resultats, etat)
    jour = maintenant.astimezone(PARIS).date().isoformat()
    chemin = dossier_rapports / f"rapport-{jour}.md"
    chemin.write_text(markdown, encoding="utf-8")
    if suivi:
        suivi.passage_fin(etat)
    return chemin, envoi
