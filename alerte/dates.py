"""Lecture des dates de prise de poste écrites dans une annonce (français et anglais)."""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date

from .texte import normaliser_dates

MOIS = {
    "janvier": 1, "janv": 1, "january": 1, "jan": 1,
    "fevrier": 2, "fevr": 2, "fev": 2, "february": 2, "feb": 2,
    "mars": 3, "march": 3, "mar": 3,
    "avril": 4, "avr": 4, "april": 4, "apr": 4,
    "mai": 5, "may": 5,
    "juin": 6, "june": 6, "jun": 6,
    "juillet": 7, "juil": 7, "july": 7, "jul": 7,
    "aout": 8, "august": 8, "aug": 8,
    "septembre": 9, "sept": 9, "september": 9, "sep": 9,
    "octobre": 10, "october": 10, "oct": 10,
    "novembre": 11, "november": 11, "nov": 11,
    "decembre": 12, "december": 12, "dec": 12,
}
_MOIS_RE = "|".join(sorted(MOIS, key=len, reverse=True))

# Mots qui annoncent une date de début.
_DEBUT = [
    "vacant a partir", "vacant au", "a partir du", "a partir de", "prise de fonction", "prise de poste",
    "date de debut", "debut du contrat", "debut de contrat", "debut de la these", "debut de these",
    "debut du projet", "debut prevu", "debut previsible", "debut souhaite", "debut :", "debut le", "debut en",
    "debut de mission", "demarrage", "date d'embauche", "date d embauche", "embauche prevue", "a pourvoir",
    "a compter du", "a compter de", "des le", "entree en fonction", "start date", "starting date",
    "starting", "start", "commence", "commencera", "debute", "debutera", "debuter", "contract start", "from",
    "rentree", "date de prise",
]
# Mots qui annoncent une autre date (limite, fin, entretien…).
_AUTRE = [
    "limite", "cloture", "candidature", "candidater", "deadline", "avant le", "jusqu'au", "jusqu au",
    "au plus tard", "fin de contrat", "fin du contrat", "fin previsible", "date de fin", "end date",
    "expire", "publie", "publication", "en ligne depuis", "soutenance", "entretien", "audition",
    "resultats", "jury", "until", "before", "apply by", "closing", "mise a jour", "modifie",
    "fin :", "termine", "terminera", "jusqu'a", "jusqu a",
]
_FENETRE = 80


@dataclass(frozen=True)
class Periode:
    debut: date
    fin: date
    extrait: str

    def chevauche(self, a: date, b: date) -> bool:
        return self.debut <= b and self.fin >= a


def _dernier_jour(annee: int, mois: int) -> date:
    return date(annee, mois, calendar.monthrange(annee, mois)[1])


def _contexte(texte: str, pos: int) -> str:
    avant = texte[max(0, pos - _FENETRE):pos]
    # On s'arrête à la phrase ou à la ligne précédente.
    coupe = max(avant.rfind(". "), avant.rfind("\n"), avant.rfind(" ; "))
    return avant[coupe + 1:] if coupe >= 0 else avant


def _est_debut(contexte: str, defaut: bool) -> bool:
    """Le mot-clé le plus proche de la date décide."""
    meilleur_debut = max((contexte.rfind(k) for k in _DEBUT), default=-1)
    meilleur_autre = max((contexte.rfind(k) for k in _AUTRE), default=-1)
    if meilleur_debut < 0 and meilleur_autre < 0:
        return defaut
    return meilleur_debut > meilleur_autre


