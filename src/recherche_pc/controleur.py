"""Contrôleur : prend les commandes du NAS (lancer, arrêter), y répond, et suit le passage en cours."""
from __future__ import annotations

import threading
from collections.abc import Callable

from recherche_pc.nas import NASInjoignable, NASRefus


class Controleur:
    def __init__(self, client, telemetrie, lancer: Callable[[threading.Event], tuple[int, str]],
                 intervalle: float = 30.0, intervalle_actif: float = 5.0):
        self.client = client
        self.telemetrie = telemetrie
        self.lancer = lancer
        self.intervalle = intervalle
        self.intervalle_actif = intervalle_actif     # pendant un passage, le NAS suit en direct
        self._fil: threading.Thread | None = None
        self._arret: threading.Event | None = None
        self._resultat: tuple[int, str] | None = None
        self._attente_fin: list[int] = []  # commandes prises, à conclure quand le passage se termine

    def en_cours(self) -> bool:
        return self._fil is not None and self._fil.is_alive()

    def tour(self, etat: dict) -> None:
        self.telemetrie.pousser_etat(etat)
        self.telemetrie.pousser_journal()
        self._conclure_si_fini()
        try:
            commandes = self.client.lire_commandes()
        except (NASInjoignable, NASRefus):
            return
        for c in commandes:
            if c.get("statut") == "en_attente":
                self._traiter(c)

    def _traiter(self, c: dict) -> None:
        if c["action"] == "lancer":
            if self.en_cours():
                return self._repondre(c["id"], "refusee", "passage déjà en cours")
            self._repondre(c["id"], "prise", "")
            self._attente_fin.append(c["id"])
            self._demarrer()
        elif c["action"] == "arreter":
            if not self.en_cours():
                return self._repondre(c["id"], "refusee", "aucun passage en cours")
            self._repondre(c["id"], "prise", "")
            self._attente_fin.append(c["id"])
            self._arret.set()
        else:
            self._repondre(c["id"], "refusee", "action inconnue")

    def lancer_seul(self) -> bool:
        """Passage quotidien, sans commande du NAS. Ne fait rien si un passage tourne déjà."""
        if self.en_cours():
            return False
        self._demarrer()
        return True

    def _demarrer(self) -> None:
        self._arret = threading.Event()
        self._resultat = None
        self._fil = threading.Thread(target=self._passage, args=(self._arret,), daemon=True)
        self._fil.start()

    def _passage(self, arret: threading.Event) -> None:
        try:
            self._resultat = self.lancer(arret)
        except Exception as err:  # le NAS doit savoir pourquoi, et le prochain passage doit pouvoir partir
            self._resultat = (1, f"passage interrompu : {type(err).__name__} : {err}"[:300])

    def _conclure_si_fini(self) -> None:
        if self._attente_fin and not self.en_cours():
            code, message = self._resultat or (1, "passage interrompu")
            for id in self._attente_fin:
                self._repondre(id, "faite", message)
            self._attente_fin = []

    def _repondre(self, id: int, statut: str, resultat: str) -> None:
        try:
            self.client.repondre_commande(id, statut, resultat)
        except (NASInjoignable, NASRefus):
            pass

    def boucle(self, arret_global: threading.Event, etat: Callable[[], dict],
               passage_du: Callable[[], bool] = lambda: False) -> None:
        while not arret_global.is_set():
            self.tour(etat())
            if not self.en_cours() and passage_du():
                self.lancer_seul()
            arret_global.wait(self.intervalle_actif if self.en_cours() else self.intervalle)
