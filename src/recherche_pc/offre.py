"""Une offre telle que le PC la dépose. Les noms de champs reprennent ceux du NAS (emploi.domaine.offre.Offre)."""
from __future__ import annotations

from dataclasses import dataclass, field, replace

SEUIL_DESCRIPTION_PARTIELLE = 200  # caractères : choix du plan

# Champs obligatoires du design (5.5 bis), en plus de la date et du lieu traités à part.
_OBLIGATOIRES = ("source", "source_id", "url", "intitule", "entreprise", "description")


@dataclass
class Offre:
    source: str
    source_id: str
    intitule: str
    entreprise: str
    description: str
    url: str
    lieu: str = ""
    code_postal: str = ""
    lat: float | None = None
    lon: float | None = None
    contrat: str = ""
    publie_le: str = ""  # ISO 8601 ; une date de première vue est marquée date_estimee
    rome_code: str = ""
    experience: str = ""
    salaire_min: float | None = None
    competences: list[str] = field(default_factory=list)
    description_partielle: bool = False
    date_estimee: bool = False


def valider(o: Offre) -> list[str]:
    erreurs = [f"{c} manquant" for c in _OBLIGATOIRES if not str(getattr(o, c) or "").strip()]
    if not o.lieu.strip():
        erreurs.append("lieu manquant (ou « télétravail »)")
    if not o.publie_le.strip():
        erreurs.append("date de publication manquante")
    if o.url and not o.url.strip().lower().startswith(("http://", "https://")):
        erreurs.append("url invalide (http ou https attendu)")
    return erreurs


def completer_drapeaux(o: Offre) -> Offre:
    return replace(o, description_partielle=len(o.description.strip()) < SEUIL_DESCRIPTION_PARTIELLE)


def cle_identite(o: Offre) -> str:
    return f"{o.source}:{o.source_id}"


# L'empreinte (doublons entre sites) n'est pas calculée ici : le NAS la calcule au dépôt,
# avec sa propre fonction (emploi.domaine.texte.empreinte), pour rester la source unique.
