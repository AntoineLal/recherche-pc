"""Un lecteur par famille de sites : il donne les annonces de la liste, les plus récentes d'abord.

Un lecteur ne décide rien : il ne fait que lire. Le tri (déjà lue, trop ancienne, à l'étranger) est dans collecte.py.
Chacun est un générateur : l'arrêt de la boucle appelante arrête aussi la lecture des pages suivantes.
"""
from __future__ import annotations

import base64
import binascii
import html as html_lib
import json
import re
from collections.abc import Iterator
from datetime import datetime, timezone
from urllib.parse import unquote, urljoin, urlsplit

from recherche_pc.annonce import Annonce, en_france, lire_date, ligne_html, texte_html

PAGES_MAX = 60
SOUS_PLANS_MAX = 12


class ListeIllisible(Exception):
    """La liste n'a pas pu être lue, ou n'a plus la forme attendue."""


def _page(web, url: str) -> str:
    statut, texte = web.lire(url)
    if statut != 200:
        raise ListeIllisible(f"liste indisponible ({statut or 'pas de réponse'})")
    return texte


def _numero(url: str, ordre: str | None = None) -> int:
    """Numéro de l'annonce dans son adresse : il grandit avec le temps, donc il donne l'ordre."""
    nombres = re.findall(ordre or r"\d+", urlsplit(url).path)
    return int(nombres[-1]) if nombres else 0


def _premier(motif: str, texte: str) -> str:
    m = re.search(motif, texte, re.DOTALL)
    return html_lib.unescape(m.group(1)).strip() if m else ""


# ---------- plan de site ----------

def _entrees(xml: str) -> list[tuple[str, datetime | None]]:
    sortie = []
    for bloc in re.findall(r"<url>(.*?)</url>", xml, re.DOTALL):
        loc = _premier(r"<loc>\s*(.*?)\s*</loc>", bloc)
        if loc:
            sortie.append((loc, lire_date(_premier(r"<lastmod>\s*(.*?)\s*</lastmod>", bloc))))
    return sortie


def plan(web, site: dict, debut: datetime) -> Iterator[Annonce]:
    """Plan de site : adresses modifiées depuis `debut`, le numéro d'annonce le plus grand d'abord."""
    racine = _page(web, site["adresse"])
    if "<sitemapindex" in racine:
        entrees = []
        for sous in re.findall(r"<loc>\s*(.*?)\s*</loc>", racine)[:SOUS_PLANS_MAX]:
            statut, xml = web.lire(html_lib.unescape(sous))
            if statut == 200:
                entrees += _entrees(xml)
    else:
        entrees = _entrees(racine)
    fiches = {u: d for u, d in entrees if re.search(site["fiche"], u) and (d is None or d >= debut)}
    if not entrees:
        raise ListeIllisible("plan de site vide")
    rang = {"date": lambda u: fiches[u].timestamp() if fiches[u] else 0, "reference64": _reference64}.get(
        site.get("ordre"), lambda u: _numero(u, site.get("ordre")))
    for url in sorted(fiches, key=rang, reverse=True):
        ville = _premier(site["ville"], unquote(url)) if site.get("ville") else ""
        yield Annonce(url=url, ville_url=ville.lower())


def _reference64(url: str) -> tuple[int, ...]:
    """Spie : la fin de l'adresse est la référence « 2026-44596 » codée en base 64."""
    code = url.rsplit("-", 1)[-1]
    try:
        return tuple(map(int, base64.b64decode(code + "=" * (-len(code) % 4)).decode().split("-")))
    except (binascii.Error, ValueError):
        return (0,)


# ---------- Radancy (Vinci, AXA) ----------

def radancy(web, site: dict, debut: datetime) -> Iterator[Annonce]:
    """Résultats de recherche limités à la France, 100 par page, les plus récents d'abord."""
    france = "3017382"      # identifiant GeoNames de la France, commun à tous les sites Radancy
    for page in range(1, PAGES_MAX + 1):
        brut = _page(web, f"https://{site['hote']}{site['chemin']}?ActiveFacetID={france}&CurrentPage={page}"
                     "&RecordsPerPage=100&Distance=50&RadiusUnitType=0&Keywords=&Location=&ShowRadius=False"
                     "&IsPagination=False&CustomFacetName=&FacetTerm=&FacetType=0"
                     f"&FacetFilters%5B0%5D.ID={france}&FacetFilters%5B0%5D.FacetType=2&FacetFilters%5B0%5D.Count=1"
                     "&FacetFilters%5B0%5D.Display=France&FacetFilters%5B0%5D.IsApplied=true"
                     "&FacetFilters%5B0%5D.FieldName=&SearchResultsModuleName=Search+Results"
                     "&SearchFiltersModuleName=Search+Filters&SortCriteria=1&SortDirection=1&SearchType=5")
        try:
            h = json.loads(brut)["results"]
        except (ValueError, KeyError, TypeError):
            raise ListeIllisible("réponse inattendue de la recherche") from None
        blocs = re.findall(r'<a href="([^"]+)"[^>]*data-job-id(.*?)(?=<a href="[^"]+"[^>]*data-job-id|$)', h, re.DOTALL)
        liens = {lien: suite for lien, suite in reversed(blocs)}
        if not liens and page == 1:
            raise ListeIllisible("aucune annonce dans la recherche")
        for lien in dict.fromkeys(lien for lien, _ in blocs):
            info = lambda nom: ligne_html(_premier(rf'class="[^"]*{nom}[^"]*">(.*?)</(?:span|li)>', liens[lien]))
            yield Annonce(url=urljoin(f"https://{site['hote']}", html_lib.unescape(lien)), pays="France",
                          lieu=info("job-location"), contrat=info("job-contract"))
        if page >= int(_premier(r'data-total-pages="(\d+)"', h) or 1):
            return


