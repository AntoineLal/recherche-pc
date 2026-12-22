"""Les listes de chaque famille de sites, sur de petites réponses recopiées de leur forme réelle."""
import base64
import json
from datetime import datetime, timezone

import httpx

from recherche_pc.annonce import Annonce
from recherche_pc.fiche import lire_fiche
from recherche_pc.lecteurs import LECTEURS
from recherche_pc.lecture_web import LecteurWeb
from recherche_pc.sites import SITES

DEBUT = datetime(2026, 12, 8, tzinfo=timezone.utc)


def lire(site, repondre):
    demandes = []

    def serveur(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        demandes.append(str(req.url))
        return httpx.Response(200, text=repondre(req))
    web = LecteurWeb(transport=httpx.MockTransport(serveur), delai=0.0)
    return list(LECTEURS[site["lecteur"]](web, site, DEBUT)), demandes


def test_chaque_site_a_un_lecteur_connu():
    for domaine, s in SITES.items():
        assert s["entreprise"] and (s.get("indisponible") or s["lecteur"] in LECTEURS), domaine


def test_successfactors_le_pays_est_le_dernier_code():
    item = lambda i, lieu: f"<item><title>P{i} ({lieu})</title><link>https://x/{i}</link><g:id>{i}</g:id><g:location>{lieu}</g:location></item>"
    flux = item(1, "Charlotte, NC, US, 28202") + item(2, "Créteil, FR, 94000") + item(3, "FR") + item(4, "Nouméa, NC, 98800")
    annonces, _ = lire({"lecteur": "flux_successfactors", "adresse": "https://ex.com/sitemal.xml"}, lambda r: flux)
    assert [(a.source_id, a.lieu) for a in annonces] == [("4", "Nouméa"), ("3", "France"), ("2", "Créteil")]


def _plan(*entrees):
    return "<urlset>" + "".join(f"<url><loc>{u}</loc><lastmod>{d}</lastmod></url>" for u, d in entrees) + "</urlset>"


def test_plan_range_par_reference_codee():
    url = lambda ref: "https://ex.com/offer/11114-" + base64.b64encode(ref.encode()).decode().rstrip("=")
    xml = _plan(*[(url(r), "2026-12-22") for r in ("2019-12333", "2026-44596", "2026-45743")])
    site = {"lecteur": "plan", "adresse": "https://ex.com/s.xml", "fiche": "/offer/", "ordre": "reference64"}
    assert [a.url for a in lire(site, lambda r: xml)[0]] == [url("2026-45743"), url("2026-44596"), url("2019-12333")]


def test_plan_range_par_date():
    xml = _plan(("https://ex.com/o/900", "2026-12-10"), ("https://ex.com/o/1", "2026-12-20"), ("https://ex.com/o/2", "2026-10-01"))
    site = {"lecteur": "plan", "adresse": "https://ex.com/s.xml", "fiche": "/o/", "ordre": "date"}
    assert [a.url[-3:] for a in lire(site, lambda r: xml)[0]] == ["o/1", "900"]


def test_phenom_suit_les_pages():
    poste = lambda i: {"jobId": i, "title": f"P{i}", "city": "LE MANS", "country": "France", "postedDate": "2026-12-20T16:08:49.000+0000"}

    def repondre(req):
        n = int(req.url.params["from"])
        d = {"totalHits": 13, "data": {"jobs": [poste(i) for i in range(n, min(n + 10, 13))]}}
        return f'<script>x = {{"eagerLoadRefineSearch":{json.dumps(d)}, "a": 1}}</script>'
    annonces, demandes = lire({"lecteur": "phenom", "adresse": "https://ex.com/fr/fr"}, repondre)
    assert len(annonces) == 13 and len(demandes) == 2
    assert (annonces[0].lieu, annonces[0].url) == ("Le Mans", "https://ex.com/fr/fr/job/0")


def test_eightfold_garde_le_lieu_francais():
    d = {"data": {"count": 1, "positions": [{"id": 5, "displayJobId": "R5", "name": "Contrôleur", "postedTs": 1797897600,
                                             "standardizedLocations": ["Milano, MI, IT", "Paris, IDF, FR"]}]}}
    (a,), _ = lire({"lecteur": "eightfold", "hote": "ex.com", "groupe": "g.com"}, lambda r: json.dumps(d))
    assert (a.lieu, a.pays, a.source_id, a.publie_le.date().isoformat()) == ("Paris, IDF, FR", "FR", "R5", "2026-12-22")


def test_oracle_montre_la_page_publique_et_lit_l_interface():
    d = {"items": [{"TotalJobsCount": 1, "requisitionList": [{"Id": "851", "Title": "Acheteur", "PostedDate": "2026-12-21",
                                                              "PrimaryLocation": "Limoges, France", "PrimaryLocationCountry": "FR"}]}]}
    (a,), _ = lire({"lecteur": "oracle", "hote": "ex.com", "numero": "CX_1", "france": "3"}, lambda r: json.dumps(d))
    assert a.url.endswith("/sites/CX_1/job/851") and "RequisitionDetails" in a.page
    detail = {"items": [{"Title": "Acheteur", "PrimaryLocation": "Limoges, France", "PrimaryLocationCountry": "FR",
                         "ExternalDescriptionStr": "<p>Le poste</p>", "ExternalQualificationsStr": "<ul><li>SQL</li></ul>"}]}
    assert lire_fiche(a, json.dumps(detail)).description == "Le poste\n\n- SQL"


def test_bnp_s_arrete_quand_la_liste_recommence():
    carte = lambda i: (f'<article class="card-custom card-offer category-2"><a href="/emploi-carriere/offre-emploi/p{i}"></a>'
                       f'<div class="offer-type">CDI</div><div class="offer-location"><span></span> Puteaux, Île-de-France, France</div><h3>P{i}</h3></article>')
    pages = {"1": carte(1) + carte(2), "2": carte(3)}
    annonces, demandes = lire({"lecteur": "bnp", "adresse": "https://ex.com/france"}, lambda r: pages.get(r.url.params["page"], pages["1"]))
    assert [a.intitule for a in annonces] == ["P1", "P2", "P3"] and len(demandes) == 3
    assert (annonces[0].pays, annonces[0].contrat) == ("France", "CDI")


def test_dassault_systemes_texte_entier():
    ld = {"@type": "JobPosting", "title": "Analyste", "description": "coupé", "datePosted": "2026-12-21",
          "jobLocation": {"address": {"addressLocality": "Vélizy", "addressCountry": "France"}}}
    h = (f'<script type="application/ld+json">{json.dumps(ld)}</script><div class="ds-job-wrapper__desc-external" data-v><p>Texte entier</p>'
         '</div><div class="ds-job-wrapper__desc-privacy">mentions</div>')
    a = lire_fiche(Annonce(url="u"), h)
    assert (a.description, a.lieu) == ("Texte entier", "Vélizy")
