"""Appairage depuis la page locale : demande, suivi, écriture de la configuration, déconnexion."""
import json
import threading
import urllib.error
import urllib.request

import httpx
import pytest

from recherche_pc.config import ConfigError, charger_config
from recherche_pc.nas import ClientNAS
from recherche_pc.tableau import creer_serveur


def faux_nas():
    etat = {"lu": False}

    def gestion(req):
        if req.method == "POST" and req.url.path == "/emploi/pc/api/appairage":
            return httpx.Response(200, json={"id": 7, "code": "123456", "expire_le": "2026-12-21T10:10:00+00:00"})
        if req.method == "GET" and req.url.path == "/emploi/pc/api/appairage/7":
            if not etat["lu"]:
                etat["lu"] = True
                return httpx.Response(200, json={"statut": "approuve", "cle": "CLE-REMISE"})
            return httpx.Response(200, json={"statut": "consomme"})
        return httpx.Response(404, json={"erreur": "inconnu"})
    return httpx.MockTransport(gestion)


@pytest.fixture
def serveur(tmp_path):
    cfg = tmp_path / "config.local.json"
    transport = faux_nas()
    s = creer_serveur(tmp_path / "donnees", port=0, config_chemin=cfg,
                      client_factory=lambda nas: ClientNAS(nas, transport=transport))
    threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    s.cfg = cfg
    yield s
    s.shutdown()
    s.server_close()


def url(s, chemin):
    return f"http://127.0.0.1:{s.server_port}{chemin}"


def post(s, chemin, corps):
    req = urllib.request.Request(url(s, chemin), data=json.dumps(corps).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read())


def get(s, chemin):
    try:
        with urllib.request.urlopen(url(s, chemin)) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read())


def test_page_de_connexion_servie(serveur):
    with urllib.request.urlopen(url(serveur, "/appairage")) as r:
        assert b"Se connecter" in r.read()


def test_demande_puis_approbation_ecrit_la_configuration(serveur):
    code, demande = post(serveur, "/local/appairer", {"nas_url": "https://nas.example/"})
    assert code == 200 and demande["code"] == "123456"
    code, statut = get(serveur, f"/local/appairer/statut?id=7&nas=https://nas.example")
    assert statut == {"statut": "approuve"}
    cfg = charger_config(serveur.cfg)
    assert cfg.cle_pc == "CLE-REMISE" and cfg.nas_url == "https://nas.example"


def test_adresse_invalide_refusee(serveur):
    code, corps = post(serveur, "/local/appairer", {"nas_url": "ftp://nas"})
    assert code == 400 and "Adresse" in corps["erreur"]


def test_deconnexion_retire_la_cle(serveur):
    post(serveur, "/local/appairer", {"nas_url": "https://nas.example"})
    get(serveur, "/local/appairer/statut?id=7&nas=https://nas.example")
    assert post(serveur, "/local/deconnecter", {})[0] == 200
    with pytest.raises(ConfigError):
        charger_config(serveur.cfg)
