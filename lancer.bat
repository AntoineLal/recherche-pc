@echo off
rem Lance une passe de collecte avec le Python embarque du dossier (aucun chemin absolu).
cd /d "%~dp0"
python\python.exe -m recherche_pc run %*
