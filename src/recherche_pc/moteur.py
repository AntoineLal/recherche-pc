"""Le moteur de l'application : un seul passage à la fois, demandé par la fenêtre, l'icône, le NAS ou l'horaire."""
from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

from recherche_pc import windows
from recherche_pc.config import Config, ConfigError, charger_config
from recherche_pc.controleur import Controleur
from recherche_pc.depot import vider_file
from recherche_pc.file_locale import FileLocale
from recherche_pc.machine import fiche
from recherche_pc.mode import choisir_mode
from recherche_pc.nas import ClientNAS
from recherche_pc.passage import executer_passage
from recherche_pc.quotidien import Quotidien
from recherche_pc.sante import Sante
from recherche_pc.suivi import Suivi
from recherche_pc.telemetrie import Telemetrie
from recherche_pc.trouvailles import Trouvailles

INTERVALLE_SUPERVISEUR = 10.0
FIN_PASSAGE = 30.0


class Moteur:
    def __init__(self, config_chemin: Path, passage=executer_passage, client_factory=ClientNAS):
        self.config_chemin = Path(config_chemin)
        self.notifier: Callable[[str], None] = lambda texte: None      # posé par l'icône
        self._passage, self._client = passage, client_factory
        self._arret, self._reveil = threading.Event(), threading.Event()
        self._ctrl: Controleur | None = None
        self._quotidien: Quotidien | None = None
        self._suivi: Suivi | None = None

    # ---------- vie du programme ----------

    def demarrer(self) -> None:
        threading.Thread(target=self._superviser, daemon=True, name="superviseur").start()

    def arreter(self) -> None:
        self._arret.set()
        self._reveil.set()

    def config_changee(self) -> None:
        """PC relié, délié ou réglé : à prendre en compte tout de suite."""
        self._reveil.set()

    def _config(self) -> Config | None:
        try:
            return charger_config(self.config_chemin)
        except ConfigError:
            return None

    def _superviser(self) -> None:
        """Contrôle démarré dès que le PC est relié, relancé si le NAS ou la clé change, arrêté si le PC est délié."""
        active, arret, fil = None, None, None
        while not self._arret.is_set():
            cfg = self._config()
            voulue = (cfg.nas_url, cfg.cle_pc) if cfg else None
            if voulue != active or (fil and not fil.is_alive()):
                if fil:
                    arret.set()
                    self._ctrl.reveiller()
                    fil.join(FIN_PASSAGE)
                    self._ctrl = None
                active, arret, fil = voulue, threading.Event(), None
                if cfg:
                    self._ctrl = self._controleur(cfg)
                    fil = threading.Thread(target=self._ctrl.boucle, args=(arret, lambda: self._suivi.etat, self._quotidien), daemon=True)
                    fil.start()
            self._reveil.wait(INTERVALLE_SUPERVISEUR)
            self._reveil.clear()
        if fil:
            arret.set()
            self._ctrl.reveiller()

    def _controleur(self, cfg: Config) -> Controleur:
        client, dossier = self._client(cfg.nas_url, cfg.cle_pc), cfg.dossier_donnees
        if self._suivi is None:
            self._suivi = Suivi(dossier, reprendre=True)
        self._suivi.mode(choisir_mode(cfg.mode), cfg.nas_url, None)
        Trouvailles(dossier).elaguer()
        file, sante = FileLocale(dossier / "file"), Sante(dossier)
        self._quotidien = Quotidien(dossier, frequence=lambda: (self._config() or cfg).passages_par_jour)
        telemetrie = Telemetrie(client, dossier, complement=lambda: {
            "machine": fiche(dossier), "a_relire": sante.a_relire(), "en_attente": file.offres(),
            "auto": (self._config() or cfg).passages_par_jour})
        telemetrie.elaguer()

        def contact(ok: bool, erreur: str, cle_refusee: bool) -> None:
            self._suivi.nas(ok, erreur, cle_refusee)
            if ok and not ctrl.en_cours() and file.lots() and (n := vider_file(client, file)):
                self._suivi.noter("info", f"{n} lot(s) en attente renvoyé(s) au NAS")

        ctrl = Controleur(client, telemetrie, self._un_passage, contact=contact)
        return ctrl

    def _un_passage(self, arret: threading.Event, sites: list[str] | None) -> tuple[int, str]:
        cfg = charger_config(self.config_chemin)          # relue : le mode a pu être changé dans l'appli
        with windows.eveille():
            try:
                code, message = self._passage(cfg, cfg.mode, arret=arret, suivi=self._suivi, sites=sites)
            except Exception as err:
                self._suivi.passage_fin("echec")
                self._suivi.noter("erreur", f"passage interrompu : {type(err).__name__} : {err}"[:300])
                self.notifier("La recherche s'est arrêtée sur une erreur. Le détail est dans le journal.")
                raise
        nouvelles = (self._suivi.etat.get("passage") or {}).get("nouvelles") or 0
        if code == 0 and nouvelles and not arret.is_set():
            self.notifier(f"{nouvelles} nouvelle{'s' if nouvelles > 1 else ''} offre{'s' if nouvelles > 1 else ''} pour toi.")
        return code, message

    # ---------- demandes de la fenêtre et de l'icône ----------

    def lancer(self, sites: list[str] | None = None) -> str:
        """Lance un passage. Renvoie la raison si ce n'est pas possible, vide sinon."""
        if self._ctrl is None:
            return "Ce PC n'est pas encore relié au NAS."
        return "" if self._ctrl.lancer_seul(sites) else "Une recherche est déjà en cours."

    def arreter_passage(self) -> str:
        return "" if self._ctrl and self._ctrl.arreter_seul() else "Aucune recherche en cours."

    def verifier_nas(self) -> None:
        """Parle au NAS maintenant, et lui renvoie ce qui attend."""
        if self._ctrl:
            self._ctrl.reveiller()

    def resume(self) -> dict:
        ctrl = self._ctrl
        return {"pret": ctrl is not None, "en_cours": bool(ctrl and ctrl.en_cours()), "arret_demande": bool(ctrl and ctrl.arret_demande()),
                "prochain": self._quotidien.prochain() if self._quotidien else None}