_RE_NUM = re.compile(r"(?<!\d)(\d{1,2})[/.\-](\d{1,2})[/.\-](20\d{2})(?!\d)")
_RE_ISO = re.compile(r"(?<!\d)(20\d{2})-(\d{2})-(\d{2})(?!\d)")
_RE_JOUR_MOIS = re.compile(rf"(?<![a-z0-9])(1er|\d{{1,2}})\s+({_MOIS_RE})\.?\s+(20\d{{2}})(?!\d)")
_RE_MOIS = re.compile(rf"(?<![a-z0-9])({_MOIS_RE})\.?\s+(20\d{{2}})(?!\d)")
_RE_MOIS_EN = re.compile(rf"(?<![a-z0-9])({_MOIS_RE})\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(20\d{{2}})(?!\d)")
_RE_SAISON = re.compile(
    r"(rentree(?: universitaire| scolaire)?|automne|fall|autumn|annee universitaire)\s+(20\d{2})(?:\s*[-/]\s*(20\d{2}))?"
)


def periodes_de_debut(texte: str) -> list[Periode]:
    """Toutes les périodes de début repérées dans le texte."""
    t = normaliser_dates(texte)
    trouvees: list[Periode] = []
    occupe: list[tuple[int, int]] = []

    def libre(a: int, b: int) -> bool:
        return all(b <= x or a >= y for x, y in occupe)

    def ajouter(m, d1: date, d2: date, defaut: bool):
        if not libre(m.start(), m.end()):
            return
        occupe.append((m.start(), m.end()))
        if _est_debut(_contexte(t, m.start()), defaut):
            trouvees.append(Periode(d1, d2, t[max(0, m.start() - 40):m.end()].strip()))

    for m in _RE_SAISON.finditer(t):
        annee = int(m.group(2))
        ajouter(m, date(annee, 9, 1), date(annee, 10, 31), True)
    for m in _RE_ISO.finditer(t):
        try:
            d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            continue
        ajouter(m, d, d, False)
    for m in _RE_NUM.finditer(t):
        try:
            d = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            continue
        ajouter(m, d, d, False)
    for m in _RE_JOUR_MOIS.finditer(t):
        jour = 1 if m.group(1) == "1er" else int(m.group(1))
        try:
            d = date(int(m.group(3)), MOIS[m.group(2)], jour)
        except ValueError:
            continue
        ajouter(m, d, d, False)
    for m in _RE_MOIS_EN.finditer(t):
        try:
            d = date(int(m.group(3)), MOIS[m.group(1)], int(m.group(2)))
        except ValueError:
            continue
        ajouter(m, d, d, False)
    for m in _RE_MOIS.finditer(t):
        annee, mois = int(m.group(2)), MOIS[m.group(1)]
        ajouter(m, date(annee, mois, 1), _dernier_jour(annee, mois), False)
    return trouvees


@dataclass
class Debut:
    statut: str              # "dans_fenetre", "hors_fenetre" ou "inconnu"
    periode: Periode | None

    @property
    def libelle(self) -> str:
        if not self.periode:
            return "non précisée"
        p = self.periode
        if p.debut == p.fin:
            return p.debut.strftime("%d/%m/%Y")
        if p.debut.month == p.fin.month:
            return p.debut.strftime("%m/%Y")
        return f"{p.debut.strftime('%m/%Y')} – {p.fin.strftime('%m/%Y')}"


def evaluer_debut(texte: str, debut_min: date, debut_max: date) -> Debut:
    periodes = periodes_de_debut(texte)
    dedans = [p for p in periodes if p.chevauche(debut_min, debut_max)]
    if dedans:
        return Debut("dans_fenetre", min(dedans, key=lambda p: p.debut))
    if periodes:
        return Debut("hors_fenetre", min(periodes, key=lambda p: p.debut))
    return Debut("inconnu", None)


def lire_date_fr(s: str) -> date | None:
    """« 21 décembre 2026 », « 21/12/2026 » ou « 2026-12-21… » → date."""
    t = normaliser_dates(s or "")
    m = _RE_ISO.search(t)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            pass
    m = _RE_NUM.search(t)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            pass
    m = _RE_JOUR_MOIS.search(t)
    if m:
        jour = 1 if m.group(1) == "1er" else int(m.group(1))
        try:
            return date(int(m.group(3)), MOIS[m.group(2)], jour)
        except ValueError:
            pass
    return None
