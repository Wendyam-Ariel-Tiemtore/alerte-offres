"""Décide si une offre correspond aux critères."""
from __future__ import annotations

import re
from datetime import date

from .dates import evaluer_debut
from .modele import Offre
from .texte import Termes, normaliser

_RE_NATIONALITE = re.compile(
    r"nationalite francaise|ressortissant francais|secret de la defense|secret defense|confidentiel defense|"
    r"habilitation (?:au |de |a )?(?:niveau )?(?:secret|defense|confidentiel|securite)|"
    r"soumis a (?:une )?(?:procedure d )?habilitation"
)
_RE_PERMIS = re.compile(r"permis (?:de conduire|b|vl)(?![a-z0-9])")
_RE_OBLIGATION = re.compile(r"obligatoire|indispensable|exige|requis|imperatif|necessaire")
_RE_SOUHAIT = re.compile(r"souhait|apprecie|un plus|atout|serait bienvenu")
_RE_FONCTIONNAIRES = re.compile(r"uniquement aux (?:fonctionnaires|titulaires)")
_RE_NON_FINANCE = re.compile(
    r"non finance|sans financement|financement a rechercher|recherche de financement|self funded|unfunded|"
    r"en attente de financement|financement non acquis|candidat doit trouver"
)
_RE_CONTRAT_EXCLU = re.compile(r"stage|apprentissage|alternance|interim|saisonnier|vacation|benevol|independant|freelance")


class Criteres:
    def __init__(self, conf: dict):
        self.conf = conf
        self.debut_min: date = _date(conf["debut_min"])
        self.debut_max: date = _date(conf["debut_max"])
        self.postes_sans_date: date = _date(conf["postes_sans_date_a_partir_du"])
        self.titre_postes = Termes(conf.get("mots_titre_postes"))
        self.titre_a_confirmer = Termes(conf.get("mots_titre_a_confirmer"))
        self.confirmation = Termes(conf.get("mots_confirmation"))
        self.theses = Termes(conf.get("mots_theses"))
        self.exclure_theses = Termes(conf.get("exclure_theses"))
        self.confirmations_min = int(conf.get("confirmations_min", 1))
        self.exclure_titre = Termes(conf.get("exclure_titre"))
        self.excl_permis = bool(conf.get("exclure_permis_obligatoire", True))
        self.excl_nat = bool(conf.get("exclure_nationalite_francaise", True))
        self.excl_fonct = bool(conf.get("exclure_fonctionnaires_seulement", True))


def _date(v) -> date:
    return v if isinstance(v, date) else date.fromisoformat(str(v))


def permis_obligatoire(texte_normalise: str) -> bool:
    for m in _RE_PERMIS.finditer(texte_normalise):
        voisinage = texte_normalise[max(0, m.start() - 40):m.end() + 50]
        if _RE_OBLIGATION.search(voisinage) and not _RE_SOUHAIT.search(voisinage):
            return True
    return False


def evaluer(offre: Offre, c: Criteres) -> tuple[bool, str]:
    """Renvoie (gardée, raison)."""
    titre = normaliser(offre.titre)
    texte = normaliser(offre.texte)

    # « apprentissage automatique » n'est pas un contrat d'apprentissage.
    titre_excl = re.sub(r"apprentissage (?:automatique|statistique|profond|machine|par renforcement|"
                        r"supervise|non supervise|federe)", "ml", titre)
    exclu = c.exclure_titre.premier(titre_excl)
    if exclu:
        return False, f"intitulé exclu ({exclu})"
    if "hors de France" in offre.remarques:
        return False, "hors de France"

    if offre.categorie == "these":
        loin = c.exclure_theses.premier(titre)
        if loin:
            return False, f"thèse hors profil ({loin})"
        mot = c.theses.premier(" ".join([titre, normaliser(offre.mots)]))
        if not mot:
            return False, "thèse hors thématique"
        if _RE_NON_FINANCE.search(texte):
            return False, "thèse sans financement"
    else:
        mot = c.titre_postes.premier(titre)
        if not mot:
            mot_large = c.titre_a_confirmer.premier(titre)
            if not (mot_large and len(c.confirmation.tous(texte)) >= c.confirmations_min):
                return False, "intitulé hors thématique"
        if offre.contrat and _RE_CONTRAT_EXCLU.search(normaliser(offre.contrat)):
            return False, f"contrat exclu ({offre.contrat})"

    if c.excl_nat and _RE_NATIONALITE.search(texte):
        return False, "nationalité française ou habilitation exigée"
    if c.excl_permis and (offre.permis_exige or permis_obligatoire(texte)):
        return False, "permis de conduire exigé"
    if c.excl_fonct and _RE_FONCTIONNAIRES.search(normaliser(offre.nature_emploi)):
        return False, "réservé aux fonctionnaires"

    offre.debut = evaluer_debut(offre.texte, c.debut_min, c.debut_max)
    if offre.debut.statut == "dans_fenetre":
        return True, "début dans la fenêtre"
    if offre.debut.statut == "hors_fenetre":
        return False, f"début hors fenêtre ({offre.debut.libelle})"
    if offre.categorie == "these":
        offre.remarques.append("date de début non écrite (thèse : rentrée probable)")
        return True, "thèse sans date"
    if offre.date_publication and offre.date_publication >= c.postes_sans_date:
        offre.remarques.append("date de début non écrite (publication récente)")
        return True, "poste récent sans date"
    return False, "date de début non écrite"