# ---------- SuccessFactors (Engie, Alstom) ----------

def flux_successfactors(web, site: dict, debut: datetime) -> Iterator[Annonce]:
    """Le flux public « sitemal.xml » : toutes les annonces, textes compris, en une seule requête. Sans date."""
    xml = _page(web, site["adresse"])
    annonces = []
    for bloc in re.findall(r"<item>(.*?)</item>", xml, re.DOTALL):
        lieu = _premier(r"<g:location>(.*?)</g:location>", bloc)
        parties = [p.strip() for p in lieu.split(",")]
        codes = [p for p in parties if re.fullmatch(r"[A-Z]{2}", p)]         # « Charlotte, NC, US, 28202 » : le pays est le dernier
        if not (en_france(codes[-1]) if codes else re.search(r"\bfrance\b", lieu, re.IGNORECASE)):
            continue
        titre = _premier(r"<title>(.*?)</title>", bloc)
        fin = f" ({lieu})"
        titre = titre[:-len(fin)] if titre.endswith(fin) else re.sub(r"\s*\([^()]*,[^()]*\)$", "", titre)
        numero = _premier(r"<g:id>(\d+)</g:id>", bloc)
        annonces.append((int(numero or 0), titre, parties, lieu, bloc))
    if not annonces:
        raise ListeIllisible("flux sans annonce en France")
    for numero, titre, parties, lieu, bloc in sorted(annonces, key=lambda a: a[0], reverse=True):
        lien = _premier(r"<link>(.*?)</link>", bloc)
        yield Annonce(url=lien, cle=str(numero or lien), source_id=str(numero or lien), intitule=titre, lieu="France" if en_france(parties[0]) else parties[0],
                      pays="FR", code_postal=next((p for p in parties if re.fullmatch(r"\d{5}", p)), ""),
                      description=texte_html(_premier(r"<description>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</description>", bloc)))


# ---------- Talentsoft (Dassault Aviation, CEA, MAIF…) ----------

def _champs_talentsoft(valeurs: list[str], ordre: list[str] | None) -> dict:
    """Chaque site choisit les champs de sa liste et leur ordre ; par défaut le contrat d'abord, le lieu en dernier."""
    if ordre:
        champs = dict(zip(ordre, valeurs))
    else:
        champs = {"contrat": valeurs[0] if valeurs else "", "lieu": valeurs[-1] if len(valeurs) > 1 else ""}
    if m := re.search(r"\((\d{2})\)", champs.pop("departement", "")):          # « Essonne (91) »
        champs["code_postal"] = m[1] + "000"
    return champs


def talentsoft(web, site: dict, debut: datetime) -> Iterator[Annonce]:
    base = f"https://{site['hote']}"
    for page in range(1, PAGES_MAX + 1):
        h = _page(web, f"{base}/offre-de-emploi/liste-offres.aspx?page={page}&LCID=1036")
        blocs = re.split(r'<li class="ts-offer-list-item|<div class="ts-offer-card ', h)[1:]
        if not blocs and page == 1:
            raise ListeIllisible("aucune annonce dans la liste")
        for bloc in blocs:
            lien = _premier(r'ts-offer-(?:list-item|card)__title-link[^>]*href="([^"]+)"', bloc)
            details = [ligne_html(x) for x in
                       re.findall(r"<li[^>]*>(.*?)</li>", _premier(r'(<ul class="ts-offer-(?:list-item__description|card-content__list).*?</ul>)', bloc), re.DOTALL)]
            dates = [d for x in details if (d := lire_date(x))]
            autres = [x for x in details if x and not lire_date(x) and not x.lower().startswith("réf")]
            if lien:
                yield Annonce(url=urljoin(base, lien), intitule=ligne_html(_premier(r"title-link[^>]*>(.*?)</a>", bloc)),
                              publie_le=dates[0] if dates else None, **_champs_talentsoft(autres, site.get("champs")))
        if f"page={page + 1}&" not in h:
            return


