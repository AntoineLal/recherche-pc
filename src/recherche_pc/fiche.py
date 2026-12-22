"""Lecture d'une page d'annonce : données structurées si la page en a, sinon les libellés propres à chaque site.

Aucun modèle d'IA : tout est recopié de la page. Ce qui manque reste vide, et la validation décide.
"""
from __future__ import annotations

import html as html_lib
import json
import re
from dataclasses import replace

from recherche_pc.annonce import Annonce, en_france, lire_date, ligne_html, texte_html
from recherche_pc.http_lecture import jobpostings


def _dict(x) -> dict:
    if isinstance(x, list):
        x = x[0] if x else {}
    return x if isinstance(x, dict) else {}


def _structuree(a: Annonce, d: dict) -> Annonce:
    adresse = _dict(_dict(d.get("jobLocation")).get("address"))
    pays = adresse.get("addressCountry")
    pays = str(_dict(pays).get("name") or "") if isinstance(pays, (dict, list)) else str(pays or "")
    ident = d.get("identifier")
    contrat = d.get("employmentType")
    propre = lambda v: html_lib.unescape(str(v or "")).strip()
    ville = propre(adresse.get("addressLocality"))
    ville = "" if en_france(ville) else ville          # AXA écrit « France » à la place de la ville
    return replace(
        a, intitule=propre(d.get("title")) or a.intitule,
        entreprise=propre(_dict(d.get("hiringOrganization")).get("name")) or a.entreprise,
        lieu=ville or a.lieu or propre(adresse.get("addressRegion")),
        code_postal=propre(adresse.get("postalCode")), pays=propre(pays) or a.pays,
        contrat=a.contrat or (", ".join(map(str, contrat)) if isinstance(contrat, list) else propre(contrat)),
        publie_le=lire_date(str(d.get("datePosted") or "")) or a.publie_le,
        source_id=a.source_id or propre(ident.get("value") if isinstance(ident, dict) else ident),
        description=texte_html(str(d.get("description") or "")))


def _avature(a: Annonce, h: str) -> Annonce:
    champs, textes = {}, []
    for bloc in re.split(r'<(?:div|dl) class="article__content__view__field[ "]', h)[1:]:
        nom = re.search(r'field__label">(.*?)</d(?:iv|t)>', bloc, re.DOTALL)
        valeur = re.search(r'field__value">(.*?)(?:</dd>|</div>\s*</div>)', bloc, re.DOTALL)
        if valeur is None:
            continue
        valeur = texte_html(valeur.group(1))
        if nom and len(valeur) < 200:
            champs[ligne_html(nom.group(1)).lower()] = valeur
        elif valeur and len(valeur) >= 40:
            textes.append((ligne_html(nom.group(1)) + "\n" if nom else "") + valeur)
    departement = re.match(r"(\d{2}) - ", champs.get("area", ""))
    return replace(a, code_postal=f"{departement[1]}000" if departement else "", lieu=champs.get("ville") or champs.get("lieu de travail") or a.lieu or a.pays,
                   pays=champs.get("pays") or a.pays, description="\n\n".join(textes))


def _talentsoft(a: Annonce, h: str) -> Annonce:
    m = re.search(r'contenu-ficheoffre".*?>(.*?)(?:<div[^>]*class="[^"]*(?:related-offers|offres-similaires)|</main>|$)', h, re.DOTALL)
    texte = texte_html(m.group(1) if m else h)
    texte = texte.split("Ces offres pourraient vous intéresser")[0].strip()
    lieu = re.search(r"\nLocalisation(?: du poste[^\n]*)?\s*\n+\s*(?!Plan du site|Localisation)([^\n]+)", texte)
    contrat = re.search(r"\nType de contrat\s*\n+\s*([^\n]+)", texte)
    lieu = lieu.group(1) if lieu else ""
    departement = re.search(r"\b(\d{2,3}) - ", lieu)
    return replace(a, lieu=a.lieu or lieu.split(" - ")[-1].strip(), pays=lieu.split(",")[0].strip() if "," in lieu else a.pays,
                   contrat=a.contrat or (contrat.group(1) if contrat else ""), description=texte,
                   code_postal=f"{departement.group(1)}000"[:5] if departement else a.code_postal)


def _danone(a: Annonce, h: str) -> Annonce:
    m = re.search(r'<article class="cmp-contentfragment[^"]*"[^>]*?danone-job-model"(.*?)>\s*<(?:div|h\d|dl)', h, re.DOTALL)
    attributs = {k: html_lib.unescape(v) for k, v in re.findall(r'([\w-]+)="([^"]*)"', m.group(1))} if m else {}
    modifiee = re.search(r'"dateModified"\s*:\s*"([^"]+)"', h)
    titre = re.search(r'property="og:title"\s+content="([^"]*)"|<title>(.*?)</title>', h, re.DOTALL)
    return replace(a, intitule=ligne_html(next((g for g in titre.groups() if g), "")) if titre else a.intitule,
                   lieu=attributs.get("city", "") or a.lieu, pays=attributs.get("country", "") or a.pays,
                   contrat=attributs.get("positionType", "") or a.contrat,
                   description=texte_html(attributs.get("description", "")),
                   publie_le=lire_date(modifiee.group(1)) if modifiee else a.publie_le)


def _oracle(a: Annonce, brut: str) -> Annonce:
    try:
        d = _dict(json.loads(brut).get("items"))
    except ValueError:
        return a
    textes = [texte_html(str(d.get(k) or "")) for k in
              ("ExternalDescriptionStr", "ExternalResponsibilitiesStr", "ExternalQualificationsStr")]
    return replace(a, intitule=str(d.get("Title") or a.intitule), lieu=str(d.get("PrimaryLocation") or a.lieu),
                   pays=str(d.get("PrimaryLocationCountry") or a.pays), contrat=str(d.get("ContractType") or a.contrat),
                   publie_le=lire_date(str(d.get("ExternalPostedStartDate") or "")) or a.publie_le,
                   description="\n\n".join(t for t in textes if t))


def _dassault_systemes(a: Annonce, h: str) -> Annonce:
    """Les données structurées coupent le texte à 250 caractères : le texte entier est dans la page."""
    m = re.search(r'class="ds-job-wrapper__desc-external"[^>]*>(.*?)<div[^>]*class="ds-job-wrapper__desc-privacy', h, re.DOTALL)
    return replace(a, description=texte_html(m.group(1))) if m else a


def lire_fiche(a: Annonce, h: str) -> Annonce:
    if h.lstrip().startswith("{"):
        return _oracle(a, h)
    donnees = jobpostings(h)
    if donnees:
        a = _structuree(a, donnees[0])
        return _dassault_systemes(a, h) if "ds-job-wrapper__desc-external" in h else a
    if "article__content__view__field" in h:
        return _avature(a, h)
    if "contenu-ficheoffre" in h:
        return _talentsoft(a, h)
    if "danone-job-model" in h:
        return _danone(a, h)
    return a
