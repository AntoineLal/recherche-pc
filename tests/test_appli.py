"""Fenêtre de l'application : la page de connexion si le PC n'est pas relié, sinon l'état."""
import json

from recherche_pc import appli
from recherche_pc.appli import configuration_valide, ouvrir_fenetre
from recherche_pc.suivi import Suivi


class FauxWebview:
    def __init__(self):
        self.fenetres = []
        self.ouvert = None

    def create_window(self, titre, url=None, html=None, **kwargs):
        self.fenetres.append({"titre": titre, "url": url, "html": html})

    def start(self):
        self.ouvert = self.fenetres[-1]["url"]


def ecrire_config(dossier, relie=True):
    cfg = dossier / "config.local.json"
    donnees = {"nas_url": "https://nas.example", "dossier_donnees": "donnees"}
    if relie:
        donnees["cle_pc"] = "k"
    cfg.write_text(json.dumps(donnees), encoding="utf-8")
    return cfg


def test_relie_ouvre_l_etat(tmp_path, monkeypatch):
    monkeypatch.setattr(appli, "_superviseur", lambda *a: None)
    cfg = ecrire_config(tmp_path)
    Suivi(tmp_path / "donnees").mode("leger", "https://nas.example", None)
    faux = FauxWebview()
    assert ouvrir_fenetre(cfg, webview=faux) == 0
    assert faux.fenetres[0]["url"].endswith("/")
    assert faux.fenetres[0]["url"].startswith("http://127.0.0.1:")


def test_non_relie_ouvre_la_page_de_connexion(tmp_path, monkeypatch):
    monkeypatch.setattr(appli, "_superviseur", lambda *a: None)
    cfg = ecrire_config(tmp_path, relie=False)
    faux = FauxWebview()
    ouvrir_fenetre(cfg, webview=faux)
    assert faux.fenetres[0]["url"].endswith("/appairage")


def test_configuration_valide_detectee(tmp_path):
    assert configuration_valide(ecrire_config(tmp_path)) is True
    assert configuration_valide(tmp_path / "absent.json") is False


def test_mode_declare_au_demarrage(tmp_path):
    from recherche_pc.config import charger_config
    from recherche_pc.suivi import lire_etat

    cfg = charger_config(ecrire_config(tmp_path))
    appli.mode_initial(cfg)
    assert lire_etat(cfg.dossier_donnees)["etat"]["mode"] in ("leger", "complet")
