from recherche_pc.ressources import valeur_plafond_cpu


def test_plafond_75_pour_cent_en_unites_windows():
    assert valeur_plafond_cpu(75) == 7500


def test_plafond_cpu_reel_sous_windows():
    import subprocess
    import sys

    import pytest

    if sys.platform != "win32":
        pytest.skip("Job Object : Windows seulement")
    code = ("from recherche_pc.ressources import PlafondCPU; "
            "PlafondCPU().attacher_processus_courant(); print('attache')")
    sortie = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                            env={**__import__("os").environ, "PYTHONPATH": "src"}, timeout=60)
    assert sortie.returncode == 0, sortie.stderr
    assert "attache" in sortie.stdout
