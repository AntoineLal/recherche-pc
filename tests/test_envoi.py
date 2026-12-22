"""Envoi en direct : l'offre part tout de suite, et rien ne se perd."""
import time

from recherche_pc.envoi import EnvoiDirect
from recherche_pc.file_locale import FileLocale
from recherche_pc.memoire import Memoire
from recherche_pc.nas import NASInjoignable, NASRefus, ReponseDepot
from recherche_pc.offre import Offre


def offre(i, intitule="Analyste"):
    return Offre(source="acme", source_id=str(i), intitule=intitule, entreprise="E", description="d" * 300,
                 url=f"https://ex.com/{i}", lieu="L", publie_le="2026-12-20T08:30:00+01:00")


class FauxNAS:
    def __init__(self, erreur=None):
        self.lots, self.erreur = [], erreur

    def deposer(self, lot):
        if self.erreur:
            e = self.erreur(lot)
            if e:
                raise e
        self.lots.append([o.source_id for o in lot])
        return ReponseDepot(len(lot), 0)


def monter(tmp_path, nas, attente=0.05):
    file, memoire = FileLocale(tmp_path / "file"), Memoire(tmp_path / "m.db")
    return EnvoiDirect(nas, file, memoire, attente=attente), file, memoire


def test_part_sans_attendre_la_fin(tmp_path):
    nas = FauxNAS()
    envoi, _, memoire = monter(tmp_path, nas)
    envoi.ajouter(offre(1), "u1")
    for _ in range(100):
        if nas.lots:
            break
        time.sleep(0.02)
    assert nas.lots == [["1"]]                      # déjà au NAS alors que le passage continue
    envoi.ajouter(offre(2), "u2")
    envoi.fermer()
    assert nas.lots == [["1"], ["2"]] and memoire.connues("acme") == {"u1", "u2"}


def test_jamais_plus_de_vingt_par_depot(tmp_path):
    nas = FauxNAS()
    envoi, _, _ = monter(tmp_path, nas, attente=0.3)
    for i in range(45):
        envoi.ajouter(offre(i), str(i))
    envoi.fermer()
    assert sum(map(len, nas.lots)) == 45 and max(map(len, nas.lots)) == 20 and envoi.acceptees == 45


def test_nas_injoignable_garde_les_offres(tmp_path):
    envoi, file, memoire = monter(tmp_path, FauxNAS(lambda lot: NASInjoignable("x")))
    envoi.ajouter(offre(1), "u1")
    envoi.fermer()
    assert len(file.lots()) == 1 and envoi.en_file == 1 and memoire.connues("acme") == {"u1"}


def test_cle_refusee_garde_les_offres(tmp_path):
    envoi, file, _ = monter(tmp_path, FauxNAS(lambda lot: NASRefus(401)))
    envoi.ajouter(offre(1), "u1")
    envoi.fermer()
    assert len(file.lots()) == 1


def test_une_offre_invalide_ne_bloque_pas_son_lot(tmp_path):
    nas = FauxNAS(lambda lot: NASRefus(400) if any(o.source_id == "2" for o in lot) else None)
    envoi, file, _ = monter(tmp_path, nas, attente=0.3)
    for i in (1, 2, 3):
        envoi.ajouter(offre(i), str(i))
    envoi.fermer()
    assert sorted(x for lot in nas.lots for x in lot) == ["1", "3"] and envoi.refusees == 1 and file.lots() == []


def test_erreur_imprevue_les_annonces_seront_relues(tmp_path):
    envoi, _, memoire = monter(tmp_path, FauxNAS(lambda lot: ValueError("réponse illisible")))
    envoi.ajouter(offre(1), "u1")
    envoi.fermer()
    assert memoire.connues("acme") == set()
