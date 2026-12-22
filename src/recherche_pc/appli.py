"""Fenêtre : page de connexion si le PC n'est pas relié, sinon l'état ; le contrôle des commandes démarre une fois relié."""
from __future__ import annotations

import html as html_lib
import sys
import threading
from pathlib import Path

from recherche_pc.config import ConfigError, charger_config
from recherche_pc.controleur import Controleur
from recherche_pc.mode import choisir_mode
from recherche_pc.nas import ClientNAS
from recherche_pc.quotidien import Quotidien
from recherche_pc.passage import executer_passage
from recherche_pc.suivi import Suivi, lire_etat
from recherche_pc.tableau import creer_serveur
from recherche_pc.telemetrie import Telemetrie

TITRE = "recherche-pc"
LARGEUR, HAUTEUR = 980, 720
INTERVALLE_SUPERVISEUR = 10.0


def dossier_application() -> Path:
    """Dossier de l'exécutable (version figée) ou racine du projet (version de développement)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def chemin_config() -> Path:
    return dossier_application() / "config.local.json"


def configuration_valide(config_chemin: Path) -> bool:
    try:
        charger_config(config_chemin)
        return True
    except ConfigError:
        return False


def _page_erreur(message: str) -> str:
    return ("<!doctype html><html lang='fr'><meta charset='utf-8'>"
            "<body style='font-family:system-ui;padding:24px'>"
            f"<h2>{html_lib.escape(TITRE)}</h2><p>{html_lib.escape(message)}</p></body></html>")


def mode_initial(cfg) -> str:
    """Déclare le mode dès le démarrage : le NAS refuse un état sans mode, et il ne doit pas attendre le premier passage."""
    mode = choisir_mode(cfg.mode)
    Suivi(cfg.dossier_donnees).mode(mode, cfg.nas_url, None)
    return mode


def _controler(config_chemin: Path, arret: threading.Event) -> None:
    cfg = charger_config(config_chemin)
    mode_initial(cfg)
    client = ClientNAS(cfg.nas_url, cfg.cle_pc)
    telemetrie = Telemetrie(client, cfg.dossier_donnees)
    ctrl = Controleur(client, telemetrie, lambda a: executer_passage(cfg, cfg.mode, arret=a))
    ctrl.boucle(arret, lambda: lire_etat(cfg.dossier_donnees).get("etat") or {}, Quotidien(cfg.dossier_donnees))


def _superviseur(config_chemin: Path, arret: threading.Event) -> None:
    """Démarre le contrôle des commandes dès que le PC est relié (et le relance si la clé change)."""
    fil = None
    while not arret.is_set():
        if fil is None and configuration_valide(config_chemin):
            fil = threading.Thread(target=_controler, args=(config_chemin, arret), daemon=True)
            fil.start()
        arret.wait(INTERVALLE_SUPERVISEUR)


def _rester_discret(fenetre, copie) -> None:
    """Icône près de l'horloge. Si elle ne peut pas être posée, la fenêtre s'affiche et se ferme normalement."""
    from recherche_pc.discret import Icone  # noqa: PLC0415 : Windows seulement

    icone = Icone(fenetre, TITRE)
    try:
        icone.installer()
    except Exception:
        fenetre.show()
        return
    if copie:
        copie.ecouter(icone.montrer)


def ouvrir_fenetre(config_chemin: Path, webview=None, discret: bool = False, copie=None) -> int:
    """Ouvre la fenêtre (cachée si `discret` et PC déjà relié) et attend « Quitter ». Renvoie 0."""
    if webview is None:
        import webview  # noqa: PLC0415 : importé ici pour que les tests n'aient pas besoin de la fenêtre

    config_chemin = Path(config_chemin)
    try:
        dossier = charger_config(config_chemin).dossier_donnees
    except ConfigError:
        dossier = config_chemin.parent / "donnees"
    serveur = creer_serveur(dossier, port=0, config_chemin=config_chemin)
    threading.Thread(target=serveur.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True).start()
    arret = threading.Event()
    try:
        relie = configuration_valide(config_chemin)
        page = "/" if relie else "/appairage"
        fenetre = webview.create_window(TITRE, f"http://127.0.0.1:{serveur.server_port}{page}",
                              width=LARGEUR, height=HAUTEUR, min_size=(640, 480), hidden=discret and relie)
        threading.Thread(target=_superviseur, args=(config_chemin, arret), daemon=True).start()
        if fenetre is None:
            webview.start()
        else:
            webview.start(_rester_discret, (fenetre, copie))
    finally:
        arret.set()
        serveur.shutdown()
        serveur.server_close()
    return 0
