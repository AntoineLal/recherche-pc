"""Une seule copie à la fois : la deuxième réveille la première."""
import sys
import threading
import uuid

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows seulement")


def test_la_deuxieme_copie_reveille_la_premiere():
    from recherche_pc.discret import CopieUnique
    nom = f"Local\\essai-{uuid.uuid4()}"
    un, reveil = CopieUnique(nom), threading.Event()
    deux = CopieUnique(nom)
    assert un.premiere and not deux.premiere
    un.ecouter(reveil.set)
    deux.appeler_l_autre()
    assert reveil.wait(3)
    deux.fermer()
