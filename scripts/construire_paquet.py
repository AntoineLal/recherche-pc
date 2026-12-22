"""Construit l'archive portable recherche-pc.zip : Python embarqué, code, roues hors ligne, sans config ni données."""
from __future__ import annotations

import argparse
import re
import zipfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
EXCLUS = {"config.local.json", "rapports", "file", "donnees", ".git", "__pycache__", "profil-navigateur",
          ".pytest_cache", "tests", "scripts"}
FICHIERS_RACINE = ("config.exemple.json", "lancer.bat", "LISEZMOI.md", "requirements.txt")
CHEMIN_SRC_DANS_PTH = "..\\src"


def _exclu(fichier: Path, base: Path) -> bool:
    return any(p in EXCLUS or p.endswith(".egg-info") for p in fichier.relative_to(base).parts)


def construire(sortie: Path, python_embarque: Path, wheels: Path, racine: Path = RACINE) -> Path:
    sortie = Path(sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    src = racine / "src"
    with zipfile.ZipFile(sortie, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(src.rglob("*")):
            if f.is_file() and not _exclu(f, racine):
                z.write(f, Path("src") / f.relative_to(src))
        for nom in FICHIERS_RACINE:
            if (racine / nom).exists():
                z.write(racine / nom, nom)
        for f in sorted(Path(python_embarque).rglob("*")):
            if not f.is_file():
                continue
            nom = (Path("python") / f.relative_to(python_embarque)).as_posix()
            if f.name.endswith("._pth"):
                texte = f.read_text(encoding="utf-8")
                # « import site » active site-packages ; src est ajouté au chemin de recherche.
                texte = re.sub(r"^#\s*import site", "import site", texte, flags=re.MULTILINE)
                if CHEMIN_SRC_DANS_PTH not in texte:
                    texte = texte.rstrip() + "\n" + CHEMIN_SRC_DANS_PTH + "\n"
                z.writestr(nom, texte)
            else:
                z.write(f, nom)
        # Les roues sont décompressées dans site-packages : aucun pip ni installation nécessaire.
        for roue in sorted(Path(wheels).glob("*.whl")):
            with zipfile.ZipFile(roue) as w:
                for info in w.infolist():
                    if not info.is_dir():
                        z.writestr(f"python/Lib/site-packages/{info.filename}", w.read(info))
    return sortie


def main() -> int:
    parser = argparse.ArgumentParser(prog="construire_paquet")
    parser.add_argument("--sortie", type=Path, default=RACINE / "dist" / "recherche-pc.zip")
    parser.add_argument("--python", type=Path, required=True, help="dossier du Python embarqué décompressé")
    parser.add_argument("--wheels", type=Path, required=True, help="dossier des roues téléchargées")
    args = parser.parse_args()
    print(construire(args.sortie, args.python, args.wheels))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
