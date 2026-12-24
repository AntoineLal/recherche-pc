"""Pages de la fenêtre : l'application, et la connexion au NAS. Aucun texte reçu n'est interprété comme du HTML."""

STYLE = r"""
:root{color-scheme:light dark;--bg:#f6f7f9;--card:#fff;--ink:#1d2330;--mute:#5f6876;--line:#e3e6ea;--acc:#2563eb;--acc2:#1d4ed8;
--accbg:#eaf0ff;--ok:#15803d;--okbg:#e8f6ee;--warn:#c62828;--warnbg:#fdecec;--amber:#b45309;--amberbg:#fdf3e2;--surbtn:#fff}
@media (prefers-color-scheme:dark){:root{--bg:#0f1218;--card:#171b23;--ink:#e8ebf0;--mute:#a3acba;--line:#272d39;--acc:#6aa6ff;
--acc2:#93c0ff;--accbg:#1c2638;--ok:#4ade80;--okbg:#12301f;--warn:#ff7b7b;--warnbg:#3a1a1c;--amber:#fbbf24;--amberbg:#33270f;--surbtn:#0f1218}}
*{box-sizing:border-box}[hidden]{display:none!important}
html,body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,"Segoe UI",sans-serif}
button,input,select{font:inherit;color:inherit}button{cursor:pointer}
:focus-visible{outline:3px solid color-mix(in srgb,var(--acc) 45%,transparent);outline-offset:1px}
header{position:sticky;top:0;z-index:2;background:var(--card);border-bottom:1px solid var(--line);display:flex;align-items:center;gap:4px 18px;padding:0 20px;flex-wrap:wrap}
nav{display:flex;overflow-x:auto;scrollbar-width:none}
nav button{border:0;border-bottom:3px solid transparent;border-top:3px solid transparent;background:none;padding:12px;color:var(--mute);font-weight:560;white-space:nowrap}
nav button:hover{color:var(--ink)}nav button[aria-current=page]{color:var(--acc);border-bottom-color:var(--acc)}
nav .n{margin-left:6px;font-size:12.5px;font-variant-numeric:tabular-nums}
.lien-nas{margin-left:auto;font-size:13.5px;color:var(--mute)}
main{max-width:1000px;margin:0 auto;padding:20px}
h1{font-size:24px;margin:0;letter-spacing:-.01em}h2{font-size:17px;margin:26px 0 10px}
.panneau{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px}
.meta{color:var(--mute);font-size:13.5px}p{margin:0}
.btn{display:inline-flex;align-items:center;justify-content:center;border:1px solid var(--line);background:var(--card);border-radius:11px;padding:8px 14px;min-height:42px;font-weight:560;text-decoration:none;color:var(--ink);white-space:nowrap}
.btn:hover{border-color:var(--acc)}.btn:disabled{opacity:.55;cursor:default}
.btn.primaire{background:var(--acc);border-color:var(--acc);color:var(--surbtn)}.btn.primaire:hover{background:var(--acc2)}
.btn.petit{min-height:34px;padding:4px 11px;font-size:13.5px}
.actions{display:flex;gap:8px;flex-wrap:wrap}
.tete{display:flex;justify-content:space-between;align-items:center;gap:14px 24px;flex-wrap:wrap}.tete>div:first-child{flex:1 1 320px;display:grid;gap:4px}
.pastille{display:inline-flex;align-items:center;gap:8px}
.pastille::before{content:"";width:9px;height:9px;border-radius:50%;background:var(--mute);flex:none}
.pastille.ok::before{background:var(--ok)}.pastille.ko::before{background:var(--warn)}.pastille.attention::before{background:var(--amber)}
.pastille.actif::before{background:var(--ok);animation:pouls 1.4s ease-in-out infinite}@keyframes pouls{50%{opacity:.3}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
.avance{height:8px;border-radius:9px;background:var(--line);overflow:hidden;margin:18px 0 10px}.avance i{display:block;height:100%;background:var(--acc);border-radius:9px;transition:width .4s}
dl{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px 24px;margin:0}dt{font-size:12.5px;color:var(--mute)}dd{margin:0;font-weight:560;overflow-wrap:anywhere}
dl.chiffres{display:flex;flex-wrap:wrap;gap:10px 34px;margin-top:16px}dl.chiffres dd{font-size:21px;font-weight:650;font-variant-numeric:tabular-nums}
.alerte{display:flex;justify-content:space-between;align-items:center;gap:10px 16px;flex-wrap:wrap;margin-bottom:12px;padding:11px 16px;border-radius:12px;background:var(--amberbg)}.alerte.ko{background:var(--warnbg)}.alerte span{flex:1 1 300px}
.liste{background:var(--card);border:1px solid var(--line);border-radius:16px;overflow:hidden}
.rang{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 16px;align-items:center;padding:12px 16px;border-top:1px solid var(--line)}.rang:first-child{border-top:0}
.rang b{font-weight:600;overflow-wrap:anywhere}.rang a{color:inherit;text-decoration:none}.rang a:hover{color:var(--acc);text-decoration:underline}
.rang .fin{grid-row:1/3;grid-column:2;display:flex;gap:10px;align-items:center}
.etat{font-size:12.5px;font-weight:560;padding:3px 9px;border-radius:99px;background:var(--line);white-space:nowrap}.etat.ok{background:var(--okbg);color:var(--ok)}.etat.ko{background:var(--warnbg);color:var(--warn)}.etat.attention{background:var(--amberbg);color:var(--amber)}
.outils{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 14px;align-items:center}
input[type=search],input[type=url],select{border:1px solid var(--line);background:var(--card);border-radius:11px;padding:8px 12px;min-height:42px;max-width:100%}.outils input{flex:1 1 220px}
.reglage{display:flex;justify-content:space-between;align-items:center;gap:8px 20px;flex-wrap:wrap;padding:12px 0;border-top:1px solid var(--line)}.reglage:first-child{border-top:0;padding-top:0}.reglage:last-child{padding-bottom:0}
.reglage>span{flex:1 1 300px}.reglage small{display:block;color:var(--mute);font-size:13.5px}.reglage input[type=checkbox]{width:22px;height:22px;accent-color:var(--acc)}
.journal{padding:8px 14px;font:13px/1.6 ui-monospace,Consolas,monospace;max-height:calc(100vh - 210px);overflow:auto}.journal div{display:flex;gap:10px}.journal time{color:var(--mute);flex:none}.journal span{overflow-wrap:anywhere}.journal .erreur span{color:var(--warn)}.journal .attention span{color:var(--amber)}
@media (max-width:560px){.rang{grid-template-columns:minmax(0,1fr)}.rang .fin{grid-row:auto;grid-column:1}}
.vide{padding:26px 20px;text-align:center;color:var(--mute)}
.toast{position:fixed;left:50%;bottom:20px;transform:translateX(-50%);background:var(--ink);color:var(--bg);border-radius:12px;padding:10px 16px;max-width:calc(100vw - 24px)}
"""

