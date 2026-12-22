import httpx

from recherche_pc.depot import vider_file
from recherche_pc.file_locale import FileLocale
from recherche_pc.nas import ClientNAS
from recherche_pc.offre import Offre


def offre(i):
    return Offre(source="ft", source_id=str(i), intitule="I", entreprise="E", description="d" * 300,
                 url=f"https://ex.com/{i}", lieu="L", publie_le="2026-12-20T08:30:00+01:00")


def client(statut):
    def gestion(req):
        if statut is None:
            raise httpx.ConnectError("hors ligne", request=req)
        return httpx.Response(200, json={"acceptees": 1, "doublons": 0})
    return ClientNAS("https://nas.example", "k", transport=httpx.MockTransport(gestion))


def test_vider_file_quand_le_nas_revient(tmp_path):
    f = FileLocale(tmp_path)
    f.ajouter([offre(1)])
    assert vider_file(client(None), f) == 0 and len(f.lots()) == 1       # toujours injoignable : le lot reste
    assert vider_file(client(200), f) == 1 and f.lots() == []


def test_un_lot_invalide_ne_bloque_pas_les_suivants(tmp_path):
    f = FileLocale(tmp_path)
    f.ajouter([offre(1)])
    f.ajouter([offre(2)])
    refuse = lambda req: httpx.Response(400 if b'"1"' in req.content else 200, json={"acceptees": 1, "doublons": 0})
    assert vider_file(ClientNAS("https://nas.example", "k", transport=httpx.MockTransport(refuse)), f) == 1
    assert f.lots() == [] and len(list(tmp_path.glob("*.refuse"))) == 1
