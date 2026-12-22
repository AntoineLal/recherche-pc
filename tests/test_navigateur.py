import http.server
import os
import threading
from pathlib import Path

import pytest

from recherche_pc.navigateur import Navigateur, filtrer_ressources


class FauxRequete:
    def __init__(self, type_):
        self.resource_type = type_


class FauxRoute:
    def __init__(self):
        self.action = None

    def abort(self):
        self.action = "abort"

    def continue_(self):
        self.action = "continue"


def test_images_et_polices_bloquees():
    route = FauxRoute()
    filtrer_ressources(route, FauxRequete("image"))
    assert route.action == "abort"


def test_documents_laisses_passer():
    route = FauxRoute()
    filtrer_ressources(route, FauxRequete("document"))
    assert route.action == "continue"


@pytest.mark.navigateur
def test_liste_chargee_par_la_page_et_bouton_voir_plus():
    """La page demande ses offres elle-même ; le programme lit ce qu'elle a reçu."""
    page = (b"<button class='plus' onclick='charger()'>Voir plus</button><script>let n=0;"
            b"function charger(){fetch('/api/offres',{method:'POST',body:String(n++)})}charger()</script>")

    class Gestionnaire(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self._repondre(page, "text/html")

        def do_POST(self):
            n = self.rfile.read(int(self.headers["Content-Length"])).decode()
            self._repondre(b'{"lot": %s}' % n.encode(), "application/json")

        def _repondre(self, corps, type_):
            self.send_response(200)
            self.send_header("Content-Type", type_)
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            self.wfile.write(corps)

        def log_message(self, *args):
            pass

    serveur = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Gestionnaire)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    try:
        r = Navigateur().reponses_json(f"http://127.0.0.1:{serveur.server_port}/", "/api/offres", ".plus", 2)
        assert r == [{"lot": 0}, {"lot": 1}, {"lot": 2}]
    finally:
        serveur.shutdown()


@pytest.mark.navigateur
def test_une_page_injoignable_ne_leve_pas():
    assert Navigateur().reponses_json("http://127.0.0.1:1/", "/api") == []


def test_version_empaquetee_cherche_chromium_dans_le_dossier_utilisateur(monkeypatch):
    from recherche_pc.navigateur import situer_chromium

    monkeypatch.delenv("PLAYWRIGHT_BROWSERS_PATH", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", r"C:\Users\x\AppData\Local")
    situer_chromium(fige=False)
    assert "PLAYWRIGHT_BROWSERS_PATH" not in os.environ
    situer_chromium(fige=True)
    assert os.environ["PLAYWRIGHT_BROWSERS_PATH"] == str(Path(r"C:\Users\x\AppData\Local") / "ms-playwright")