PAGE = r"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>recherche-pc</title><style>""" + STYLE + r"""</style></head>
<body>
<header><nav aria-label="Pages"></nav><span class="lien-nas pastille" id="lien-nas"></span></header>
<main><div id="alertes" role="status"></div><div id="vue"></div></main>
<div class="toast" id="toast" role="status" hidden></div>
<script>
const $ = s => document.querySelector(s);
const PAGES = [['recherche', 'Recherche'], ['offres', 'Offres'], ['sites', 'Sites'], ['pc', 'Ce PC'], ['journal', 'Journal']];
let page = 'recherche', d = null, offres = {total: 0, offres: []}, recherche = '', niveau = '', texteJournal = '', cles = {};

function el(tag, props, ...enfants) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === 'class') n.className = v; else if (k === 'text') n.textContent = v;
    else if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v === true ? '' : v);
  }
  n.append(...enfants.flat().filter(e => e !== null && e !== undefined && e !== false));
  return n;
}
// Ne redessine que ce qui a changé : ni un clic ni une saisie ne sont interrompus.
function dessiner(zone, nom, donnees, construire) {
  const cle = JSON.stringify(donnees);
  if (cles[nom] === cle) return;
  cles[nom] = cle; zone.replaceChildren(...[construire()].flat().filter(Boolean));
}
const pluriel = (n, mot) => n + ' ' + mot.split(' ').map(m => n > 1 ? m + 's' : m).join(' ');
const nomSite = id => (d.noms || {})[id] || (id || '').replace(/[-_]+/g, ' ').replace(/(^| )\S/g, l => l.toUpperCase());
const jourParis = t => t.toLocaleDateString('fr-FR', {timeZone: 'Europe/Paris'});
function quand(iso) {
  if (!iso) return '';
  const t = new Date(iso), h = t.toLocaleTimeString('fr-FR', {hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Paris'}).replace(':', ' h ');
  const ecart = [['aujourd\'hui', 0], ['hier', -1], ['demain', 1]].find(([, j]) => jourParis(new Date(Date.now() + j * 864e5)) === jourParis(t));
  return (ecart ? ecart[0] : 'le ' + t.toLocaleDateString('fr-FR', {day: 'numeric', month: 'long', timeZone: 'Europe/Paris'})) + ' à ' + h;
}
function toast(texte) { $('#toast').textContent = texte; $('#toast').hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => $('#toast').hidden = true, 4000); }
async function agir(action, corps, reussi) {
  try {
    const r = await fetch('/local/' + action, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(corps || {})});
    const rep = await r.json();
    if (!r.ok) { toast(rep.erreur || 'Action impossible.'); actualiser(); return false; }
    if (reussi) toast(reussi);
    actualiser(); return true;
  } catch (e) { toast('Le programme ne répond pas. Rouvre-le depuis l\'icône près de l\'horloge.'); return false; }
}
const bouton = (texte, onclick, classe, props) => el('button', {type: 'button', class: 'btn ' + (classe || ''), text: texte, onclick, ...props});
const faits = (paires, classe) => el('dl', {class: classe}, paires.filter(p => p[1] !== null && p[1] !== undefined && p[1] !== '').map(([t, v]) => el('div', {}, el('dt', {text: t}), el('dd', {text: String(v)}))));
const vide = texte => el('div', {class: 'vide', text: texte});
const lienSur = url => /^https?:\/\//i.test(url || '') ? url : null;

function menu() {
  dessiner($('nav'), 'nav', [page, offres.total, d.a_relire.length], () => PAGES.map(([id, nom]) => {
    const n = id === 'offres' ? offres.total : id === 'sites' ? d.a_relire.length : 0;
    return el('button', {type: 'button', 'aria-current': id === page ? 'page' : null, onclick: () => aller(id)}, nom, n ? el('span', {class: 'n', text: n}) : null);
  }));
  const nas = (d.etat || {}).nas || {}, classe = nas.ok ? 'ok' : nas.ok === false ? 'ko' : '';
  $('#lien-nas').className = 'lien-nas pastille ' + classe;
  $('#lien-nas').textContent = nas.ok ? 'Relié au NAS' : nas.ok === false ? (nas.cle_refusee ? 'Clé refusée par le NAS' : 'NAS injoignable') : 'Connexion au NAS…';
}
function alertes() {
  const nas = (d.etat || {}).nas || {};
  dessiner($('#alertes'), 'alertes', [nas.ok, nas.cle_refusee, nas.erreur, nas.dernier_contact && quand(nas.dernier_contact), d.en_attente, d.actions], () => [
    !d.actions && el('div', {class: 'alerte'}, el('span', {text: 'Page en lecture seule : ouvre l\'application recherche-pc pour lancer une recherche.'})),
    nas.cle_refusee && el('div', {class: 'alerte ko'}, el('span', {text: 'Le NAS ne reconnaît plus ce PC : il a été révoqué, ou relié à nouveau ailleurs.'}), el('a', {class: 'btn', href: '/appairage', text: 'Relier de nouveau'})),
    nas.ok === false && !nas.cle_refusee && el('div', {class: 'alerte ko'},
      el('span', {text: 'Le NAS ne répond pas' + (nas.dernier_contact ? ' (dernier contact ' + quand(nas.dernier_contact) + ')' : '') + '. Vérifie que Tailscale est connecté. Les offres trouvées sont gardées ici.'}),
      bouton('Réessayer', () => agir('renvoyer', {}, 'Nouvel essai en cours.'))),
    d.en_attente > 0 && el('div', {class: 'alerte'}, el('span', {text: pluriel(d.en_attente, 'offre') + (d.en_attente > 1 ? ' attendent' : ' attend') + ' d\'être envoyée' + (d.en_attente > 1 ? 's' : '') + ' au NAS. L\'envoi se fait tout seul dès qu\'il répond.'}),
      nas.ok && bouton('Renvoyer', () => agir('renvoyer', {}, 'Envoi demandé.')))]);
}
const auto = n => n ? pluriel(n, 'passage') + ' par jour' : 'seulement à la demande';

function vueRecherche() {
  const e = d.etat || {}, p = e.passage, m = d.moteur, sites = Object.entries(e.sources || {}), a_faire = sites.filter(([, s]) => ['en cours', 'en attente'].includes(s.etat));
  const lus = sites.filter(([, s]) => s.etat === 'en cours').map(([id]) => id), somme = k => sites.reduce((t, [, s]) => t + (s[k] || 0), 0);
  const cle = [m, p, somme('nouvelles'), somme('deja_vues'), lus, sites.length, a_faire.length, d.a_relire, offres.offres.slice(0, 5), d.reglages.passages_par_jour, d.actions];
  dessiner($('#vue'), 'vue', cle, () => {
    const fini = p && p.fin ? 'Dernière recherche ' + quand(p.fin) + ' : ' + (p.nouvelles ? pluriel(p.nouvelles, 'nouvelle offre') : 'aucune nouvelle offre')
      + (p.etat === 'arrete' ? ', arrêtée avant la fin' : p.etat === 'echec' ? ', interrompue par une erreur' : '') + '.' : 'Aucune recherche pour le moment.';
    const suite = m.prochain ? 'Prochaine recherche automatique ' + (new Date(m.prochain) - Date.now() < 18e4 ? 'dans quelques minutes.' : d.reglages.passages_par_jour === 1 ? 'demain, dès que le PC sera allumé.' : quand(m.prochain) + ', si le PC est allumé.') : 'Les recherches partent seulement à la demande.';
    const titre = m.arret_demande ? 'Arrêt en cours' : m.en_cours ? 'Recherche en cours' : m.pret ? 'Prêt à chercher' : 'Démarrage';
    return [el('section', {class: 'panneau'},
      el('div', {class: 'tete'},
        el('div', {}, el('h1', {class: 'pastille ' + (m.en_cours ? 'actif' : m.pret ? 'ok' : ''), text: titre}),
          el('p', {class: 'meta', text: m.en_cours ? 'Commencée ' + quand(p && p.debut) + (p && p.cible ? ', sur ' + pluriel(p.cible, 'site') : '') + '. Tu peux fermer la fenêtre : elle continue.' : fini}),
          m.en_cours ? null : el('p', {class: 'meta', text: suite})),
        el('div', {class: 'actions'}, m.en_cours
          ? bouton(m.arret_demande ? 'Arrêt demandé' : 'Arrêter', () => agir('arreter', {}, 'Arrêt demandé : les sites en cours se terminent.'), '', {disabled: m.arret_demande})
          : [d.a_relire.length ? bouton('Relire ' + pluriel(d.a_relire.length, 'site') + ' à compléter', () => agir('lancer', {sites: d.a_relire}, 'Relecture lancée.'), '', {disabled: !m.pret}) : null,
             bouton('Lancer la recherche', () => agir('lancer', {}, 'Recherche lancée.'), 'primaire', {disabled: !m.pret})])),
      m.en_cours && sites.length ? [el('div', {class: 'avance', role: 'progressbar', 'aria-label': 'Sites terminés', 'aria-valuemin': 0, 'aria-valuemax': sites.length, 'aria-valuenow': sites.length - a_faire.length},
          el('i', {style: 'width:' + Math.round(100 * (sites.length - a_faire.length) / sites.length) + '%'})),
        el('p', {class: 'meta', text: lus.length ? 'Lit ' + lus.slice(0, 6).map(nomSite).join(', ') + (lus.length > 6 ? ' et ' + pluriel(lus.length - 6, 'autre') : '') : 'Envoi des dernières offres'})] : null,
      sites.length ? faits([['Sites terminés', (sites.length - a_faire.length) + ' sur ' + sites.length], ['Offres lues', somme('nouvelles')], ['Nouvelles pour le NAS', m.en_cours || !p ? null : p.nouvelles], ['Refusées par le NAS', !m.en_cours && p && p.refusees || null], ['Déjà connues, non rouvertes', somme('deja_vues')]], 'chiffres') : null),
      el('h2', {text: 'Dernières offres trouvées'}),
      el('div', {class: 'liste'}, offres.offres.length && !recherche ? offres.offres.slice(0, 5).map(rangOffre) : vide('Les offres envoyées au NAS apparaîtront ici.')),
      offres.total > 5 ? el('p', {style: 'margin-top:12px'}, bouton('Voir les ' + offres.total + ' offres', () => aller('offres'))) : null];
  });
}
function rangOffre(o) {
  const url = lienSur(o.url), details = [o.entreprise, o.lieu, o.contrat, o.publie_le && !o.date_estimee ? 'publiée le ' + new Date(o.publie_le).toLocaleDateString('fr-FR', {day: 'numeric', month: 'long', timeZone: 'Europe/Paris'}) : 'date de parution inconnue'];
  return el('div', {class: 'rang'}, el('b', {}, url ? el('a', {href: url, target: '_blank', rel: 'noopener noreferrer', text: o.intitule}) : o.intitule),
    el('span', {class: 'meta', text: details.filter(Boolean).join(' · ')}), el('span', {class: 'fin meta', text: 'Trouvée ' + quand(o.le)}));
}
function vueOffres() {
  if (!$('#liste-offres')) $('#vue').replaceChildren(el('div', {class: 'outils'},
      el('input', {type: 'search', value: recherche, placeholder: 'Métier, entreprise, ville…', 'aria-label': 'Chercher dans les offres', oninput: ev => { recherche = ev.target.value; clearTimeout(vueOffres.t); vueOffres.t = setTimeout(lireOffres, 250); }}),
      d.nas_url ? el('a', {class: 'btn', href: d.nas_url, target: '_blank', rel: 'noopener noreferrer', text: 'Voir les notes sur le NAS'}) : null),
    el('p', {class: 'meta', id: 'compte-offres', style: 'margin-bottom:10px'}), el('div', {class: 'liste', id: 'liste-offres'}));
  dessiner($('#liste-offres'), 'offres', [offres, recherche], () => {
    $('#compte-offres').textContent = pluriel(offres.total, 'offre') + (offres.total > offres.offres.length ? ', les ' + offres.offres.length + ' dernières affichées' : '') + '. Les notes selon ton profil sont sur le NAS.';
    return offres.offres.length ? offres.offres.map(rangOffre) : vide(recherche ? 'Aucune offre ne contient ces mots.' : 'Les offres envoyées au NAS apparaîtront ici après la prochaine recherche.');
  });
}
function vueSites() {
  const e = d.etat || {}, tous = {...d.sante};
  if (d.moteur.en_cours) for (const [id, s] of Object.entries(e.sources || {})) if (['en cours', 'en attente'].includes(s.etat)) tous[id] = {...tous[id], etat: s.etat, alerte: '', motif: '', nouvelles: s.nouvelles, deja_vues: s.deja_vues};
  dessiner($('#vue'), 'vue', [tous, d.a_relire, d.moteur], () => {
    const rang = s => s.etat === 'en cours' ? 0 : s.alerte || s.etat === 'en erreur' ? 1 : s.etat === 'incomplète' ? 2 : s.etat === 'complète' ? 4 : 3;
    const ids = Object.keys(tous).sort((a, b) => rang(tous[a]) - rang(tous[b]) || nomSite(a).localeCompare(nomSite(b), 'fr'));
    if (!ids.length) return el('div', {class: 'liste'}, vide('L\'état de chaque site apparaîtra ici après la première recherche.'));
    const libre = d.moteur.pret && !d.moteur.en_cours, bons = ids.filter(i => rang(tous[i]) === 4).length;
    return [el('div', {class: 'tete', style: 'margin-bottom:14px'}, el('div', {}, el('h1', {text: bons + ' sites sur ' + ids.length + ' lus en entier'}),
        el('p', {class: 'meta', text: 'Pour activer un site ou le mettre en pause : sur le NAS, onglet Emploi, Recherche, « Sites lus par le PC ».'})),
        d.a_relire.length ? el('div', {class: 'actions'}, bouton('Relire les ' + d.a_relire.length + ' à compléter', () => agir('lancer', {sites: d.a_relire}, 'Relecture lancée.'), 'primaire', {disabled: !libre})) : null),
      el('div', {class: 'liste'}, ids.map(id => {
        const s = tous[id], r = rang(s);
        const detail = [s.alerte || s.motif, pluriel(s.nouvelles || 0, 'nouvelle') + ', ' + (s.deja_vues || 0) + ' déjà connue' + (s.deja_vues > 1 ? 's' : ''), r !== 4 && r !== 0 && s.dernier_bon ? 'dernière lecture entière ' + quand(s.dernier_bon) : '', s.echecs > 1 ? s.echecs + ' échecs de suite' : ''];
        return el('div', {class: 'rang'}, el('b', {text: nomSite(id)}), el('span', {class: 'meta', text: detail.filter(Boolean).join(' · ')}),
          el('span', {class: 'fin'}, el('span', {class: 'etat ' + ['', 'ko', 'attention', '', 'ok'][r], text: s.alerte ? 'à vérifier' : s.etat}),
            bouton('Relire', () => agir('lancer', {sites: [id]}, nomSite(id) + ' : relecture lancée.'), 'petit', {disabled: !libre, 'aria-label': 'Relire ' + nomSite(id)})));
      }))];
  });
}
function vuePc() {
  const f = d.machine || {}, r = d.reglages, nas = (d.etat || {}).nas || {}, go = v => Math.round(v) + ' Go';
  const infos = [['Système', f.systeme], ['Processeur', f.processeur && f.processeur + (f.coeurs ? ', ' + f.coeurs + ' cœurs' : '')],
    ['Charge du processeur', f.charge_pct !== undefined ? Math.round(f.charge_pct) + ' %' : null], ['Mémoire', f.memoire_go && go(f.memoire_libre_go) + ' libres sur ' + go(f.memoire_go)],
    ['Disque', f.disque_go && go(f.disque_libre_go) + ' libres sur ' + go(f.disque_go)], ['Alimentation', f.alimentation && f.alimentation + (f.batterie_pct !== undefined ? ', ' + f.batterie_pct + ' %' : '')],
    ['Adresse locale', f.adresse], ['Allumé depuis', f.allume_le && quand(f.allume_le)], ['Programme', 'version ' + d.version + (f.programme_mo ? ', ' + f.programme_mo + ' Mo utilisés' : '')], ['Lecture des sites', (d.etat || {}).mode === 'complet' ? 'complète' : (d.etat || {}).mode === 'leger' ? 'légère, sans navigateur' : null]];
  if (!$('#faits-pc')) $('#vue').replaceChildren(el('section', {class: 'panneau'}, el('h1', {text: f.nom || 'Ce PC', style: 'margin-bottom:16px'}), el('div', {id: 'faits-pc'})),
    el('h2', {text: 'Réglages'}), el('section', {class: 'panneau', id: 'reglages'}), el('h2', {text: 'NAS'}), el('section', {class: 'panneau', id: 'nas-pc'}));
  dessiner($('#faits-pc'), 'faits', infos, () => faits(infos));
  const choix = (nom, valeur, options) => el('select', {'aria-label': nom, disabled: !d.actions, onchange: ev => agir('reglages', {[nom]: nom === 'mode' ? ev.target.value : Number(ev.target.value)}, 'Réglage enregistré.')},
    options.map(([v, t]) => el('option', {value: v, text: t, selected: v === valeur})));
  dessiner($('#reglages'), 'reglages', [r, d.actions], () => [
    el('label', {class: 'reglage'}, el('span', {}, 'Recherches automatiques', el('small', {text: 'Plusieurs par jour : tu vois les offres dans les heures qui suivent leur parution. Les annonces déjà lues ne sont pas rouvertes.'})),
      choix('passages_par_jour', r.passages_par_jour, [0, 1, 2, 3, 4].map(n => [n, n ? auto(n) : 'À la demande']))),
    el('label', {class: 'reglage'}, el('span', {}, 'Lecture des sites', el('small', {text: 'Légère : sans navigateur, plus économe, mais les sites qui en demandent un sont sautés.'})),
      choix('mode', r.mode === 'complet' ? 'auto' : r.mode, [['auto', 'Complète'], ['leger', 'Légère']])),
    el('label', {class: 'reglage'}, el('span', {}, 'Démarrer avec Windows', el('small', {text: r.demarrage_possible ? 'Sans fenêtre : seulement l\'icône près de l\'horloge.' : 'Disponible avec le programme installé (recherche-pc.exe).'})),
      el('input', {type: 'checkbox', checked: r.demarrage, disabled: !d.actions || !r.demarrage_possible, onchange: ev => agir('reglages', {demarrage: ev.target.checked}, 'Réglage enregistré.').then(ok => { if (!ok) cles.reglages = ''; })}))]);
  dessiner($('#nas-pc'), 'nas-pc', [d.nas_url, nas.ok, nas.erreur, nas.dernier_contact && quand(nas.dernier_contact), d.actions], () => el('div', {class: 'tete'},
    el('div', {}, el('b', {text: d.nas_url || 'Aucun NAS'}), el('span', {class: 'meta', text: (nas.ok ? 'Relié' : nas.erreur || 'Pas encore de réponse') + (nas.dernier_contact ? ', dernier contact ' + quand(nas.dernier_contact) : '')})),
    el('div', {class: 'actions'}, bouton('Tester la connexion', () => agir('renvoyer', {}, 'Le résultat s\'affiche en haut à droite.'), '', {disabled: !d.actions}),
      bouton('Délier ce PC', async () => { if (confirm('Délier ce PC du NAS ? Il ne cherchera plus tant qu\'il n\'est pas relié de nouveau.') && await agir('deconnecter')) location.href = '/appairage'; }, '', {disabled: !d.actions}))));
}
function vueJournal() {
  if (!$('#lignes')) $('#vue').replaceChildren(el('div', {class: 'outils'},
      el('input', {type: 'search', value: texteJournal, placeholder: 'Chercher un site ou un mot', 'aria-label': 'Chercher dans le journal', oninput: ev => { texteJournal = ev.target.value; vueJournal(); }}),
      el('select', {'aria-label': 'Niveau', onchange: ev => { niveau = ev.target.value; vueJournal(); }}, [['', 'Tout'], ['attention', 'Attention'], ['erreur', 'Erreurs']].map(([v, t]) => el('option', {value: v, text: t, selected: v === niveau})))),
    el('div', {class: 'liste journal', id: 'lignes'}));
  const lignes = d.journal.filter(l => (!niveau || l.niveau === niveau) && (nomSite(l.source) + ' ' + l.texte).toLowerCase().includes(texteJournal.toLowerCase())).reverse();
  dessiner($('#lignes'), 'journal', lignes, () => lignes.length ? lignes.map(l => el('div', {class: l.niveau}, el('time', {datetime: l.ts, text: new Date(l.ts).toLocaleString('fr-FR', {day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Paris'})}),
    el('span', {text: (l.source ? nomSite(l.source) + ' : ' : '') + l.texte}))) : vide('Rien à afficher.'));
}
const VUES = {recherche: vueRecherche, offres: vueOffres, sites: vueSites, pc: vuePc, journal: vueJournal};
function rendre() { if (!d) return; menu(); alertes(); VUES[page](); }
function aller(id) { page = id; cles = {alertes: cles.alertes}; $('#vue').replaceChildren(); scrollTo(0, 0); if (id !== 'offres' && recherche) { recherche = ''; lireOffres(); } rendre(); }
async function lireOffres() { const q = recherche; try { const r = await (await fetch('/offres?q=' + encodeURIComponent(q), {cache: 'no-store'})).json(); if (q === recherche) { offres = r; rendre(); } } catch (e) { /* le prochain tour réessaie */ } }
async function actualiser() {
  try { d = await (await fetch('/etat', {cache: 'no-store'})).json(); rendre(); }
  catch (e) { $('#lien-nas').className = 'lien-nas pastille ko'; $('#lien-nas').textContent = 'Le programme ne répond pas'; }
}
actualiser().then(lireOffres); setInterval(actualiser, 2000); setInterval(lireOffres, 6000);
</script>
</body></html>
"""

