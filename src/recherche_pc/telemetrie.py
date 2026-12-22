"""Télémétrie : état et journal vers le NAS. Ce qui n'a pas pu partir reste local et repart au prochain envoi."""
from __future__ import annotations

import json
from pathlib import Path

from recherche_pc.nas import NASInjoignable, NASRefus

VERSION = "2.2.0"
LOT = 200
TEXTE_MAX = 2000


class Telemetrie:
    def __init__(self, client, dossier: Path):
        self.client = client
        self.dossier = Path(dossier)
        self.journal = self.dossier / "journal.jsonl"
        self.marque = self.dossier / "envoi-journal.json"

    def pousser_etat(self, etat: dict) -> bool:
        passage = etat.get("passage") or {}
        corps = {
            "mode": etat.get("mode"),
            "version": VERSION,
            "ollama": etat.get("ollama"),
            "plafond_pct": 75,
            "passage_id": passage.get("id"),
            "source_courante": etat.get("source"),
            "url_courante": etat.get("url"),
            "sources": [{"id": k, **v} for k, v in (etat.get("sources") or {}).items()],
        }
        try:
            self.client.envoyer_etat(corps)
        except (NASInjoignable, NASRefus):
            return False
        return True

    def _marque_lue(self) -> int:
        if not self.marque.exists():
            return 0
        return int(json.loads(self.marque.read_text(encoding="utf-8")).get("ligne", 0))

    def _ecrire_marque(self, n: int) -> None:
        self.marque.write_text(json.dumps({"ligne": n}), encoding="utf-8")

    def pousser_journal(self) -> int:
        if not self.journal.exists():
            return 0
        lignes = [json.loads(x) for x in self.journal.read_text(encoding="utf-8").splitlines() if x.strip()]
        debut = self._marque_lue()
        if debut > len(lignes):
            debut = 0
        a_envoyer = lignes[debut:]
        envoyees = 0
        for i in range(0, len(a_envoyer), LOT):
            lot = [{"ts": e["ts"], "niveau": e["niveau"], "source": e.get("source"),
                    "texte": str(e["texte"])[:TEXTE_MAX]} for e in a_envoyer[i:i + LOT]]
            try:
                self.client.envoyer_evenements(lot)
            except NASInjoignable:
                break
            except NASRefus as err:
                if err.status not in (400, 413):
                    break  # clé refusée ou NAS en panne : on réessaiera plus tard
                # lot refusé par le NAS (données invalides) : on le passe pour ne pas bloquer le journal
            envoyees += len(lot)
            self._ecrire_marque(debut + envoyees)
        return envoyees
