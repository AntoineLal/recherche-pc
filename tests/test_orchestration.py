import json
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from recherche_pc.config import Config
from recherche_pc.file_locale import FileLocale
from recherche_pc.nas import NASInjoignable, SourceConfig
from recherche_pc.offre import Offre
from recherche_pc.memoire import Memoire
from recherche_pc.orchestration import executer

PARIS = ZoneInfo("Europe/Paris")
MAINTENANT = datetime(2026, 12, 21, 10, 0, tzinfo=PARIS)


def offre(i):
    return Offre(source="ok", source_id=str(i), intitule="I", entreprise="E", description="d" * 300,
                 url=f"https://ok.example/{i}", lieu="Toulouse", publie_le="2026-12-20T08:00:00+01:00")


class FauxNAS:
    def __init__(self, hors_ligne=False):
        self.lots = []
        self.rapports = []
        self.hors_ligne = hors_ligne

    def lire_sources(self):
        if self.hors_ligne:
            raise NASInjoignable("hors ligne")
        return [SourceConfig("ok", 1, "ok.example", "sitemap", True),
                SourceConfig("bloq", 1, "bloq.example", "sitemap", True)]

    def deposer(self, lot):
        if self.hors_ligne:
            raise NASInjoignable("hors ligne")
        self.lots.append(list(lot))
        from recherche_pc.nas import ReponseDepot
        return ReponseDepot(acceptees=len(lot), doublons=0)

    def envoyer_passage(self, passage):
        if self.hors_ligne:
            raise NASInjoignable("hors ligne")
        self.rapports.append(passage)


def collecter(source, envoyer, res):
    if source.id == "ok":
        res.etat, res.listees, res.nouvelles = "complète", 2, 2
        envoyer(offre(1), "1")
        envoyer(offre(2), "2")
    else:
        res.etat, res.motif = "bloquée", "captcha"


def config(tmp_path):
    return Config("https://nas.example", "k", "leger", tmp_path / "donnees")


def lancer(tmp_path, nas, collecteur=collecter, **kw):
    file = FileLocale(tmp_path / "file")
    chemin, envoi = executer(config(tmp_path), MAINTENANT, nas, collecteur, file, Memoire(tmp_path / "m.db"),
                             tmp_path / "rapports", "leger", **kw)
    return chemin.read_text(encoding="utf-8"), envoi, file


def test_offres_deposees_et_rapport_ecrit(tmp_path):
    nas = FauxNAS()
    texte, envoi, file = lancer(tmp_path, nas)
    assert sum(len(l) for l in nas.lots) == 2 and envoi.envoyees == 2 and file.lots() == []
    assert "bloquée" in texte and "Tout est couvert" not in texte
    assert [p["etat"] for p in nas.rapports] == ["en_cours", "termine"]       # le NAS voit le passage dès le début


def test_offre_au_nas_avant_la_fin_du_passage(tmp_path):
    nas, vu = FauxNAS(), []

    def lent(source, envoyer, res):
        if source.id == "ok":
            envoyer(offre(1), "1")
            for _ in range(100):
                if nas.lots:
                    break
                time.sleep(0.05)
            vu.append(len(nas.lots))
        res.etat = "complète"
    lancer(tmp_path, nas, lent)
    assert vu == [1]


def test_sites_lus_en_meme_temps(tmp_path):
    ensemble = threading.Barrier(2, timeout=5)

    def collecteur(source, envoyer, res):
        ensemble.wait()                     # n'aboutit que si les deux sites tournent à la fois
        res.etat = "complète"
    texte, _, _ = lancer(tmp_path, FauxNAS(), collecteur)
    assert "Tout est couvert" in texte


def test_nas_hors_ligne_sans_copie_ecrit_un_rapport_vide(tmp_path):
    assert "Aucune source active" in lancer(tmp_path, FauxNAS(hors_ligne=True))[0]


def test_nas_hors_ligne_utilise_la_copie_des_sources_et_garde_les_offres(tmp_path):
    lancer(tmp_path, FauxNAS())
    texte, envoi, file = lancer(tmp_path, FauxNAS(hors_ligne=True))
    assert "bloquée" in texte and envoi.en_file == 2 and file.lots()


def test_passage_ecrit_l_etat_local_avec_les_sources(tmp_path):
    from recherche_pc.suivi import Suivi, lire_etat

    h = lambda: MAINTENANT
    suivi = Suivi(tmp_path / "donnees", horloge=h)
    lancer(tmp_path, FauxNAS(), suivi=suivi)
    etat = lire_etat(tmp_path / "donnees", horloge=h)["etat"]
    assert etat["passage"]["etat"] == "termine" and etat["source"] is None
    assert etat["sources"]["ok"]["etat"] == "complète" and etat["sources"]["bloq"]["etat"] == "bloquée"


def test_une_source_qui_plante_n_arrete_pas_les_autres(tmp_path):
    def avec_panne(source, envoyer, res):
        if source.id == "ok":
            raise KeyError("url")
        collecter(source, envoyer, res)

    nas = FauxNAS()
    lancer(tmp_path, nas, avec_panne)
    sources = {r["id"]: r for r in nas.rapports[-1]["resume"]["sources"]}
    assert sources["ok"]["etat"] == "en erreur" and "KeyError" in sources["ok"]["motif"]
    assert sources["bloq"]["etat"] == "bloquée"


def test_arret_demande_avant_les_sites(tmp_path):
    arret = threading.Event()
    arret.set()
    nas = FauxNAS()
    lancer(tmp_path, nas, arret=arret)
    assert nas.lots == [] and nas.rapports[-1]["etat"] == "arrete"


def test_passage_coupe_net_declare_arrete_au_suivant(tmp_path):
    (tmp_path / "rapports").mkdir()
    (tmp_path / "rapports" / "passage-en-cours.json").write_text(
        json.dumps({"id": 5, "debut": "2026-12-20T10:00:00+01:00", "maj": "2026-12-20T10:05:00+01:00", "etat": "en_cours",
                    "mode": "complet", "resume": {}}), encoding="utf-8")
    nas = FauxNAS()
    lancer(tmp_path, nas)
    assert (nas.rapports[0]["id"], nas.rapports[0]["etat"], nas.rapports[0]["fin"]) == (5, "arrete", "2026-12-20T10:05:00+01:00")


def test_relire_seulement_certains_sites(tmp_path):
    from recherche_pc.sante import Sante
    from recherche_pc.trouvailles import Trouvailles
    nas = FauxNAS()
    lancer(tmp_path, nas)
    entier = (tmp_path / "rapports" / "dernier-passage.json").read_text(encoding="utf-8")
    (tmp_path / "rapports" / "dernier-passage.json").write_text("{}", encoding="utf-8")
    lancer(tmp_path, nas, sites=["bloq", "inconnu"])
    resume = nas.rapports[-1]["resume"]
    assert [s["id"] for s in resume["sources"]] == ["bloq"] and resume["cible"] == 2 and "debut" in entier
    assert (tmp_path / "rapports" / "dernier-passage.json").read_text(encoding="utf-8") == "{}"
    assert set(Sante(tmp_path / "donnees").lire()) == {"ok", "bloq"}       # l'autre site garde son dernier résultat
    assert Trouvailles(tmp_path / "donnees").lire()["total"] == 2