PAGE_APPAIRAGE = r"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>recherche-pc : connexion au NAS</title><style>""" + STYLE + r"""
main{max-width:600px;padding-top:40px}form{display:grid;gap:8px;margin-top:18px}label{font-weight:560}
#code{font:700 36px/1.2 ui-monospace,Consolas,monospace;letter-spacing:6px;margin-top:18px}#msg{margin-top:12px}#msg.ok{color:var(--ok)}#msg.ko{color:var(--warn)}
</style></head>
<body>
<main><section class="panneau">
<h1>Relier ce PC au NAS</h1>
<p class="meta">Le NAS donne un code, qu'un administrateur approuve sur le portail. Aucun mot de passe à saisir ici.</p>
<form id="formulaire"><label for="nas">Adresse du NAS</label>
<input id="nas" type="url" placeholder="https://…" required autofocus>
<button class="btn primaire" id="bouton">Se connecter</button></form>
<div id="code" aria-live="polite"></div>
<p id="consigne" class="meta"></p>
<p id="msg" role="status"></p>
</section></main>
<script>
const $ = id => document.getElementById(id);
let minuterie = null;
function montrer(texte, classe) { $('msg').textContent = texte; $('msg').className = classe || ''; }
fetch('/etat').then(r => r.json()).then(d => { if (d.nas_url && !$('nas').value) $('nas').value = d.nas_url; }).catch(() => {});
$('formulaire').addEventListener('submit', async ev => {
  ev.preventDefault();
  $('bouton').disabled = true; montrer('Demande envoyée au NAS…');
  try {
    const r = await fetch('/local/appairer', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({nas_url: $('nas').value.trim()})});
    const d = await r.json();
    if (!r.ok) { montrer(d.erreur || 'Erreur inattendue.', 'ko'); return; }
    $('code').textContent = d.code;
    $('consigne').textContent = 'Sur le portail du NAS : onglet Emploi, Recherche, « PC reliés ». Saisis ce code et approuve. Il est valable 10 minutes.';
    montrer('En attente de l\'approbation…');
    clearInterval(minuterie);
    minuterie = setInterval(() => suivre(d.id), 3000);
  } catch (e) { montrer('Le programme ne répond pas. Rouvre-le.', 'ko'); }
  finally { $('bouton').disabled = false; }
});
async function suivre(id) {
  let d;
  try { d = await (await fetch('/local/appairer/statut?id=' + id)).json(); } catch (e) { return; }
  if (d.statut === 'approuve') { clearInterval(minuterie); montrer('Relié au NAS.', 'ok'); setTimeout(() => location.href = '/', 1200); }
  else if (['annule', 'expire', 'consomme'].includes(d.statut)) {
    clearInterval(minuterie); $('code').textContent = ''; $('consigne').textContent = '';
    montrer({annule: 'Demande annulée après trop de codes faux', expire: 'Le code a expiré', consomme: 'Ce code a déjà servi'}[d.statut] + ' : recommence.', 'ko');
  }
}
</script>
</body></html>
"""