# ---------- Avature (TotalEnergies) ----------

def avature(web, site: dict, debut: datetime) -> Iterator[Annonce]:
    for page in range(PAGES_MAX):
        h = _page(web, f"{site['adresse']}/?jobRecordsPerPage=20&jobOffset={20 * page}")
        blocs = re.split(r'<div class="article__header__text">', h)[1:]
        if page == 0 and not blocs:
            raise ListeIllisible("aucune annonce dans la liste")
        n = 0
        for bloc in blocs:
            lien = _premier(r'href="([^"]+/JobDetail/[^"]+)"', bloc)
            if not lien:
                continue
            n += 1
            champ = lambda nom: _premier(rf'list-item-{nom}">(.*?)</li>', bloc)
            yield Annonce(url=lien, intitule=ligne_html(_premier(r"<a class=\"link\"[^>]*>(.*?)</a>", bloc)),
                          publie_le=lire_date(champ("jobCreationDate")), pays=champ("jobCountry"),
                          contrat=champ("employmentType"), entreprise=champ("jobEmployerCompany"))
        if n < 10:
            return


# ---------- Google Cloud Talent (Stellantis) ----------

def talent_cloud(web, site: dict, debut: datetime) -> Iterator[Annonce]:
    """L'interface publique que la page du site interroge : annonces complètes, 100 par page."""
    for page in range(PAGES_MAX):
        brut = _page(web, "https://jobsapi-google.m-cloud.io/api/job/search?pageSize=100"
                     f"&offset={100 * page}&companyName={site['societe']}&orderBy=posting_publish_time%20desc"
                     "&customAttributeFilter=primary_country%3D%22FR%22")
        try:
            resultats = json.loads(brut[brut.index("{"):brut.rindex("}") + 1]).get("searchResults") or []
        except ValueError:
            raise ListeIllisible("réponse inattendue de la recherche") from None
        for r in resultats:
            j = r.get("job") or {}
            url = str(j.get("seo_url") or j.get("url") or "")
            yield Annonce(url=url, cle=str(j.get("ref") or j.get("id") or url), source_id=str(j.get("ref") or j.get("id") or url),
                          intitule=str(j.get("title") or "").strip(), lieu=str(j.get("primary_city") or ""),
                          pays=str(j.get("primary_country") or ""), contrat=str(j.get("job_type") or ""),
                          publie_le=lire_date(str(j.get("open_date") or "")), description=texte_html(str(j.get("description") or "")))
        if len(resultats) < 100:
            return


# ---------- Phenom (Allianz) ----------

def phenom(web, site: dict, debut: datetime) -> Iterator[Annonce]:
    """La page de résultats porte ses annonces en JSON : 10 par page, France seulement, les plus récentes d'abord."""
    for page in range(PAGES_MAX):
        h = _page(web, f"{site['adresse']}/search-results?qcountry=France&sortBy=Most%20recent&from={10 * page}")
        try:
            i = h.index('"eagerLoadRefineSearch"')
            r = json.JSONDecoder().raw_decode(h[h.index("{", i):])[0]
            postes = r["data"]["jobs"]
        except (ValueError, KeyError, TypeError):
            raise ListeIllisible("réponse inattendue de la recherche") from None
        for j in postes:
            yield Annonce(url=f"{site['adresse']}/job/{j.get('jobId')}", source_id=str(j.get("jobId")),
                          intitule=str(j.get("title") or ""), lieu=str(j.get("city") or "").title(),
                          pays=str(j.get("country") or ""), contrat=str(j.get("employmentType") or ""),
                          publie_le=lire_date(str(j.get("postedDate") or "")))
        if len(postes) < 10 or 10 * (page + 1) >= int(r.get("totalHits") or 0):
            return


# ---------- Eightfold (Kering) ----------

def eightfold(web, site: dict, debut: datetime) -> Iterator[Annonce]:
    base, depart = f"https://{site['hote']}", 0
    while depart < 10 * PAGES_MAX:
        brut = _page(web, f"{base}/api/pcsx/search?domain={site['groupe']}&query=&location=France&start={depart}&sort_by=timestamp")
        try:
            r = json.loads(brut)["data"]
            postes = r["positions"]
        except (ValueError, KeyError, TypeError):
            raise ListeIllisible("réponse inattendue de la recherche") from None
        for j in postes:
            lieux = [str(x) for x in j.get("standardizedLocations") or j.get("locations") or []]
            lieu = next((x for x in lieux if en_france(x.split(",")[-1])), lieux[0] if lieux else "")
            publie = j.get("postedTs")
            yield Annonce(url=f"{base}/careers/job/{j.get('id')}", source_id=str(j.get("displayJobId") or j.get("id")),
                          intitule=str(j.get("name") or ""), lieu=lieu, pays=lieu.split(",")[-1].strip(),
                          publie_le=datetime.fromtimestamp(publie, timezone.utc) if publie else None)
        depart += len(postes)
        if not postes or depart >= int(r.get("count") or 0):
            return


