"""Lecture d'un site de bout en bout, avec de fausses pages : aucun accès réseau."""
import json

import httpx
import pytest

from recherche_pc.annonce import lire_date
from recherche_pc.collecte import PREMIERES_SANS_DATE, collecter
from recherche_pc.lecture_web import LecteurWeb, SiteBloque, delai_robots
from recherche_pc.memoire import Memoire
from recherche_pc.nas import SourceConfig

DEBUT = lire_date("2026-12-08")
SOURCE = SourceConfig("acme", 1, "acme.example", "js", True)
PLAN = {"entreprise": "Acme", "lecteur": "plan", "adresse": "https://acme.example/sitemap.xml", "fiche": r"/job/",
        "ville": r"/job/([^/]+)/"}


def fiche(titre="Data Analyst", pays="France", date="2026-12-20", ville="Paris", texte="Analyser. " * 40):
    d = {"@type": "JobPosting", "title": titre, "datePosted": date, "description": f"<p>{texte}</p>",
         "hiringOrganization": {"name": "Acme SA"}, "jobLocation": {"address": {"addressLocality": ville, "addressCountry": pays}}}
    return f'<html><script type="application/ld+json">{json.dumps(d)}</script></html>'


class Site:
    """Un faux site : chemin -> réponse. Retient ce qui a été demandé."""

    def __init__(self, pages):
        self.pages, self.demandes = pages, []

    def __call__(self, req):
        chemin = req.url.raw_path.decode()
        if chemin == "/robots.txt":
            return httpx.Response(200, text=self.pages.get(chemin, ""))
        self.demandes.append(chemin)
        r = self.pages.get(chemin, 404)
        return httpx.Response(r) if isinstance(r, int) else httpx.Response(200, text=r)


def plan(*chemins, date="2026-12-21"):
    return "<urlset>" + "".join(f"<url><loc>https://acme.example{c}</loc><lastmod>{date}</lastmod></url>" for c in chemins) + "</urlset>"


@pytest.fixture
def lancer(tmp_path):
    memoire = Memoire(tmp_path / "m.db")

    def _lancer(site, config=PLAN, retenir=True, **kw):
        recues = []

        def envoyer(o, cle):
            recues.append(o)
            if retenir:
                memoire.retenir(o.source, [cle], "envoyée")
        web = LecteurWeb(transport=httpx.MockTransport(site), delai=0.0)
        return collecter(SOURCE, web, memoire, envoyer, DEBUT, site=config, **kw), recues
    _lancer.memoire = memoire
    return _lancer


def test_offre_lue_puis_jamais_rouverte(lancer):
    site = Site({"/sitemap.xml": plan("/job/paris/1"), "/job/paris/1": fiche()})
    res, offres = lancer(site)
    assert res.etat == "complète" and res.nouvelles == 1
    o = offres[0]
    assert (o.intitule, o.entreprise, o.lieu, o.publie_le[:10], o.date_estimee) == ("Data Analyst", "Acme SA", "Paris", "2026-12-20", False)
    res, offres = lancer(site)
    assert (res.nouvelles, res.deja_vues, offres) == (0, 1, []) and site.demandes.count("/job/paris/1") == 1


def test_etranger_ecarte_et_ville_apprise(lancer):
    site = Site({"/sitemap.xml": plan("/job/berlin/3", "/job/berlin/2", "/job/lyon/1"), "/job/berlin/3": fiche(pays="Germany"),
                 "/job/lyon/1": fiche(ville="Lyon")})
    res, offres = lancer(site)
    assert [o.lieu for o in offres] == ["Lyon"] and "/job/berlin/2" not in site.demandes


def test_ancienne_ecartee(lancer):
    site = Site({"/sitemap.xml": plan("/job/paris/1"), "/job/paris/1": fiche(date="2026-10-01")})
    res, offres = lancer(site)
    assert offres == [] and res.anciennes == 1 and res.etat == "complète"


def test_page_en_panne_relue_au_passage_suivant(lancer):
    pages = {"/sitemap.xml": plan("/job/paris/1"), "/job/paris/1": 404}
    site = Site({**pages, "/job/paris/1": 301})
    res, _ = lancer(site)
    assert res.en_echec == 1 and res.etat == "incomplète"
    site.pages["/job/paris/1"] = fiche()
    assert lancer(site)[0].nouvelles == 1


def test_offre_non_confiee_au_nas_est_relue(lancer):
    site = Site({"/sitemap.xml": plan("/job/paris/1"), "/job/paris/1": fiche()})
    lancer(site, retenir=False)                         # programme fermé avant l'envoi
    assert lancer(site)[0].nouvelles == 1


@pytest.mark.parametrize("reponse", [403, 429])
def test_un_refus_arrete_le_site(lancer, reponse):
    site = Site({"/sitemap.xml": plan("/job/paris/2", "/job/paris/1"), "/job/paris/2": reponse, "/job/paris/1": fiche()})
    res, offres = lancer(site)
    assert res.etat == "bloquée" and offres == [] and "/job/paris/1" not in site.demandes


