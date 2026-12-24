"""Un passage de collecte, lancé par la ligne de commande, par la fenêtre ou par une commande du NAS."""
from __future__ import annotations

import threading
import time
from datetime import datetime, timezone

from recherche_pc.collecte import collecter
from recherche_pc.fenetre import JOURS, debut_de_collecte, jours_utiles
from recherche_pc.file_locale import FileLocale
from recherche_pc.lecture_web import LecteurWeb
from recherche_pc.memoire import Memoire
from recherche_pc.mode import choisir_mode
from recherche_pc.nas import ClientNAS, NASInjoignable, NASRefus
from recherche_pc.navigateur import NavigateurAbsent
from recherche_pc.orchestration import executer
from recherche_pc.ressources import PlafondCPU, RessourceIndisponible
from recherche_pc.suivi import Suivi

_plafond: PlafondCPU | None = None


def _plafonner(suivi: Suivi) -> None:
    """Une seule fois par programme : un plafond posé deux fois se cumulerait."""
    global _plafond
    if _plafond is None:
        plafond = PlafondCPU()
        try:
            plafond.attacher_processus_courant()
            _plafond = plafond
        except RessourceIndisponible as err:
            suivi.noter("attention", f"plafond processeur non posé : {err}")


class _SansNavigateur(LecteurWeb):
    def navigateur(self):
        raise NavigateurAbsent("ce site demande Chromium, absent ou désactivé (mode léger)")


def _duree_utile(client, memoire: Memoire) -> int:
    try:
        return memoire.duree(jours_utiles(client.lire_jours()), JOURS)
    except (NASInjoignable, NASRefus):
        return memoire.duree(None, JOURS)


def executer_passage(cfg, demande: str, arret: threading.Event | None = None,
                     suivi: Suivi | None = None, sites: list[str] | None = None) -> tuple[int, str]:
    """Lance un passage, sur tous les sites ou seulement `sites`. Renvoie (code, message) : 0 si le passage a tourné, 2 si la demande est invalide."""
    try:
        mode = choisir_mode(demande)
    except ValueError as err:
        return 2, str(err)
    arret = arret or threading.Event()
    suivi = suivi or Suivi(cfg.dossier_donnees)
    suivi.mode(mode, cfg.nas_url, None)
    _plafonner(suivi)
    maintenant, depart = datetime.now(timezone.utc), time.monotonic()
    web = (LecteurWeb if mode == "complet" else _SansNavigateur)(arret)
    memoire = Memoire(cfg.dossier_donnees / "memoire.db")
    client = ClientNAS(cfg.nas_url, cfg.cle_pc)
    try:
        debut = debut_de_collecte(maintenant, _duree_utile(client, memoire))
        _, envoi = executer(cfg, maintenant, client,
                            lambda source, envoyer, res: collecter(source, web, memoire, envoyer, debut, suivi, res=res),
                            FileLocale(cfg.dossier_donnees / "file"), memoire, cfg.dossier_donnees / "rapports", mode,
                            suivi=suivi, arret=arret, sites=sites)
    finally:
        web.fermer()
        memoire.fermer()
    attente = f", {envoi.en_file} en attente du NAS" if envoi.en_file else ""
    return 0, (f"{envoi.envoyees} offre(s) envoyée(s) dont {envoi.acceptees} nouvelle(s) pour le NAS{attente}, "
               f"en {(time.monotonic() - depart) / 60:.0f} min")