# ---------- Oracle Cloud (Legrand) ----------

def oracle(web, site: dict, debut: datetime) -> Iterator[Annonce]:
    api, num = f"https://{site['hote']}/hcmRestApi/resources/latest/", site["numero"]
    for page in range(PAGES_MAX):
        brut = _page(web, f"{api}recruitingCEJobRequisitions?onlyData=true&expand=requisitionList&finder=findReqs;siteNumber={num},"
                     f"limit=25,offset={25 * page},sortBy=POSTING_DATES_DESC,selectedLocationsFacet={site['france']}")
        try:
            r = json.loads(brut)["items"][0]
            postes = r["requisitionList"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise ListeIllisible("réponse inattendue de la recherche") from None
        for j in postes:
            i = str(j.get("Id"))
            yield Annonce(url=f"https://{site['hote']}/hcmUI/CandidateExperience/fr/sites/{num}/job/{i}", source_id=i,
                          intitule=str(j.get("Title") or ""), lieu=str(j.get("PrimaryLocation") or ""),
                          pays=str(j.get("PrimaryLocationCountry") or ""), publie_le=lire_date(str(j.get("PostedDate") or "")),
                          page=f"{api}recruitingCEJobRequisitionDetails?expand=all&onlyData=true"
                               f"&finder=ById;Id=%22{i}%22,siteNumber={num}")
        if len(postes) < 25 or 25 * (page + 1) >= int(r.get("TotalJobsCount") or 0):
            return


# ---------- BNP Paribas ----------

def bnp(web, site: dict, debut: datetime) -> Iterator[Annonce]:
    vues: set[str] = set()
    for page in range(1, PAGES_MAX + 1):
        h = _page(web, f"{site['adresse']}?page={page}")
        nouvelles = 0
        for bloc in re.findall(r'<article class="card-custom card-offer[^"]*">(.*?)</article>', h, re.DOTALL):
            lien = _premier(r'href="(/emploi-carriere/offre-emploi/[^"]+)"', bloc)
            if not lien or lien in vues:
                continue
            vues.add(lien)
            nouvelles += 1
            lieu = ligne_html(_premier(r'offer-location">(.*?)</div>', bloc))
            yield Annonce(url=urljoin(site["adresse"], lien), intitule=ligne_html(_premier(r"<h3[^>]*>(.*?)</h3>", bloc)),
                          lieu=lieu, pays=lieu.split(",")[-1].strip(), contrat=ligne_html(_premier(r'offer-type">(.*?)</div>', bloc)))
        if not nouvelles:
            if page == 1:
                raise ListeIllisible("aucune annonce dans la liste")
            return


# ---------- Business France (VIE) : seule liste qui demande un navigateur ----------

def business_france(web, site: dict, debut: datetime) -> Iterator[Annonce]:
    web.permis(site["adresse"])
    pages = web.navigateur().reponses_json(site["adresse"], motif="/api/Offers/search", bouton=".see-more-btn", clics=site["clics"])
    if not pages:
        raise ListeIllisible("la page n'a pas affiché ses offres")
    for j in pages:
        for o in j.get("result") or []:
            texte = "\n\n".join(str(o.get(k) or "").strip() for k in ("missionDescription", "missionProfile"))
            lieu = str(o.get("cityName") or "").strip().title()
            pays = str(o.get("countryName") or "").title()
            yield Annonce(url=f"https://mon-vie-via.businessfrance.fr/offres/{o.get('id')}", cle=str(o.get("id")),
                          source_id=str(o.get("reference") or o.get("id")), intitule=str(o.get("missionTitle") or "").strip(),
                          entreprise=str(o.get("organizationName") or "").strip(), contrat=str(o.get("missionType") or "VIE"),
                          lieu=f"{lieu} ({pays})" if lieu and pays else lieu or pays, description=texte.strip(),
                          publie_le=lire_date(str(o.get("startBroadcastDate") or o.get("creationDate") or "")))


LECTEURS = {"plan": plan, "radancy": radancy, "flux_successfactors": flux_successfactors, "talentsoft": talentsoft,
            "avature": avature, "talent_cloud": talent_cloud, "phenom": phenom, "eightfold": eightfold,
            "oracle": oracle, "bnp": bnp, "business_france": business_france}
