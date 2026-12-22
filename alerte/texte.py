"""Normalisation du texte et recherche de mots-clés sans accents."""
from __future__ import annotations

import re
import unicodedata


def sans_accents(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c))


def normaliser(s: str) -> str:
    """Minuscules, sans accents, toute ponctuation remplacée par une espace."""
    s = sans_accents(s).lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return s.strip()


def normaliser_dates(s: str) -> str:
    """Minuscules sans accents, ponctuation conservée (pour lire les dates)."""
    s = sans_accents(s).lower()
    s = s.replace("\u2019", "'").replace("\u00a0", " ")
    return re.sub(r"\s+", " ", s)


def motif(terme: str) -> re.Pattern:
    """Mot cherché en début de mot ; mot entier s'il fait 4 lettres ou moins ou s'il finit par « ! »."""
    entier = terme.strip().endswith("!")
    t = normaliser(terme)
    if not t:
        raise ValueError("terme vide")
    corps = re.escape(t).replace(r"\ ", " ")
    if entier or len(t) <= 4:
        return re.compile(rf"(?<![a-z0-9]){corps}(?![a-z0-9])")
    return re.compile(rf"(?<![a-z0-9]){corps}")


class Termes:
    def __init__(self, termes):
        self.termes = [t for t in (termes or []) if str(t).strip()]
        self.motifs = [(t, motif(str(t))) for t in self.termes]

    def premier(self, texte_normalise: str) -> str | None:
        for t, m in self.motifs:
            if m.search(texte_normalise):
                return t
        return None

    def tous(self, texte_normalise: str) -> list[str]:
        return [t for t, m in self.motifs if m.search(texte_normalise)]

    def __bool__(self):
        return bool(self.motifs)
