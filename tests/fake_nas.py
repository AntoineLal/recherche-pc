"""Faux NAS pour les essais de bout en bout : répond au contrat de /emploi/pc/api/ (voir nas.py).

Usage : python tests/fake_nas.py 8765        (127.0.0.1)
Routes d'essai (non présentes sur le vrai NAS) :
- POST /test/approuver   {"id": n}   : approuve la demande d'appairage n (remet la clé « cle-essai »)
- POST /test/commande    {"action": "lancer" | "arreter"}
- GET  /test/etat                     : ce que le faux NAS a reçu (états, évènements, passages, offres)
"""
from __future__ import annotations

import http.server
import json
import sys
import threading

ETAT: dict = {"DEMANDES": {}, "CLES": {"cle-essai"}, "COMMANDES": [], "ETATS": [], "EVENEMENTS": [],
              "PASSAGES": [], "OFFRES": [], "PROCHAIN": 1}
SOURCES = [{"id": "acme", "type": 1, "domaine": "acme.example", "methode": "sitemap", "activee": True}]
VERROU = threading.Lock()


def make_handler():
    class Gestionnaire(http.server.BaseHTTPRequestHandler):
        def _envoyer(self, code, corps):
            data = json.dumps(corps, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _cle_ok(self):
            entete = self.headers.get("Authorization") or ""
            return entete.startswith("Bearer ") and entete[7:] in ETAT["CLES"]

        def _corps(self):
            longueur = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(longueur) or b"{}")

        def do_GET(self):
            with VERROU:
                if self.path.startswith("/emploi/pc/api/appairage/"):
                    id = int(self.path.rsplit("/", 1)[1])
                    d = ETAT["DEMANDES"].get(id)
                    if not d:
                        return self._envoyer(404, {"erreur": "demande inconnue"})
                    if d["statut"] == "approuve":
                        d["statut"] = "consomme"
                        return self._envoyer(200, {"statut": "approuve", "cle": d["cle"]})
                    return self._envoyer(200, {"statut": d["statut"]})
                if self.path == "/test/etat":
                    return self._envoyer(200, {k: v for k, v in ETAT.items() if k not in ("DEMANDES", "CLES")})
                if not self._cle_ok():
                    return self._envoyer(401, {"erreur": "clé refusée"})
                if self.path == "/emploi/pc/api/sources":
                    return self._envoyer(200, {"sources": SOURCES})
                if self.path == "/emploi/pc/api/commandes":
                    return self._envoyer(200, {"commandes": [c for c in ETAT["COMMANDES"] if c["statut"] == "en_attente"]})
                self._envoyer(404, {"erreur": "inconnu"})

        def do_POST(self):
            with VERROU:
                corps = self._corps()
                if self.path == "/emploi/pc/api/appairage":
                    id = ETAT["PROCHAIN"]
                    ETAT["PROCHAIN"] += 1
                    ETAT["DEMANDES"][id] = {"statut": "en_attente", "code": "123456"}
                    return self._envoyer(200, {"id": id, "code": "123456", "expire_le": "2099-01-01T00:00:00+00:00"})
                if self.path == "/test/approuver":
                    d = ETAT["DEMANDES"].get(int(corps.get("id", 0)))
                    if not d:
                        return self._envoyer(404, {"erreur": "demande inconnue"})
                    d["statut"], d["cle"] = "approuve", "cle-essai"
                    ETAT["CLES"].add("cle-essai")
                    return self._envoyer(200, {"ok": True})
                if self.path == "/test/commande":
                    cid = len(ETAT["COMMANDES"]) + 1
                    ETAT["COMMANDES"].append({"id": cid, "action": corps.get("action"), "statut": "en_attente"})
                    return self._envoyer(200, {"id": cid})
                if not self._cle_ok():
                    return self._envoyer(401, {"erreur": "clé refusée"})
                if self.path == "/emploi/pc/api/etat":
                    ETAT["ETATS"].append(corps)
                    return self._envoyer(200, {"ok": True})
                if self.path == "/emploi/pc/api/evenements":
                    ETAT["EVENEMENTS"].extend(corps.get("evenements", []))
                    return self._envoyer(200, {"acceptes": len(corps.get("evenements", []))})
                if self.path == "/emploi/pc/api/passages":
                    ETAT["PASSAGES"].append(corps)
                    return self._envoyer(200, {"id": corps.get("id")})
                if self.path == "/emploi/pc/api/offres":
                    ETAT["OFFRES"].extend(corps.get("offres", []))
                    return self._envoyer(200, {"acceptees": len(corps.get("offres", [])), "doublons": 0})
                if self.path.startswith("/emploi/pc/api/commandes/"):
                    cid = int(self.path.rsplit("/", 1)[1])
                    for c in ETAT["COMMANDES"]:
                        if c["id"] == cid:
                            c["statut"] = corps.get("statut", c["statut"])
                            c["resultat"] = corps.get("resultat", "")
                    return self._envoyer(200, {"ok": True})
                self._envoyer(404, {"erreur": "inconnu"})

        def log_message(self, *args):
            pass

    return Gestionnaire


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    serveur = http.server.ThreadingHTTPServer(("127.0.0.1", port), make_handler())
    print(f"faux NAS sur 127.0.0.1:{port}", flush=True)
    serveur.serve_forever()


if __name__ == "__main__":
    main()