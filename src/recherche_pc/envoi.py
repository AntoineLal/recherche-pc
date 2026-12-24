"""Envoi en direct : chaque offre part vers le NAS dans les secondes qui suivent sa lecture.

Un fil d'envoi regroupe ce qui arrive en 2 secondes (20 offres au plus, la limite du NAS). NAS injoignable : le lot
attend dans la file locale et repart dès que le NAS répond. Une annonce n'est retenue comme lue qu'une fois confiée
au NAS ou à la file : fermer le programme n'en fait perdre aucune.
"""
from __future__ import annotations

import queue
import threading
import time
from collections import Counter

from recherche_pc.depot import TAILLE_LOT, vider_file
from recherche_pc.nas import NASInjoignable, NASRefus

ATTENTE_LOT = 2.0
REPRISE_FILE = 60.0
_FIN = object()


class EnvoiDirect:
    def __init__(self, client, file, memoire, suivi=None, attente: float = ATTENTE_LOT, trouvailles=None):
        self.client, self.file, self.memoire, self.suivi = client, file, memoire, suivi
        self.attente, self.trouvailles = attente, trouvailles
        self.envoyees = self.acceptees = self.doublons = self.refusees = self.en_file = 0
        self._q: queue.Queue = queue.Queue()
        self._dernier_essai = 0.0
        self._fil = threading.Thread(target=self._boucle, daemon=True, name="envoi")
        self._fil.start()

    def ajouter(self, offre, cle: str) -> None:
        self._q.put((offre, cle))

    def fermer(self) -> None:
        """Envoie ce qui reste et attend la fin."""
        self._q.put(_FIN)
        self._fil.join()

    def _boucle(self) -> None:
        fini = False
        while not fini:
            premier = self._q.get()
            if premier is _FIN:
                return
            lot, limite = [premier], time.monotonic() + self.attente
            while len(lot) < TAILLE_LOT:
                try:
                    suivant = self._q.get(timeout=max(0.0, limite - time.monotonic()))
                except queue.Empty:
                    break
                if suivant is _FIN:
                    fini = True
                    break
                lot.append(suivant)
            try:
                self._envoyer(lot)
            except Exception as err:  # le fil d'envoi ne doit jamais mourir : ces annonces seront relues
                self._noter("erreur", f"envoi impossible ({type(err).__name__}) : {len(lot)} offre(s) seront relues")

    def _envoyer(self, lot: list) -> None:
        offres = [o for o, _ in lot]
        try:
            r = self.client.deposer(offres)
        except NASInjoignable:
            self._mettre_en_file(lot)
            return
        except NASRefus as err:
            if err.status in (400, 413) and len(lot) > 1:      # une offre invalide ne doit pas bloquer les autres
                for un in lot:
                    self._envoyer([un])
            elif err.status in (400, 413):
                self.refusees += 1
                self._retenir(lot, "refusée")
                self._noter("attention", f"offre refusée par le NAS : {offres[0].intitule[:80]} ({err})", offres[0].source)
            else:                                              # clé refusée ou NAS en panne : rien n'est perdu
                self._mettre_en_file(lot)
            return
        self.envoyees += len(lot)
        self.acceptees += r.acceptees
        self.doublons += r.doublons
        self._retenir(lot, "envoyée")
        if self.suivi:
            self.suivi.nas(True)
        for source, n in Counter(o.source for o in offres).items():
            premiere = next(o.intitule for o in offres if o.source == source)
            self._noter("info", f"{n} offre(s) envoyée(s) au NAS : {premiere[:90]}" + ("…" if n > 1 else ""), source)
        self._reprendre_file()

    def _mettre_en_file(self, lot: list) -> None:
        self.file.ajouter([o for o, _ in lot])
        self.en_file += len(lot)
        self._retenir(lot, "en file")
        self._dernier_essai = time.monotonic()
        if self.suivi:
            self.suivi.nas(False, "le NAS ne répond pas")
        self._noter("attention", f"NAS injoignable : {len(lot)} offre(s) gardée(s) sur le PC, renvoi automatique")

    def _reprendre_file(self) -> None:
        if self.file.lots() and time.monotonic() - self._dernier_essai >= REPRISE_FILE:
            self._dernier_essai = time.monotonic()
            n = vider_file(self.client, self.file)
            if n:
                self._noter("info", f"{n} lot(s) en attente renvoyé(s) au NAS")

    def _retenir(self, lot: list, issue: str) -> None:
        if self.trouvailles and issue != "refusée":
            self.trouvailles.ajouter([o for o, _ in lot])
        for o, cle in lot:
            self.memoire.retenir(o.source, [cle], issue)

    def _noter(self, niveau: str, texte: str, source: str | None = None) -> None:
        if self.suivi:
            self.suivi.noter(niveau, texte, source)
