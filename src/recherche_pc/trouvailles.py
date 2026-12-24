"""Les dernières offres envoyées au NAS, gardées sur le PC pour les montrer dans l'appli."""
from __future__ import annotations

import json
import threading
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

GARDE = 1000
AFFICHE = 200
CHAMPS = ("source", "intitule", "entreprise", "lieu", "contrat", "url", "publie_le", "date_estimee")
_VERROU = threading.Lock()


def _replier(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texte) if not unicodedata.combining(c)).casefold()


class Trouvailles:
    def __init__(self, dossier: Path):
        self.chemin = Path(dossier) / "offres.jsonl"

    def ajouter(self, offres: list) -> None:
        le = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with _VERROU:
            self.chemin.parent.mkdir(parents=True, exist_ok=True)
            with self.chemin.open("a", encoding="utf-8") as f:
                f.writelines(json.dumps({"le": le, **{c: getattr(o, c) for c in CHAMPS}}, ensure_ascii=False) + "\n" for o in offres)

    def elaguer(self) -> None:
        with _VERROU:
            lignes = self._lignes()
            if len(lignes) > GARDE:
                self.chemin.write_text("\n".join(lignes[-GARDE:]) + "\n", encoding="utf-8")

    def lire(self, q: str = "", limite: int = AFFICHE) -> dict:
        """Les plus récentes d'abord. `q` : tous les mots doivent y être, sans tenir compte des accents."""
        mots, trouvees = _replier(q).split(), []
        with _VERROU:
            lignes = self._lignes()
        for brut in reversed(lignes):
            try:
                o = json.loads(brut)
            except ValueError:          # ligne coupée par un arrêt net
                continue
            texte = _replier(" ".join(str(o.get(c) or "") for c in ("intitule", "entreprise", "lieu", "contrat", "source")))
            if all(m in texte for m in mots):
                trouvees.append(o)
        return {"total": len(trouvees), "offres": trouvees[:limite]}

    def _lignes(self) -> list[str]:
        try:
            return self.chemin.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
