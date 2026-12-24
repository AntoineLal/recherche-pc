"""Contrôleur : prend les commandes du NAS et de la fenêtre (lancer, arrêter), et suit le passage en cours."""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from recherche_pc.nas import NASInjoignable, NASRefus

log = logging.getLogger(__name__)


class Controleur:
    def __init__(self, client, telemetrie, lancer: Callable[[threading.Event, list[str] | None], tuple[int, str]],
                 intervalle: float = 10.0, intervalle_actif: float = 5.0, intervalle_etat: float = 30.0,
                 contact: Callable[[bool, str, bool], None] = lambda ok, erreur, cle_refusee: None):
        """`contact` reçoit le résultat de chaque échange avec le NAS : joint ou non, pourquoi, et si la clé est refusée."""
        self.client = client
        self.telemetrie = telemetrie
        self.lancer = lancer
        self.intervalle = intervalle
        self.intervalle_actif = intervalle_actif     # pendant un passage, le NAS suit en direct
        self.intervalle_etat = intervalle_etat       # au repos, l'état part moins souvent que les commandes ne sont lues
        self.contact = contact
        self._verrou = threading.Lock()              # la fenêtre, l'icône et le NAS peuvent demander en même temps
        self._reveil = threading.Event()
        self._etat_parti = (float("-inf"), False)
        self._fil: threading.Thread | None = None
        self._arret: threading.Event | None = None
        self._resultat: tuple[int, str] | None = None
        self._attente_fin: list[int] = []  # commandes prises, à conclure quand le passage se termine

    def en_cours(self) -> bool:
        return self._fil is not None and self._fil.is_alive()

    def arret_demande(self) -> bool:
        return self.en_cours() and self._arret.is_set()

    def reveiller(self) -> None:
        """Le prochain tour part maintenant, avec l'état."""
        self._etat_parti = (float("-inf"), False)
        self._reveil.set()

    def tour(self, etat: dict) -> None:
        try:                                         # d'abord : si le NAS ne répond pas, inutile d'attendre trois fois
            commandes = self.client.lire_commandes()
        except NASInjoignable:
            return self.contact(False, "le NAS ne répond pas", False)
        except NASRefus as err:
            return self.contact(False, "le NAS ne reconnaît plus ce PC" if err.status == 401 else str(err), err.status == 401)
        self.contact(True, "", False)
        quand, actif = self._etat_parti
        if self.en_cours() or actif or time.monotonic() - quand >= self.intervalle_etat:
            self._etat_parti = (time.monotonic(), self.en_cours())
            self.telemetrie.pousser_etat(etat)
        self.telemetrie.pousser_journal()
        self._conclure_si_fini()
        for c in commandes:
            if c.get("statut", "en_attente") == "en_attente":       # le NAS n'envoie que celles qui attendent
                self._traiter(c)

    def _traiter(self, c: dict) -> None:
        if c["action"] == "lancer":
            if self.en_cours():
                return self._repondre(c["id"], "refusee", "passage déjà en cours")
            if not self._repondre(c["id"], "prise", ""):
                return                               # un autre PC l'a prise, ou le NAS ne le saurait pas
            self._attente_fin.append(c["id"])
            self._demarrer(c.get("sites"))
        elif c["action"] == "arreter":
            if not self.en_cours():
                return self._repondre(c["id"], "refusee", "aucun passage en cours")
            self._repondre(c["id"], "prise", "")
            self._attente_fin.append(c["id"])
            self._arret.set()
        else:
            self._repondre(c["id"], "refusee", "action inconnue")

    def lancer_seul(self, sites: list[str] | None = None) -> bool:
        """Passage sans commande du NAS : horaire, fenêtre ou icône. Ne fait rien si un passage tourne déjà."""
        return self._demarrer(sites)

    def arreter_seul(self) -> bool:
        if not self.en_cours():
            return False
        self._arret.set()
        self.reveiller()
        return True

    def _demarrer(self, sites: list[str] | None = None) -> bool:
        with self._verrou:
            if self.en_cours():
                return False
            self._arret = threading.Event()
            self._resultat = None
            self._fil = threading.Thread(target=self._passage, args=(self._arret, sites), daemon=True)
            self._fil.start()
        self.reveiller()
        return True

    def _passage(self, arret: threading.Event, sites: list[str] | None) -> None:
        try:
            self._resultat = self.lancer(arret, sites)
        except Exception as err:  # le NAS doit savoir pourquoi, et le prochain passage doit pouvoir partir
            self._resultat = (1, f"passage interrompu : {type(err).__name__} : {err}"[:300])
        finally:
            self.reveiller()

    def _conclure_si_fini(self) -> None:
        if self._attente_fin and not self.en_cours():
            code, message = self._resultat or (1, "passage interrompu")
            for id in self._attente_fin:
                self._repondre(id, "faite", message)
            self._attente_fin = []

    def _repondre(self, id: int, statut: str, resultat: str) -> bool:
        try:
            self.client.repondre_commande(id, statut, resultat)
        except NASRefus:
            return False
        except NASInjoignable:
            pass                                     # le NAS l'a peut-être notée : on fait ce qui est demandé
        return True

    def boucle(self, arret_global: threading.Event, etat: Callable[[], dict],
               passage_du: Callable[[], bool] = lambda: False) -> None:
        while not arret_global.is_set():
            self._reveil.clear()
            try:
                self.tour(etat())
                if not self.en_cours() and passage_du():
                    self.lancer_seul()
            except Exception:                        # un fichier illisible ne doit pas arrêter le contrôle
                log.exception("tour de contrôle interrompu")
            self._reveil.wait(self.intervalle_actif if self.en_cours() else self.intervalle)
        if self.en_cours():                          # programme fermé ou PC délié : le passage s'arrête proprement
            self._arret.set()
