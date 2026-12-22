"""Point d'entrée de l'exécutable. `--discret` démarre sans fenêtre, avec seulement l'icône près de l'horloge."""
import sys

from recherche_pc.appli import chemin_config, ouvrir_fenetre
from recherche_pc.discret import CopieUnique

if __name__ == "__main__":
    copie = CopieUnique()
    if not copie.premiere:
        if "--discret" not in sys.argv:
            copie.appeler_l_autre()
        sys.exit(0)
    sys.exit(ouvrir_fenetre(chemin_config(), discret="--discret" in sys.argv, copie=copie))
