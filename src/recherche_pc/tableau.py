"""Serveur local de la fenêtre : état, offres, actions (lancer, arrêter, relire, régler, relier).

Écoute uniquement sur 127.0.0.1. Un site ouvert dans un navigateur du PC ne peut ni le lire ni lui faire faire quoi que ce soit :
l'hôte demandé doit être l'adresse locale, et une action doit être du JSON envoyé par la page elle-même.
"""
from __future__ import annotations

import http.server
import json
from pathlib import Path
from urllib.parse import parse_qs

from recherche_pc import windows
from recherche_pc.config import deconnecter, ecrire_appairage, ecrire_reglages
from recherche_pc.file_locale import FileLocale
from recherche_pc.machine import fiche
from recherche_pc.nas import ClientNAS, NASInjoignable, NASRefus
from recherche_pc.page import PAGE, PAGE_APPAIRAGE
from recherche_pc.sante import Sante
from recherche_pc.sites import SITES
from recherche_pc.suivi import lire_etat
from recherche_pc.telemetrie import VERSION
from recherche_pc.trouvailles import Trouvailles

PORT_PAR_DEFAUT = 8770
SANS_MOTEUR = {"pret": False, "en_cours": False, "arret_demande": False, "prochain": None}


def _json_ou_rien(chemin: Path, defaut):
    try:
        return json.loads(chemin.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return defaut


def etat_complet(dossier: Path, config_chemin: Path, moteur) -> dict:
    """Tout ce que la page montre, sauf les offres. La clé du PC n'en fait jamais partie."""
    reglages, sante = _json_ou_rien(config_chemin, {}), Sante(dossier)
    noms = {s["id"]: SITES[s["domaine"]]["entreprise"] for s in _json_ou_rien(dossier / "sources.json", []) if s.get("domaine") in SITES}
    return {**lire_etat(dossier), "actions": moteur is not None, "moteur": moteur.resume() if moteur else SANS_MOTEUR,
            "version": VERSION, "machine": fiche(dossier), "nas_url": reglages.get("nas_url"), "noms": noms,
            "sante": sante.lire(), "a_relire": sante.a_relire(), "en_attente": FileLocale(dossier / "file").offres(),
            "reglages": {"mode": reglages.get("mode", "auto"), "passages_par_jour": reglages.get("passages_par_jour", 1),
                         "demarrage": windows.demarre_avec_windows(), "demarrage_possible": windows.demarrage_possible()}}


def creer_serveur(dossier: Path, port: int = PORT_PAR_DEFAUT, config_chemin: Path | None = None,
                  client_factory=ClientNAS, moteur=None) -> http.server.HTTPServer:
    dossier = Path(dossier)
    config_chemin = Path(config_chemin) if config_chemin else dossier.parent / "config.local.json"
    demandes: dict[int, str] = {}        # demandes d'appairage faites d'ici : seul leur NAS peut remettre une clé

    class Gestionnaire(http.server.BaseHTTPRequestHandler):
        def _locale(self) -> bool:
            """Vrai si la requête vise l'adresse locale et ne vient pas d'un autre site."""
            port = self.server.server_port
            permis = (f"127.0.0.1:{port}", f"localhost:{port}")
            origine = self.headers.get("Origin")
            return self.headers.get("Host") in permis and (origine is None or origine.removeprefix("http://") in permis)

        def do_GET(self):
            if not self._locale():
                return self._json(403, {"erreur": "Requête refusée."})
            chemin, _, requete = self.path.partition("?")
            if chemin in ("/", "/index.html"):
                return self._envoyer(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
            if chemin == "/appairage":
                return self._envoyer(200, PAGE_APPAIRAGE.encode("utf-8"), "text/html; charset=utf-8")
            if chemin == "/etat":
                return self._json(200, etat_complet(dossier, config_chemin, moteur))
            if chemin == "/offres":
                return self._json(200, Trouvailles(dossier).lire(parse_qs(requete).get("q", [""])[0][:200]))
            if chemin == "/local/appairer/statut":
                return self._statut(parse_qs(requete))
            self._envoyer(404, b"introuvable", "text/plain; charset=utf-8")

        def do_POST(self):
            corps = self._lire_json()
            if not self._locale() or not (self.headers.get("Content-Type") or "").startswith("application/json"):
                return self._json(403, {"erreur": "Requête refusée."})
            if self.path == "/local/appairer":
                return self._demander(corps)
            if self.path == "/local/deconnecter":
                deconnecter(config_chemin)
                return self._fait()
            if self.path not in ("/local/lancer", "/local/arreter", "/local/renvoyer", "/local/reglages"):
                return self._envoyer(404, b"introuvable", "text/plain; charset=utf-8")
            if moteur is None:
                return self._json(409, {"erreur": "Ouvre l'application recherche-pc pour faire cela."})
            if self.path == "/local/reglages":
                return self._regler(corps)
            if self.path == "/local/renvoyer":
                moteur.verifier_nas()
                return self._fait()
            if self.path == "/local/arreter":
                return self._fait(moteur.arreter_passage())
            sites = corps.get("sites")
            if sites is not None and not (isinstance(sites, list) and sites and all(isinstance(s, str) for s in sites)):
                return self._json(400, {"erreur": "Liste de sites invalide."})
            self._fait(moteur.lancer(sites))

        def _fait(self, empechement: str = "") -> None:
            if moteur and not empechement:
                moteur.config_changee()
            self._json(409 if empechement else 200, {"erreur": empechement} if empechement else {"ok": True})

        def _regler(self, corps: dict) -> None:
            demarrage = corps.pop("demarrage", None)
            try:
                if demarrage is not None:
                    if not windows.demarrage_possible():
                        return self._json(409, {"erreur": "Disponible seulement avec recherche-pc.exe."})
                    windows.regler_demarrage(demarrage is True)
                if corps:
                    ecrire_reglages(config_chemin, corps)
            except ValueError as err:
                return self._json(400, {"erreur": str(err)})
            except OSError as err:
                return self._json(500, {"erreur": f"Réglage non enregistré : {err}"})
            self._fait()

        def _demander(self, corps: dict) -> None:
            nas = str(corps.get("nas_url") or "").strip()
            if not nas.lower().startswith(("https://", "http://")):
                return self._json(400, {"erreur": "Adresse du NAS invalide (elle commence par https://)."})
            try:
                d = client_factory(nas).demander_appairage()
            except NASInjoignable:
                return self._json(503, {"erreur": "Le NAS ne répond pas. Vérifie l'adresse et ta connexion."})
            except NASRefus as err:
                return self._json(502, {"erreur": f"Le NAS a refusé la demande ({err.status})."})
            demandes[int(d["id"])] = nas
            self._json(200, {"id": d["id"], "code": d["code"], "expire_le": d["expire_le"]})

        def _statut(self, requete: dict) -> None:
            try:
                id_demande = int(requete.get("id", [""])[0])
            except ValueError:
                return self._json(400, {"erreur": "Demande invalide."})
            nas = demandes.get(id_demande)
            if nas is None:
                return self._json(404, {"erreur": "Demande inconnue : recommence."})
            try:
                d = client_factory(nas).statut_appairage(id_demande)
            except NASInjoignable:
                return self._json(503, {"erreur": "Le NAS ne répond pas."})
            except NASRefus as err:
                return self._json(502, {"erreur": f"Le NAS a refusé ({err.status})."})
            if d.get("statut") == "approuve" and d.get("cle"):
                ecrire_appairage(config_chemin, nas, d["cle"])
                if moteur:
                    moteur.config_changee()
                return self._json(200, {"statut": "approuve"})
            self._json(200, {"statut": d.get("statut")})

        def _lire_json(self) -> dict:
            try:
                brut = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                donnees = json.loads(brut or b"{}")
            except (ValueError, json.JSONDecodeError):
                return {}
            return donnees if isinstance(donnees, dict) else {}

        def _json(self, code: int, donnees) -> None:
            self._envoyer(code, json.dumps(donnees, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _envoyer(self, code: int, corps: bytes, type_: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", type_)
            self.send_header("Content-Length", str(len(corps)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(corps)

        def log_message(self, *args):
            pass

    return http.server.ThreadingHTTPServer(("127.0.0.1", port), Gestionnaire)
