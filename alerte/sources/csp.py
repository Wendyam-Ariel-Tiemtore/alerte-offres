"""Choisir le service public (fonctions publiques d'État, territoriale et hospitalière ; CNRS, INRAE…)."""
from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

from bs4 import BeautifulSoup

from ..dates import lire_date_fr
from ..modele import Offre

BASE = "https://choisirleservicepublic.gouv.fr"
NOM = "Choisir le service public"
log = logging.getLogger(__name__)


def url_recherche(mot_cle: str, page: int) -> str:
    url = f"{BASE}/nos-offres/filtres/mot-cles/{quote(mot_cle, safe='')}/date-de-publication/7_derniers_jours/"
    return url + (f"page/{page}/" if page > 1 else "")


def lire_liste(html: str) -> list[dict]:
    """Cartes d'une page de résultats : url, titre, date de mise en ligne."""
    soup = BeautifulSoup(html, "html.parser")
    cartes = []
    for a in soup.select("h3 a[href*='/offre-emploi/']"):
        carte = a.find_parent(class_="fr-card__content") or a.parent
        texte = carte.get_text(" ", strip=True) if carte else ""
        m = re.search(r"En ligne depuis le (.+?\d{4})", texte)
        cartes.append({
            "url": a["href"].split("?")[0],
            "titre": a.get_text(" ", strip=True),
            "publication": lire_date_fr(m.group(1)) if m else None,
        })
    return cartes


def _valeur(lignes: list[str], etiquette: str) -> str:
    """Valeur qui suit une étiquette, sur la même ligne ou la suivante."""
    for i, l in enumerate(lignes):
        if l.startswith(etiquette):
            reste = l[len(etiquette):].strip(" :")
            if reste:
                return reste
            for suite in lignes[i + 1:i + 3]:
                if suite.strip(" :"):
                    return suite.strip(" :")
    return ""


def lire_offre(html: str, url: str, carte: dict | None = None) -> Offre:
    soup = BeautifulSoup(html, "html.parser")
    main = soup.find("main") or soup
    for bloc in main.find_all(["script", "style", "svg"]):
        bloc.decompose()
    texte = main.get_text("\n")
    texte = texte.split("Des offres d'emplois recommandées")[0]
    texte = texte.split("Des offres d’emplois recommandées")[0]
    lignes = [re.sub(r"\s+", " ", l).strip() for l in texte.split("\n")]
    lignes = [l for l in lignes if l]
    texte_propre = "\n".join(lignes)

    h1 = main.find("h1")
    titre = h1.get_text(" ", strip=True) if h1 else (carte or {}).get("titre", "")
    reference = main.get("data-reference") if hasattr(main, "get") else None
    if not reference:
        reference = _valeur(lignes, "Référence") or url.rstrip("/").rsplit("/", 1)[-1]
    m = re.search(r"Date limite de candidature\s*:\s*(\d{2}/\d{2}/\d{4})", texte_propre)
    nature = _valeur(lignes, "Nature de l’emploi") or _valeur(lignes, "Nature de l'emploi")
    contrat = _valeur(lignes, "Nature du contrat")
    titre_n = titre.lower()
    categorie = "these" if re.search(r"doctorant|these|thèse|phd", titre_n) else "public"
    offre = Offre(
        source=NOM, ident=reference, url=url, titre=titre, categorie=categorie,
        employeur=_valeur(lignes, "Employeur"), lieu=_valeur(lignes, "Localisation"),
        contrat="" if contrat == "Non renseigné" else contrat,
        date_publication=(carte or {}).get("publication"),
        date_limite=m.group(1) if m else "", texte=texte_propre, nature_emploi=nature,
    )
    return offre


def collecter(client, conf: dict, deja_vu) -> tuple[list[Offre], dict]:
    stats = {"pages": 0, "annonces": 0, "nouvelles": 0, "erreurs": 0}
    cartes: dict[str, dict] = {}
    for mot in conf.get("mots_cles", []):
        for page in range(1, int(conf.get("pages_max", 5)) + 1):
            try:
                r = client.get(url_recherche(mot, page))
                stats["pages"] += 1
                if r.status_code == 404:
                    break
                r.raise_for_status()
            except Exception as e:  # noqa: BLE001
                log.warning("CSP liste %s p%s : %s", mot, page, e)
                stats["erreurs"] += 1
                break
            trouvees = lire_liste(r.text)
            if not trouvees:
                break
            for c in trouvees:
                cartes.setdefault(c["url"], c)
            if len(trouvees) < 20:
                break
    stats["annonces"] = len(cartes)
    a_lire = [c for u, c in cartes.items() if not deja_vu(f"{NOM}:{u}")]
    stats["nouvelles"] = len(a_lire)

    def lire(c):
        try:
            r = client.get(c["url"])
            r.raise_for_status()
            o = lire_offre(r.text, c["url"], c)
            o.ident = c["url"]  # clé stable pour le dédoublonnage
            return o
        except Exception as e:  # noqa: BLE001
            log.warning("CSP offre %s : %s", c["url"], e)
            stats["erreurs"] += 1
            return None

    with ThreadPoolExecutor(max_workers=3) as ex:
        offres = [o for o in ex.map(lire, a_lire) if o]
    return offres, stats
