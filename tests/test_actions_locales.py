"""Actions de la fenêtre, et refus de tout ce qui viendrait d'un autre site."""
import http.client
import json
import threading

import pytest

from recherche_pc.config import charger_config
from recherche_pc.tableau import creer_serveur


class FauxMoteur:
    def __init__(self):
        self.appels, self.refus = [], ""

    def lancer(self, sites=None):
        self.appels.append(("lancer", sites))
        return self.refus

    def arreter_passage(self):
        self.appels.append(("arreter", None))
        return self.refus

    def verifier_nas(self):
        self.appels.append(("verifier", None))

    def config_changee(self):
        pass

    def resume(self):
        return {"pret": True, "en_cours": False, "arret_demande": False, "prochain": None}


@pytest.fixture
def serveur(tmp_path):
    cfg = tmp_path / "config.local.json"
    cfg.write_text(json.dumps({"nas_url": "https://nas.example", "cle_pc": "SECRET"}), encoding="utf-8")
    s = creer_serveur(tmp_path / "donnees", port=0, config_chemin=cfg, moteur=FauxMoteur())
    s.cfg = cfg
    threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    yield s
    s.shutdown()
    s.server_close()


def appel(s, methode, chemin, corps=None, **entetes):
    c = http.client.HTTPConnection("127.0.0.1", s.server_port, timeout=5)
    h = {"Content-Type": "application/json", **{k.replace("_", "-"): v for k, v in entetes.items()}}
    c.request(methode, chemin, None if corps is None else json.dumps(corps), h)
    r = c.getresponse()
    return r.status, json.loads(r.read())


def test_lancer_arreter_et_sites(serveur):
    assert appel(serveur, "POST", "/local/lancer", {})[0] == 200
    assert appel(serveur, "POST", "/local/lancer", {"sites": ["orange"]})[0] == 200
    assert appel(serveur, "POST", "/local/lancer", {"sites": []})[0] == 400
    assert appel(serveur, "POST", "/local/arreter", {})[0] == 200


def test_un_autre_site_ne_peut_ni_lire_ni_agir(serveur):
    assert appel(serveur, "POST", "/local/lancer", {}, Origin="https://mechant.example")[0] == 403
    assert appel(serveur, "POST", "/local/deconnecter", {}, Content_Type="text/plain")[0] == 403
    assert appel(serveur, "GET", "/etat", Host="mechant.example")[0] == 403
    assert charger_config(serveur.cfg).cle_pc == "SECRET"
    assert appel(serveur, "POST", "/local/lancer", {}, Origin=f"http://127.0.0.1:{serveur.server_port}")[0] == 200


def test_une_cle_ne_vient_que_du_nas_choisi_ici(serveur):
    assert appel(serveur, "GET", "/local/appairer/statut?id=1&nas=https://mechant.example")[0] == 404


def test_etat_sans_la_cle(serveur):
    code, d = appel(serveur, "GET", "/etat")
    assert code == 200 and d["actions"] and d["nas_url"] == "https://nas.example" and d["machine"]["nom"]
    assert "SECRET" not in json.dumps(d)


def test_reglages(serveur):
    assert appel(serveur, "POST", "/local/reglages", {"passages_par_jour": 3, "mode": "leger"})[0] == 200
    cfg = charger_config(serveur.cfg)
    assert (cfg.passages_par_jour, cfg.mode, cfg.cle_pc) == (3, "leger", "SECRET")
    for faux in ({"passages_par_jour": 50}, {"passages_par_jour": True}, {"mode": "x"}, {"mode": []}, {"cle_pc": "autre"}):
        assert appel(serveur, "POST", "/local/reglages", faux)[0] == 400, faux
    assert appel(serveur, "POST", "/local/reglages", {"demarrage": True})[0] == 409      # pas d'exécutable en développement


def test_page_seule_sans_application(tmp_path):
    s = creer_serveur(tmp_path, port=0)
    threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    try:
        assert appel(s, "POST", "/local/lancer", {})[0] == 409 and appel(s, "GET", "/etat")[1]["actions"] is False
    finally:
        s.shutdown()
        s.server_close()
