"""Collecte d'un site : liste -> annonces nouvelles, récentes et en France -> envoi immédiat au NAS."""
from __future__ import annotations

import re
import time
from datetime import datetime, timezone

from recherche_pc.annonce import Annonce, en_france
from recherche_pc.fiche import lire_fiche
from recherche_pc.lecteurs import LECTEURS, ListeIllisible
from recherche_pc.lecture_web import ArretDemande, SiteBloque
from recherche_pc.navigateur import NavigateurAbsent
from recherche_pc.offre import Offre, completer_drapeaux, valider
from recherche_pc.rapport import ResultatSource
from recherche_pc.sites import site as site_connu

ANCIENNES_DE_SUITE = 25     # listes triées des plus récentes aux plus anciennes : au-delà, le reste est ancien
ECHECS_DE_SUITE = 5
PREMIERES_SANS_DATE = 60    # premier passage d'un site qui ne date pas ses offres
DUREE_MAX = 600.0           # par site et par passage ; la suite est lue au passage suivant
MAX_DESCRIPTION = 12000


def _ville(a: Annonce) -> tuple[str, str]:
    """(ville, code postal) : « Rue X, 44860 Saint-Aignan, France » donne Saint-Aignan et 44860."""
    parties = [p.strip() for p in a.lieu.split(",") if p.strip()]
    for p in parties:
        if m := re.search(r"(?:^|- )(?:FR?-)?(\d{5})\s+(.+)", p):
            return m[2], a.code_postal or m[1]
    if len(parties) > 1 and (en_france(parties[-1]) or en_france(a.pays)):       # « Nanterre, Île-de-France »
        return parties[0], a.code_postal
    if m := re.fullmatch(r"(.+?) \((\d{5})\)", a.lieu.strip()):         # « MAYENNE (53100) »
        return m[1], a.code_postal or m[2]
    if m := re.fullmatch(r"(.+?) - (\d{2})", a.lieu.strip()):            # « LYON - 69 »
        return m[1], a.code_postal or m[2] + "000"
    return a.lieu or a.pays, a.code_postal


def _offre(a: Annonce, source_id: str, entreprise: str, maintenant: datetime, titre_long: bool = False) -> Offre:
    lieu, code_postal = _ville(a)
    morceaux = a.intitule.split(" - ")
    if titre_long and len(morceaux) > 2 and morceaux[-1].endswith("France"):      # « poste - famille - ville, France »
        a.intitule = " - ".join(morceaux[:-2])
    contrat = "Stage" if re.match(r"stage\b|stagiaire\b", a.intitule.strip(), re.IGNORECASE) else a.contrat
    return completer_drapeaux(Offre(
        source=source_id, source_id=a.source_id or a.url, intitule=" ".join(a.intitule.split()),
        entreprise=a.entreprise or entreprise, description=a.description[:MAX_DESCRIPTION], url=a.url,
        lieu=lieu, code_postal=code_postal, contrat=contrat,
        publie_le=(a.publie_le or maintenant).isoformat(), date_estimee=a.publie_le is None))


def collecter(source, web, memoire, envoyer, debut: datetime, suivi=None, site: dict | None = None,
              horloge=time.monotonic, res: ResultatSource | None = None) -> ResultatSource:
    """Lit un site et confie chaque offre à `envoyer(offre, cle)` dès qu'elle est lue."""
    site = site or site_connu(source.domaine)
    res = res or ResultatSource(source.id, "en cours")
    if site.get("indisponible"):
        res.etat, res.motif = "bloquée", site["indisponible"]
        return res
    connues = memoire.connues(source.id)
    premiere_fois, maintenant, limite = not connues, datetime.now(timezone.utc), horloge() + DUREE_MAX
    anciennes = echecs = 0
    assez = float("inf") if site.get("tout_lire") else ANCIENNES_DE_SUITE

    def regler(a: Annonce, issue: str) -> None:
        memoire.retenir(source.id, [a.cle], issue)
        connues.add(a.cle)

    def etranger(a: Annonce) -> bool:
        return not site.get("etranger") and en_france(a.pays) is False

    res.etat = "complète"
    try:
        for a in LECTEURS[site["lecteur"]](web, site, debut):
            if web.arret.is_set():
                raise ArretDemande
            res.listees += 1
            if a.cle in connues:
                res.deja_vues += 1
                continue
            if a.publie_le and a.publie_le < debut:
                regler(a, "ancienne")
                anciennes += 1
                if anciennes >= assez:
                    break
                continue
            if etranger(a) or (a.ville_url and memoire.ville_en_france(source.id, a.ville_url) is False):
                regler(a, "étranger")
                continue
            if site.get("sans_date") and premiere_fois and res.nouvelles >= PREMIERES_SANS_DATE:
                regler(a, "date inconnue")
                res.anciennes += 1
                continue
            if horloge() > limite:
                res.etat, res.motif = "incomplète", "durée maximale atteinte : la suite sera lue au prochain passage"
                break
            if not a.description:
                if suivi:
                    suivi.avance(source.id, a.url, res)
                statut, h = web.lire(a.page or a.url)
                if statut in (404, 410):                      # retirée entre-temps
                    regler(a, "retirée")
                    continue
                if statut != 200:
                    res.en_echec += 1
                    echecs += 1
                    if echecs >= ECHECS_DE_SUITE:
                        res.etat, res.motif = "incomplète", f"{echecs} pages de suite ne répondent pas"
                        break
                    continue
                echecs = 0
                a = lire_fiche(a, h)
                if a.ville_url and en_france(a.pays) is not None:
                    memoire.apprendre_ville(source.id, a.ville_url, en_france(a.pays))
                if etranger(a):
                    regler(a, "étranger")
                    continue
                if a.publie_le and a.publie_le < debut:
                    regler(a, "ancienne")
                    res.anciennes += 1
                    anciennes += 1
                    if anciennes >= assez:
                        break
                    continue
            anciennes = 0
            o = _offre(a, source.id, site["entreprise"], maintenant, bool(site.get("titre_long")))
            if valider(o):
                res.a_verifier += 1
                res.motif = f"page illisible : {', '.join(valider(o))} ({a.url})"[:200]
                continue
            connues.add(a.cle)
            envoyer(o, a.cle)
            res.nouvelles += 1
            res.date_estimee += o.date_estimee
            if suivi:
                suivi.avance(source.id, a.url, res)
    except ArretDemande:
        res.etat, res.motif = "incomplète", "arrêt demandé"
    except SiteBloque as err:
        res.etat, res.motif = "bloquée", str(err)[:200]
    except NavigateurAbsent as err:
        res.etat, res.motif = "non lue (mode léger)", str(err)
    except ListeIllisible as err:
        res.etat, res.motif = "en erreur", str(err)[:200]
    if res.etat == "complète" and (res.en_echec or res.a_verifier):
        res.etat = "incomplète"
        res.motif = res.motif or f"{res.en_echec} page(s) non lue(s)"
    return res
