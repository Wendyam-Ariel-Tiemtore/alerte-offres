"""Offre commune à toutes les sources."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .dates import Debut


@dataclass
class Offre:
    source: str                 # "Choisir le service public", "France Travail", "ABG"
    ident: str                  # identifiant unique dans la source
    url: str
    titre: str
    categorie: str              # "these", "public" ou "autres"
    employeur: str = ""
    lieu: str = ""
    contrat: str = ""
    date_publication: date | None = None
    date_limite: str = ""
    texte: str = ""             # texte complet de l'annonce
    mots: str = ""              # champs scientifiques, mots clés (thèses)
    nature_emploi: str = ""     # Choisir le service public : ouvert aux contractuels ?
    permis_exige: bool | None = None
    experience: str = ""
    salaire: str = ""
    debut: Debut | None = None
    remarques: list[str] = field(default_factory=list)

    @property
    def cle(self) -> str:
        return f"{self.source}:{self.ident}"
