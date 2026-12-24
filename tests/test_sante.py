"""Santé des sites et offres gardées pour la fenêtre."""
from recherche_pc.offre import Offre
from recherche_pc.rapport import ResultatSource as R
from recherche_pc.sante import Sante
from recherche_pc.trouvailles import GARDE, Trouvailles


def test_un_site_devenu_muet_est_signale(tmp_path):
    s = Sante(tmp_path)
    assert s.noter(R("orange", "complète", listees=45)) == ""
    assert "45" in s.noter(R("orange", "complète"))
    assert s.a_relire() == ["orange"] and s.lire()["orange"]["echecs"] == 1
    assert s.noter(R("orange", "complète", listees=40)) == "" and s.a_relire() == []


def test_un_petit_site_vide_est_normal(tmp_path):
    s = Sante(tmp_path)
    s.noter(R("petit", "complète", listees=2))
    assert s.noter(R("petit", "complète")) == "" and s.noter(R("neuf", "complète")) == ""


def test_a_relire_sans_les_sites_qui_refusent(tmp_path):
    s = Sante(tmp_path)
    for id, etat in (("a", "incomplète"), ("b", "en erreur"), ("c", "bloquée"), ("d", "complète"), ("e", "non lue (mode léger)")):
        s.noter(R(id, etat))
    assert s.a_relire() == ["a", "b"]
    s.garder(["b", "d"])
    assert set(s.lire()) == {"b", "d"}


def test_un_arret_demande_n_est_pas_un_echec(tmp_path):
    s = Sante(tmp_path)
    s.noter(R("a", "en erreur"))
    s.noter(R("a", "incomplète", motif="arrêt demandé"))
    assert s.lire()["a"]["echecs"] == 1


def test_fichier_abime_ignore(tmp_path):
    (tmp_path / "sante.json").write_text("{coup", encoding="utf-8")
    assert Sante(tmp_path).a_relire() == []


def offre(i, intitule="Ingénieur", lieu="Paris"):
    return Offre("acme", str(i), intitule, "Acme", "d" * 300, f"https://a.example/{i}", lieu, "2026-12-24")


def test_offres_les_plus_recentes_d_abord_et_recherche_sans_accents(tmp_path):
    t = Trouvailles(tmp_path)
    t.ajouter([offre(1), offre(2, "Développeur", "Évry")])
    assert [o["intitule"] for o in t.lire()["offres"]] == ["Développeur", "Ingénieur"]
    assert t.lire("EVRY developpeur")["total"] == 1 and t.lire("lyon")["total"] == 0


def test_offres_bornees_et_ligne_coupee_ignoree(tmp_path):
    t = Trouvailles(tmp_path)
    t.ajouter([offre(i) for i in range(GARDE + 5)])
    t.elaguer()
    with t.chemin.open("a", encoding="utf-8") as f:
        f.write('{"intitule": "cou')
    assert t.lire()["total"] == GARDE and len(t.lire()["offres"]) == 200
