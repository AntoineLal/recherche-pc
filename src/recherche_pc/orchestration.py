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
from recherche_pc.sante import Sante
from recherche_pc.suivi import Suivi, compteurs
from recherche_pc.trouvailles import Trouvailles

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

    def __init__(self, client: ClientNAS, chemin: Path, debut: datetime, mode: str, cible: int | None = None):
        self.cible = cible      # nombre de sites relus ; None : passage entier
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
                       "fin": None if etat == "en_cours" else maj, "mode": self.mode, "etat": etat, "cible": self.cible,
                       "resume": donnees(self.mode, resultats, jour, self.cible), "rapport_md": markdown})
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
             arret: threading.Event | None = None, sites: list[str] | None = None) -> tuple[Path, EnvoiDirect]:
    """`sites` : relit seulement ceux-là, s'ils sont actifs sur le NAS."""
    arret = arret or threading.Event()
    dossier_rapports = Path(dossier_rapports)
    dossier_rapports.mkdir(parents=True, exist_ok=True)
    bilan = Bilan(client, dossier_rapports / "passage-en-cours.json", maintenant, mode, len(sites) if sites else None)
    bilan.clore_precedent()
    if suivi:
        suivi.passage_debut(bilan.id, mode, bilan.cible)
    if not sites:
        (dossier_rapports / "dernier-passage.json").write_text(json.dumps({"debut": maintenant.isoformat()}), encoding="utf-8")
    vider_file(client, file)
    actives = [s for s in _sources(config, client, suivi) if s.activee]
    sante = Sante(config.dossier_donnees)
    if actives:
        sante.garder(s.id for s in actives)
    sources = [s for s in actives if not sites or s.id in sites]
    if suivi:
        suivi.sources_prevues([s.id for s in sources])
    resultats = [ResultatSource(s.id, "en cours") for s in sources]
    envoi = EnvoiDirect(client, file, memoire, suivi, trouvailles=Trouvailles(config.dossier_donnees))
    bilan.envoyer(resultats)
    bilan.suivre(resultats)

    def noter_fin(source: SourceConfig, res: ResultatSource) -> None:
        alerte = sante.noter(res)
        if suivi:
            suivi.source_fin(source.id, res.etat, compteurs(res), res.motif)
            if alerte:
                suivi.noter("attention", alerte, source.id)

    def un_site(source: SourceConfig, res: ResultatSource) -> None:
        if arret.is_set():
            res.etat, res.motif = "incomplète", "arrêt demandé"
            noter_fin(source, res)
            return
        if suivi:
            suivi.source_debut(source.id)
        try:
            collecter(source, envoi.ajouter, res)
        except Exception as err:  # une source en panne ne doit pas faire perdre les autres
            res.etat, res.motif = "en erreur", f"{type(err).__name__} : {err}"[:200]
        noter_fin(source, res)

    try:
        with ThreadPoolExecutor(min(SITES_EN_PARALLELE, len(sources) or 1), thread_name_prefix="site") as equipe:
            list(equipe.map(un_site, sources, resultats))
    finally:
        envoi.fermer()
        bilan.arreter_suivi()
    etat = "arrete" if arret.is_set() else "termine"
    markdown = bilan.envoyer(resultats, etat)
    jour = maintenant.astimezone(PARIS).date().isoformat()
    chemin = dossier_rapports / (f"rapport-{jour}.md" if not sites else f"rapport-{jour}-partiel.md")
    chemin.write_text(markdown, encoding="utf-8")
    if suivi:
        suivi.passage_fin(etat, envoi.envoyees + envoi.en_file, envoi.acceptees, envoi.refusees)
    return chemin, envoi
