"""Mémoire des offres déjà vues (empreintes seulement, aucune donnée personnelle)."""
from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

DUREE_MEMOIRE = timedelta(days=150)


def empreinte(cle: str) -> str:
    return hashlib.sha256(cle.encode("utf-8")).hexdigest()[:20]


class Etat:
    def __init__(self, chemin: Path):
        self.chemin = chemin
        self.donnees = {"vus": {}, "abg_dernier_id": None}
        if chemin.exists():
            self.donnees.update(json.loads(chemin.read_text(encoding="utf-8")))

    def deja_vu(self, cle: str) -> bool:
        return empreinte(cle) in self.donnees["vus"]

    def marquer(self, cle: str, jour: date):
        self.donnees["vus"][empreinte(cle)] = jour.isoformat()

    def enregistrer(self, jour: date):
        limite = (jour - DUREE_MEMOIRE).isoformat()
        self.donnees["vus"] = {k: v for k, v in self.donnees["vus"].items() if v >= limite}
        self.donnees["dernier_passage"] = jour.isoformat()
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        self.chemin.write_text(json.dumps(self.donnees, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                               encoding="utf-8")
