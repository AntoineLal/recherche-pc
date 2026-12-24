"""Rester discret sous Windows : une icône près de l'horloge, et une seule copie du programme à la fois."""
from __future__ import annotations

import ctypes
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

NOM_SIGNAL = "Local\\recherche-pc-montrer"
ATTENTE_FENETRE = 20.0
_EXISTE_DEJA = 183
_SANS_FIN = 0xFFFFFFFF


class CopieUnique:
    """Un signal Windows nommé. La première copie l'attend ; une deuxième le déclenche (« montre-toi ») et s'arrête."""

    def __init__(self, nom: str = NOM_SIGNAL):
        self._noyau = ctypes.WinDLL("kernel32", use_last_error=True)
        self._noyau.CreateEventW.restype = ctypes.c_void_p
        self._noyau.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
        self._noyau.SetEvent.argtypes = [ctypes.c_void_p]
        self._noyau.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        self._noyau.CloseHandle.argtypes = [ctypes.c_void_p]
        ctypes.set_last_error(0)
        self._signal = self._noyau.CreateEventW(None, 0, 0, nom)
        self.premiere = ctypes.get_last_error() != _EXISTE_DEJA

    def appeler_l_autre(self) -> None:
        self._noyau.SetEvent(self._signal)

    def ecouter(self, montrer: Callable[[], None]) -> None:
        def boucle():
            while self._noyau.WaitForSingleObject(self._signal, _SANS_FIN) == 0:
                montrer()
        threading.Thread(target=boucle, daemon=True, name="copie-unique").start()

    def fermer(self) -> None:
        self._noyau.CloseHandle(self._signal)


def chemin_icone() -> Path:
    racine = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2] / "scripts"))
    return racine / "recherche-pc.ico"


class Icone:
    """Fermer la fenêtre la cache ; l'icône la rouvre ; « Quitter » arrête vraiment le programme."""

    def __init__(self, fenetre, titre: str, moteur=None):
        self.fenetre, self.titre, self.moteur = fenetre, titre, moteur
        self._quitte = self._prevenu = False
        self._icone = None

    def installer(self) -> None:
        """Attend que la fenêtre existe (elle se crée sur un autre fil), puis pose tout sur le fil de l'interface."""
        from System import Action  # noqa: PLC0415 : fourni par pywebview (pythonnet), Windows seulement
        limite = time.monotonic() + ATTENTE_FENETRE
        while self.fenetre.native is None or not self.fenetre.native.IsHandleCreated:
            if time.monotonic() > limite:
                raise RuntimeError("la fenêtre ne s'est pas créée")
            time.sleep(0.05)
        self.fenetre.native.Invoke(Action(self._poser))

    def _poser(self) -> None:
        import System.Windows.Forms as wf  # noqa: PLC0415
        from System.Drawing import Icon, SystemIcons  # noqa: PLC0415
        self._wf, forme = wf, self.fenetre.native
        dessin = Icon(str(chemin_icone())) if chemin_icone().exists() else SystemIcons.Application
        menu = wf.ContextMenuStrip()
        menu.Items.Add("Ouvrir").Click += lambda *_: self.montrer()
        if self.moteur:
            lancer, arreter = menu.Items.Add("Lancer la recherche"), menu.Items.Add("Arrêter la recherche")
            lancer.Click += lambda *_: self._dire(self.moteur.lancer() or "Recherche lancée.")
            arreter.Click += lambda *_: self._dire(self.moteur.arreter_passage() or "Arrêt demandé.")

            def a_jour(*_):
                r = self.moteur.resume()
                lancer.Enabled, arreter.Enabled = r["pret"] and not r["en_cours"], r["en_cours"] and not r["arret_demande"]
            menu.Opening += a_jour
        menu.Items.Add("Quitter").Click += lambda *_: self.quitter()
        self._icone = wf.NotifyIcon()
        self._icone.Icon, self._icone.Text, self._icone.ContextMenuStrip = dessin, self.titre, menu
        self._icone.MouseClick += lambda _, e: self.montrer() if e.Button == wf.MouseButtons.Left else None
        self._icone.Visible = True
        forme.Icon = dessin
        forme.FormClosing += self._fermeture

    def _fermeture(self, forme, args) -> None:
        """Seule la croix cache la fenêtre : l'arrêt de Windows n'est jamais retenu."""
        if not self._quitte and args.CloseReason == self._wf.CloseReason.UserClosing:
            args.Cancel = True
            forme.Hide()
            if not self._prevenu:
                self._prevenu = True
                self._icone.ShowBalloonTip(4000, self.titre, "Toujours actif ici. Clic droit pour quitter.",
                                           self._wf.ToolTipIcon.Info)
        else:
            self._icone.Visible = False

    def _dire(self, texte: str) -> None:
        self._icone.ShowBalloonTip(4000, self.titre, texte, self._wf.ToolTipIcon.Info)

    def notifier(self, texte: str) -> None:
        """Depuis un autre fil que celui de l'interface."""
        from System import Action  # noqa: PLC0415
        try:
            self.fenetre.native.Invoke(Action(lambda: self._dire(texte)))
        except Exception:               # fenêtre en train de se fermer : la notification n'a plus d'importance
            pass

    def montrer(self) -> None:
        self.fenetre.show()

    def quitter(self) -> None:
        self._quitte = True
        self._icone.Visible = False
        threading.Thread(target=self.fenetre.destroy, daemon=True).start()
