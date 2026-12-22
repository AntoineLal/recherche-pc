"""Client du NAS. Contrat (routes de /emploi/pc/api/, voir emploi/src/emploi/web/serveur.py) :

Sans clé (appairage) :
- POST /emploi/pc/api/appairage            -> {id, code, expire_le}
- GET  /emploi/pc/api/appairage/<id>       -> {statut} ou {statut: "approuve", cle} une seule fois

Avec la clé du PC (Authorization: Bearer <clé>) :
- GET  /emploi/pc/api/sources
- POST /emploi/pc/api/etat                 <- état courant
- POST /emploi/pc/api/evenements           <- {evenements: [...]}   -> {acceptes}
- POST /emploi/pc/api/passages             <- passage terminé, avec rapport Markdown
- POST /emploi/pc/api/offres               <- {offres: [...]}       -> {acceptees, doublons}
- GET  /emploi/pc/api/commandes            -> {commandes: [...]}
- POST /emploi/pc/api/commandes/<id>       <- {statut, resultat}
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import httpx

from recherche_pc import USER_AGENT
from recherche_pc.offre import Offre

BASE = "/emploi/pc/api"


class NASInjoignable(Exception):
    pass


class NASRefus(Exception):
    def __init__(self, status: int, message: str = ""):
        super().__init__(f"le NAS a refusé la requête ({status}) {message}".strip())
        self.status = status


@dataclass(frozen=True)
class SourceConfig:
    id: str
    type: int
    domaine: str
    methode: str
    activee: bool


@dataclass(frozen=True)
class ReponseDepot:
    acceptees: int
    doublons: int


class ClientNAS:
    def __init__(self, base_url: str, cle: str = "", transport: httpx.BaseTransport | None = None):
        entetes = {"User-Agent": USER_AGENT}
        if cle:
            entetes["Authorization"] = f"Bearer {cle}"
        self._http = httpx.Client(base_url=base_url.rstrip("/"), headers=entetes, timeout=15.0, transport=transport)

    def _appel(self, methode: str, chemin: str, **kwargs) -> httpx.Response:
        try:
            reponse = self._http.request(methode, chemin, **kwargs)
        except httpx.TransportError as err:
            raise NASInjoignable(str(err)) from err
        if not reponse.is_success:
            raise NASRefus(reponse.status_code, reponse.text[:200])
        return reponse

    # ---------- appairage (sans clé) ----------

    def demander_appairage(self) -> dict:
        return self._appel("POST", f"{BASE}/appairage").json()

    def statut_appairage(self, id: int) -> dict:
        return self._appel("GET", f"{BASE}/appairage/{id}").json()

    # ---------- routes du PC (avec clé) ----------

    def lire_jours(self) -> int | None:
        """Plus grande ancienneté d'offre qu'un profil accepte ; None si le NAS ne le dit pas (version précédente)."""
        jours = self._appel("GET", f"{BASE}/sources").json().get("jours")
        return jours if isinstance(jours, int) else None

    def lire_sources(self) -> list[SourceConfig]:
        donnees = self._appel("GET", f"{BASE}/sources").json()["sources"]
        return [SourceConfig(**{k: d[k] for k in ("id", "type", "domaine", "methode", "activee")}) for d in donnees]

    def deposer(self, lot: list[Offre]) -> ReponseDepot:
        j = self._appel("POST", f"{BASE}/offres", json={"offres": [asdict(o) for o in lot]}).json()
        return ReponseDepot(acceptees=int(j["acceptees"]), doublons=int(j["doublons"]))

    def envoyer_etat(self, etat: dict) -> None:
        self._appel("POST", f"{BASE}/etat", json=etat)

    def envoyer_evenements(self, lot: list[dict]) -> int:
        return int(self._appel("POST", f"{BASE}/evenements", json={"evenements": lot}).json()["acceptes"])

    def envoyer_passage(self, passage: dict) -> None:
        self._appel("POST", f"{BASE}/passages", json=passage)

    def lire_commandes(self) -> list[dict]:
        return self._appel("GET", f"{BASE}/commandes").json()["commandes"]

    def repondre_commande(self, id: int, statut: str, resultat: str = "") -> None:
        self._appel("POST", f"{BASE}/commandes/{id}", json={"statut": statut, "resultat": resultat})
