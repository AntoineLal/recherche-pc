"""Contrôleur : prend les commandes du NAS (lancer, arrêter), répond, et suit le passage."""
import threading

from recherche_pc.controleur import Controleur


class FauxClient:
    def __init__(self, commandes):
        self.commandes = commandes
        self.reponses = []

    def lire_commandes(self):
        return [c for c in self.commandes if c["statut"] == "en_attente"]

    def repondre_commande(self, id, statut, resultat=""):
        self.reponses.append((id, statut, resultat))
        for c in self.commandes:
            if c["id"] == id:
                c["statut"] = statut


class FauxTelemetrie:
    def pousser_etat(self, etat):
        return True

    def pousser_journal(self):
        return 0


def test_lancer_est_pris_puis_termine(tmp_path):
    client = FauxClient([{"id": 1, "action": "lancer", "statut": "en_attente"}])
    ctrl = Controleur(client, FauxTelemetrie(), lambda arret, sites: (0, "Rapport : ok"))
    ctrl.tour({})
    ctrl._fil.join(5)
    ctrl.tour({})
    assert [r[1] for r in client.reponses] == ["prise", "faite"]
    assert client.reponses[-1][2] == "Rapport : ok"


def test_lancer_pendant_un_passage_est_refuse(tmp_path):
    client = FauxClient([{"id": 1, "action": "lancer", "statut": "en_attente"}])
    arret = threading.Event()
    ctrl = Controleur(client, FauxTelemetrie(), lambda a, s: (a.wait(5), (0, "fin"))[1])
    ctrl.tour({})
    client.commandes.append({"id": 2, "action": "lancer", "statut": "en_attente"})
    ctrl.tour({})
    assert (2, "refusee", "passage déjà en cours") in client.reponses
    ctrl._arret.set()
    ctrl._fil.join(5)


def test_arreter_sans_passage_est_refuse(tmp_path):
    client = FauxClient([{"id": 5, "action": "arreter", "statut": "en_attente"}])
    Controleur(client, FauxTelemetrie(), lambda a, s: (0, "")).tour({})
    assert client.reponses == [(5, "refusee", "aucun passage en cours")]


def test_arreter_pendant_un_passage_le_coupe(tmp_path):
    client = FauxClient([{"id": 1, "action": "lancer", "statut": "en_attente"}])
    ctrl = Controleur(client, FauxTelemetrie(), lambda a, s: (a.wait(5), (0, "arrêté"))[1])
    ctrl.tour({})
    client.commandes.append({"id": 3, "action": "arreter", "statut": "en_attente"})
    ctrl.tour({})
    ctrl._fil.join(5)
    ctrl.tour({})
    assert (3, "prise", "") in client.reponses
    assert (3, "faite", "arrêté") in client.reponses


def test_un_passage_qui_plante_est_signale(tmp_path):
    client = FauxClient([{"id": 1, "action": "lancer", "statut": "en_attente"}])

    def panne(arret, sites):
        raise OSError("disque plein")
    ctrl = Controleur(client, FauxTelemetrie(), panne)
    ctrl.tour({})
    ctrl._fil.join(5)
    ctrl.tour({})
    assert client.reponses[-1][1] == "faite" and "disque plein" in client.reponses[-1][2]


def test_commande_prise_par_un_autre_pc_n_est_pas_executee():
    from recherche_pc.nas import NASRefus
    client, lances = FauxClient([{"id": 1, "action": "lancer", "statut": "en_attente"}]), []

    def refuser(*a):
        raise NASRefus(409)
    client.repondre_commande = refuser
    ctrl = Controleur(client, FauxTelemetrie(), lambda a, s: lances.append(s))
    ctrl.tour({})
    assert not ctrl.en_cours() and lances == []
