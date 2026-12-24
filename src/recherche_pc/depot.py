"""File de secours : ce qui n'a pas pu partir vers le NAS attend sur le PC. L'envoi en direct est dans envoi.py."""
from __future__ import annotations

import threading

from recherche_pc.file_locale import FileLocale
from recherche_pc.nas import ClientNAS, NASInjoignable, NASRefus

TAILLE_LOT = 20  # limite du NAS par dépôt


_VERROU = threading.Lock()     # le passage et le contrôle peuvent vouloir vider la file en même temps


def vider_file(client: ClientNAS, file: FileLocale) -> int:
    with _VERROU:
        return _vider(client, file)


def _vider(client: ClientNAS, file: FileLocale) -> int:
    """Renvoie les lots en attente vers le NAS. S'arrête au premier échec ; un lot invalide est mis de côté."""
    envoyes = 0
    for chemin in file.lots():
        try:
            client.deposer(file.lire(chemin))
        except NASInjoignable:
            break
        except NASRefus as err:
            if err.status not in (400, 413):
                break
            chemin.rename(chemin.with_suffix(".refuse"))
            continue
        file.retirer(chemin)
        envoyes += 1
    return envoyes
