"""La fenêtre et l'icône. Tout ce qui cherche est dans moteur.py."""
from __future__ import annotations

import sys
import threading
from pathlib import Path

from recherche_pc.config import ConfigError, charger_config
from recherche_pc.moteur import Moteur
from recherche_pc.tableau import creer_serveur

TITRE = "Recherche PC"
LARGEUR, HAUTEUR = 980, 720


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


def _rester_discret(fenetre, copie, moteur) -> None:
    """Icône près de l'horloge. Si elle ne peut pas être posée, la fenêtre s'affiche et se ferme normalement."""
    from recherche_pc.discret import Icone  # noqa: PLC0415 : Windows seulement

    icone = Icone(fenetre, TITRE, moteur)
    try:
        icone.installer()
    except Exception:
        fenetre.show()
        return
    moteur.notifier = icone.notifier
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
    moteur = Moteur(config_chemin)
    serveur = creer_serveur(dossier, port=0, config_chemin=config_chemin, moteur=moteur)
    threading.Thread(target=serveur.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True).start()
    try:
        relie = configuration_valide(config_chemin)
        page = "/" if relie else "/appairage"
        fenetre = webview.create_window(TITRE, f"http://127.0.0.1:{serveur.server_port}{page}",
                              width=LARGEUR, height=HAUTEUR, min_size=(640, 480), hidden=discret and relie)
        moteur.demarrer()
        if fenetre is None:
            webview.start()
        else:
            webview.start(_rester_discret, (fenetre, copie, moteur))
    finally:
        moteur.arreter()
        serveur.shutdown()
        serveur.server_close()
    return 0
