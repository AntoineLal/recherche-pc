import json
import threading
import urllib.error
import urllib.request

from recherche_pc.suivi import Suivi
from recherche_pc.tableau import PAGE, creer_serveur


def demarrer(tmp_path):
    Suivi(tmp_path).mode("leger", "https://nas.example", None)
    s = creer_serveur(tmp_path, port=0)
    threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    return s


def test_ecoute_seulement_sur_la_boucle_locale(tmp_path):
    s = demarrer(tmp_path)
    try:
        assert s.server_address[0] == "127.0.0.1"
    finally:
        s.shutdown()
        s.server_close()


def test_etat_en_json(tmp_path):
    s = demarrer(tmp_path)
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{s.server_port}/etat") as r:
            donnees = json.loads(r.read())
        assert donnees["etat"]["mode"] == "leger"
        assert "vivant" in donnees and "journal" in donnees
    finally:
        s.shutdown()
        s.server_close()


def test_page_principale_et_404(tmp_path):
    s = demarrer(tmp_path)
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{s.server_port}/") as r:
            assert r.headers["Content-Type"].startswith("text/html")
            assert b"recherche-pc" in r.read()
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{s.server_port}/inconnu")
            assert False, "404 attendu"
        except urllib.error.HTTPError as err:
            assert err.code == 404
    finally:
        s.shutdown()
        s.server_close()


def test_page_n_utilise_jamais_innerhtml():
    assert "innerHTML" not in PAGE
    assert "textContent" in PAGE
