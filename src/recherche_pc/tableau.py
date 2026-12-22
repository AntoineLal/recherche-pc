"""Page locale du PC : état de la connexion au NAS, passage en cours, source et URL, sources, journal.

Écoute uniquement sur 127.0.0.1. Lit les fichiers du dossier de données : ne fait aucune action.
"""
from __future__ import annotations

import http.server
import json
from pathlib import Path
from urllib.parse import parse_qs

from recherche_pc.config import deconnecter, ecrire_appairage
from recherche_pc.nas import ClientNAS, NASInjoignable, NASRefus
from recherche_pc.suivi import lire_etat

PORT_PAR_DEFAUT = 8770

PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>recherche-pc</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;background:#f6f7f9;color:#1d2330}
header{background:#1d2330;color:#fff;padding:12px 18px;font-weight:600}
main{padding:14px 18px;display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(300px,1fr))}
section{background:#fff;border-radius:8px;padding:12px 14px;box-shadow:0 1px 2px #0001}
h2{font-size:15px;margin:0 0 8px}
.ligne{display:flex;justify-content:space-between;gap:10px;padding:3px 0;font-size:14px}
.ok{color:#14794a;font-weight:600}.ko{color:#b42318;font-weight:600}.gris{color:#667085}
.journal{max-height:360px;overflow:auto;font-family:ui-monospace,monospace;font-size:12px}
.journal div{padding:2px 0;border-bottom:1px solid #eee}
.erreur{color:#b42318}.attention{color:#b54708}
</style></head>
<body>
<header>recherche-pc</header>
<main>
  <section><h2>Connexion au NAS</h2><div id="nas"></div></section>
  <section><h2>Passage</h2><div id="passage"></div></section>
  <section style="grid-column:1/-1"><h2>Sources</h2><div id="sources"></div></section>
  <section style="grid-column:1/-1"><h2>Journal</h2><div id="journal" class="journal"></div></section>
</main>
<script>
const $ = id => document.getElementById(id);
function ligne(parent, nom, valeur, classe) {
  const d = document.createElement('div'); d.className = 'ligne';
  const a = document.createElement('span'); a.textContent = nom;
  const b = document.createElement('span'); b.textContent = valeur;
  if (classe) b.className = classe;
  d.append(a, b); parent.append(d);
}
function heure(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleTimeString('fr-FR', {timeZone: 'Europe/Paris'});
}
function rendre(d) {
  const e = d.etat, nas = $('nas'), pas = $('passage'), src = $('sources'), jr = $('journal');
  nas.replaceChildren(); pas.replaceChildren(); src.replaceChildren(); jr.replaceChildren();
  if (!e) { ligne(nas, 'État', 'aucune donnée : le programme n\\'a pas encore tourné', 'gris'); return; }
  ligne(nas, 'Programme', d.vivant ? 'actif' : 'hors ligne (pas de mise à jour récente)', d.vivant ? 'ok' : 'ko');
  ligne(nas, 'Mode', e.mode || '—');
  ligne(nas, 'NAS', e.nas.url || '—');
  ligne(nas, 'NAS joignable', e.nas.ok === null ? '—' : (e.nas.ok ? 'oui' : 'non'), e.nas.ok ? 'ok' : 'ko');
  ligne(nas, 'Dernier contact', heure(e.nas.dernier_contact));
  if (e.nas.erreur) ligne(nas, 'Erreur', e.nas.erreur, 'ko');
  if (!e.passage) { ligne(pas, 'État', 'aucun passage', 'gris'); }
  else {
    ligne(pas, 'État', e.passage.etat, e.passage.etat === 'en_cours' ? 'ok' : '');
    ligne(pas, 'Début', heure(e.passage.debut));
    if (e.passage.fin) ligne(pas, 'Fin', heure(e.passage.fin));
    const vues = Object.values(e.sources || {}), somme = k => vues.reduce((t, s) => t + (s[k] || 0), 0);
    ligne(pas, 'Offres envoyées au NAS', String(somme('nouvelles')), 'ok');
    ligne(pas, 'Déjà lues, non rouvertes', String(somme('deja_vues')));
    ligne(pas, 'Sites terminés', vues.filter(s => s.etat !== 'en cours').length + ' sur ' + vues.length);
    ligne(pas, 'Dernière lecture', e.source || '—');
    ligne(pas, 'Page en cours', e.url || '—');
  }
  const noms = Object.keys(e.sources || {});
  if (!noms.length) ligne(src, 'Aucune source lue', '', 'gris');
  for (const n of noms) {
    const s = e.sources[n];
    const noms = {nouvelles: 'nouvelles', deja_vues: 'déjà vues', a_verifier: 'illisibles', en_echec: 'en échec'};
    const detail = Object.keys(noms).filter(k => s[k]).map(k => s[k] + ' ' + noms[k]).join(' · ');
    ligne(src, n, s.etat + (detail ? ' — ' + detail : ''), s.etat === 'complète' ? 'ok' : (s.etat === 'en cours' ? '' : 'ko'));
  }
  for (const ev of d.journal.slice().reverse()) {
    const l = document.createElement('div'); l.className = ev.niveau;
    l.textContent = heure(ev.ts) + '  ' + (ev.source ? '[' + ev.source + '] ' : '') + ev.texte;
    jr.append(l);
  }
}
async function actualiser() {
  try { rendre(await (await fetch('/etat', {cache: 'no-store'})).json()); }
  catch (err) { $('nas').replaceChildren(); ligne($('nas'), 'Page', 'impossible de lire l\\'état', 'ko'); }
}
actualiser(); setInterval(actualiser, 3000);
</script>
</body></html>
"""


PAGE_APPAIRAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>recherche-pc : connexion au NAS</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;background:#f6f7f9;color:#1d2330}
header{background:#1d2330;color:#fff;padding:12px 18px;font-weight:600}
main{padding:18px;max-width:560px}
section{background:#fff;border-radius:8px;padding:16px;box-shadow:0 1px 2px #0001}
label{display:block;font-size:14px;margin:8px 0 4px}
input{width:100%;box-sizing:border-box;padding:8px;font-size:15px}
button{margin-top:12px;padding:9px 16px;font-size:15px;border:0;border-radius:6px;background:#1d2330;color:#fff;cursor:pointer}
button:disabled{opacity:.5}
#code{font-size:34px;font-weight:700;letter-spacing:6px;margin:14px 0 4px;font-family:ui-monospace,monospace}
.aide{color:#667085;font-size:14px}
.ok{color:#14794a;font-weight:600}.ko{color:#b42318;font-weight:600}
</style></head>
<body>
<header>recherche-pc · connexion au NAS</header>
<main><section>
<p class="aide">Relie ce PC à ton NAS sans recopier de clé. Le NAS affiche un code : approuve-le depuis le portail.</p>
<label for="nas">Adresse du NAS</label>
<input id="nas" type="url" placeholder="https://…" autofocus>
<button id="bouton">Se connecter</button>
<div id="code"></div>
<p id="consigne" class="aide"></p>
<p id="msg" role="status"></p>
</section></main>
<script>
const $ = id => document.getElementById(id);
let minuterie = null;
function montrer(texte, classe) { $('msg').textContent = texte; $('msg').className = classe || ''; }
async function demander() {
  $('bouton').disabled = true; montrer('Demande envoyée au NAS…', '');
  const r = await fetch('/local/appairer', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({nas_url: $('nas').value.trim()})});
  const d = await r.json();
  $('bouton').disabled = false;
  if (!r.ok) { montrer(d.erreur || 'Erreur inattendue.', 'ko'); return; }
  $('code').textContent = d.code;
  $('consigne').textContent = 'Sur le portail du NAS : onglet Emploi, Recherche, « PC reliés ». Saisis ce code et approuve. Code valable 10 minutes.';
  montrer('En attente de l\\'approbation…', '');
  clearInterval(minuterie);
  minuterie = setInterval(() => suivre(d.id), 3000);
}
async function suivre(id) {
  const r = await fetch('/local/appairer/statut?id=' + id + '&nas=' + encodeURIComponent($('nas').value.trim()));
  const d = await r.json();
  if (d.statut === 'approuve') { clearInterval(minuterie); montrer('Relié au NAS.', 'ok'); setTimeout(() => location.href = '/', 1500); }
  else if (['annule', 'expire', 'consomme'].includes(d.statut)) { clearInterval(minuterie); montrer('Demande ' + d.statut + ' : recommence.', 'ko'); $('code').textContent = ''; }
}
$('bouton').addEventListener('click', demander);
</script>
</body></html>
"""

def creer_serveur(dossier: Path, port: int = PORT_PAR_DEFAUT, config_chemin: Path | None = None,
                  client_factory=ClientNAS) -> http.server.HTTPServer:
    dossier = Path(dossier)
    config_chemin = Path(config_chemin) if config_chemin else dossier.parent / "config.local.json"

    class Gestionnaire(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            chemin, _, requete = self.path.partition("?")
            if chemin in ("/", "/index.html"):
                return self._envoyer(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
            if chemin == "/appairage":
                return self._envoyer(200, PAGE_APPAIRAGE.encode("utf-8"), "text/html; charset=utf-8")
            if chemin == "/etat":
                return self._json(200, lire_etat(dossier))
            if chemin == "/local/appairer/statut":
                return self._statut(parse_qs(requete))
            self._envoyer(404, b"introuvable", "text/plain; charset=utf-8")

        def do_POST(self):
            corps = self._lire_json()
            if self.path == "/local/appairer":
                return self._demander(corps)
            if self.path == "/local/deconnecter":
                deconnecter(config_chemin)
                return self._json(200, {"ok": True})
            self._envoyer(404, b"introuvable", "text/plain; charset=utf-8")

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
            self._json(200, {"id": d["id"], "code": d["code"], "expire_le": d["expire_le"]})

        def _statut(self, requete: dict) -> None:
            nas = requete.get("nas", [""])[0]
            try:
                id_demande = int(requete.get("id", [""])[0])
            except ValueError:
                return self._json(400, {"erreur": "Demande invalide."})
            try:
                d = client_factory(nas).statut_appairage(id_demande)
            except NASInjoignable:
                return self._json(503, {"erreur": "Le NAS ne répond pas."})
            except NASRefus as err:
                return self._json(502, {"erreur": f"Le NAS a refusé ({err.status})."})
            if d.get("statut") == "approuve" and d.get("cle"):
                ecrire_appairage(config_chemin, nas, d["cle"])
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
            self.end_headers()
            self.wfile.write(corps)

        def log_message(self, *args):
            pass

    return http.server.HTTPServer(("127.0.0.1", port), Gestionnaire)