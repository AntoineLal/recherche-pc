"""File locale hors ligne : les lots qui n'ont pas pu partir vers le NAS attendent ici."""
from __future__ import annotations

import json
import os
import uuid
from dataclasses import asdict
from pathlib import Path

from recherche_pc.offre import Offre


class FileLocale:
    def __init__(self, dossier: Path):
        self.dossier = Path(dossier)
        self.dossier.mkdir(parents=True, exist_ok=True)

    def ajouter(self, lot: list[Offre]) -> Path:
        numero = max((int(p.name.split("-")[0]) for p in self.lots()), default=0) + 1
        chemin = self.dossier / f"{numero:08d}-{uuid.uuid4().hex[:6]}.json"
        tmp = chemin.with_suffix(".tmp")
        tmp.write_text(json.dumps([asdict(o) for o in lot], ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, chemin)
        return chemin

    def lots(self) -> list[Path]:
        return sorted(self.dossier.glob("*.json"))

    def offres(self) -> int:
        """Nombre d'offres qui attendent le NAS."""
        return sum(len(self.lire(p)) for p in self.lots() if p.exists())

    def lire(self, chemin: Path) -> list[Offre]:
        return [Offre(**d) for d in json.loads(Path(chemin).read_text(encoding="utf-8"))]

    def retirer(self, chemin: Path) -> None:
        Path(chemin).unlink(missing_ok=True)