def test_robots_txt_respecte(lancer):
    site = Site({"/robots.txt": "User-agent: *\nDisallow: /job/", "/sitemap.xml": plan("/job/paris/1"), "/job/paris/1": fiche()})
    res, _ = lancer(site)
    assert res.etat == "bloquée" and "robots.txt" in res.motif and "/job/paris/1" not in site.demandes


def test_delai_demande_par_robots():
    assert delai_robots("User-agent: *\nCrawl-delay: 10") == 10
    assert delai_robots("User-agent: autre\nCrawl-delay: 10") == 0
    assert delai_robots("User-agent: *\nCrawl-delay: 900") == 15


def test_arret_demande(lancer):
    site = Site({"/sitemap.xml": plan("/job/paris/1"), "/job/paris/1": fiche()})
    web = LecteurWeb(transport=httpx.MockTransport(site), delai=0.0)
    web.arret.set()
    res = collecter(SOURCE, web, lancer.memoire, lambda o, c: None, DEBUT, site=PLAN)
    assert res.etat == "incomplète" and res.motif == "arrêt demandé"


def test_duree_maximale_la_suite_au_prochain_passage(lancer):
    site = Site({"/sitemap.xml": plan("/job/paris/2", "/job/paris/1"), "/job/paris/2": fiche(), "/job/paris/1": fiche()})
    temps = iter([0, 1, 9999])
    res, offres = lancer(site, horloge=lambda: next(temps))
    assert len(offres) == 1 and res.etat == "incomplète" and "prochain passage" in res.motif
    assert lancer(site)[0].nouvelles == 1


def item(i, lieu="Lyon, FR, 69003"):
    return (f"<item><title>Poste {i} (H/F) ({lieu})</title><description><![CDATA[&lt;p&gt;{'Texte utile. ' * 30}&lt;/p&gt;]]></description>"
            f"<link>https://acme.example/job/x/{i}/</link><g:id>{i}</g:id><g:location>{lieu}</g:location></item>")


def test_flux_sans_date_premier_passage_limite_aux_plus_recentes(lancer):
    config = {"entreprise": "Acme", "lecteur": "flux_successfactors", "sans_date": True, "adresse": "https://acme.example/sitemal.xml"}
    n = PREMIERES_SANS_DATE + 10
    site = Site({"/sitemal.xml": "".join(item(i) for i in range(1, n + 1)) + item(999, "Berlin, DE, 10829")})
    res, offres = lancer(site, config)
    assert res.nouvelles == PREMIERES_SANS_DATE and res.anciennes == 10 and offres[0].source_id == str(n)
    assert (offres[0].intitule, offres[0].lieu, offres[0].code_postal, offres[0].date_estimee) == (f"Poste {n} (H/F)", "Lyon", "69003", True)
    site.pages["/sitemal.xml"] += item(n + 1)
    res, offres = lancer(site, config)
    assert [o.source_id for o in offres] == [str(n + 1)]            # ensuite, seulement ce qui vient de paraître
    assert site.demandes == ["/sitemal.xml"] * 2                    # aucune page ouverte


def test_liste_changee_est_signalee(lancer):
    res, _ = lancer(Site({"/sitemap.xml": "<html>refonte</html>"}))
    assert res.etat == "en erreur" and res.motif


def test_radancy_lieu_de_la_liste(lancer):
    liste = json.dumps({"results": '<div data-total-pages="1"><a href="/job/a/1" data-job-id="1"><span class="job-location">'
                                   'Nanterre, Île-de-France</span></a></div>'})
    class Radancy(Site):
        def __call__(self, req):
            return httpx.Response(200, text=liste) if req.url.path == "/r" else super().__call__(req)
    res, offres = lancer(Radancy({"/job/a/1": fiche(ville="France", titre="STAGE - Data")}),
                         {"entreprise": "Acme", "lecteur": "radancy", "hote": "acme.example", "chemin": "/r"})
    assert (offres[0].lieu, offres[0].contrat) == ("Nanterre", "Stage")


def test_adresse_complete_reduite_a_la_ville(lancer):
    site = Site({"/sitemap.xml": plan("/job/x/1"), "/job/x/1": fiche(ville="Rue Nungesser, 44860 Saint-Aignan, France")})
    o = lancer(site)[1][0]
    assert (o.lieu, o.code_postal) == ("Saint-Aignan", "44860")


def test_liste_non_triee_lue_jusqu_au_bout(lancer):
    vieilles = {f"/job/x/{i}": fiche(date="2026-01-01") for i in range(100, 130)}
    site = Site({"/sitemap.xml": plan(*vieilles, "/job/x/1"), "/job/x/1": fiche(), **vieilles})
    config = {k: v for k, v in PLAN.items() if k != "ville"}
    res, offres = lancer(site, {**config, "tout_lire": True})
    assert len(offres) == 1 and res.anciennes == 30
