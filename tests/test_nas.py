import json
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
import pytest

from recherche_pc.nas import ClientNAS, NASInjoignable, NASRefus, SourceConfig
from recherche_pc.offre import Offre

PARIS = ZoneInfo("Europe/Paris")


def offre(i=1):
    return Offre(source="ft", source_id=str(i), intitule="Ingénieur", entreprise="Acme", description="d" * 300,
                 url=f"https://ex.com/{i}", lieu="Toulouse", publie_le="2026-12-20T08:30:00+01:00")


def client_avec(gestionnaire):
    return ClientNAS("https://nas.example", "cle-test", transport=httpx.MockTransport(gestionnaire))


def test_lire_sources_et_en_tete_bearer():
    vus = {}

    def gestion(req):
        vus["auth"] = req.headers["Authorization"]
        vus["chemin"] = req.url.path
        return httpx.Response(200, json={"sources": [
            {"id": "ft", "type": 1, "domaine": "francetravail.fr", "methode": "sitemap", "activee": True}]})

    sources = client_avec(gestion).lire_sources()
    assert sources == [SourceConfig("ft", 1, "francetravail.fr", "sitemap", True)]
    assert vus == {"auth": "Bearer cle-test", "chemin": "/emploi/pc/api/sources"}


def test_deposer_envoie_les_offres_et_lit_la_reponse():
    corps = {}

    def gestion(req):
        corps["json"] = json.loads(req.content)
        return httpx.Response(200, json={"acceptees": 1, "doublons": 0})

    reponse = client_avec(gestion).deposer([offre(1)])
    assert reponse.acceptees == 1 and reponse.doublons == 0
    assert corps["json"]["offres"][0]["source_id"] == "1"


def test_erreur_de_transport_leve_nas_injoignable():
    def gestion(req):
        raise httpx.ConnectError("refusé", request=req)

    with pytest.raises(NASInjoignable):
        client_avec(gestion).deposer([offre()])


def test_code_401_leve_nas_refus():
    with pytest.raises(NASRefus) as err:
        client_avec(lambda req: httpx.Response(401, text="clé refusée")).lire_sources()
    assert err.value.status == 401
