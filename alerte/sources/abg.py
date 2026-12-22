"""ABG (emploi.abg.asso.fr) : sujets de thèse proposés par les laboratoires, emplois de recherche.

Les annonces ont des numéros croissants : on lit chaque numéro après le dernier vu,
jusqu'à une longue suite de numéros vides (annonces supprimées ou pas encore créées).
"""
from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor

from bs4 import BeautifulSoup

from ..dates import lire_date_fr
from ..modele import Offre

BASE = "https://emploi.abg.asso.fr/fr/candidatOffres/show/id_offre/"
NOM = "ABG"
log = logging.getLogger(__name__)

PAYS_ETRANGERS = re.compile(
    r"\b(canada|quebec|belgique|belgium|suisse|switzerland|luxembourg|allemagne|germany|royaume[- ]uni|"
    r"united kingdom|uk|espagne|spain|italie|italy|pays[- ]bas|netherlands|portugal|irlande|ireland|"
    r"suede|sweden|norvege|norway|danemark|denmark|finlande|finland|autriche|austria|etats[- ]unis|"
    r"usa|united states|chine|china|japon|japan|australie|australia|singapour|singapore|maroc|morocco|"
    r"tunisie|algerie|senegal|liban|monaco|israel|inde|india|bresil|brazil)\b",
    re.I,
)


def _paires(soup) -> dict[str, str]:
    """Étiquette → valeur des blocs « item » (Lieu de travail, Champs scientifiques…)."""
    paires = {}
    for item in soup.select(".item"):
        etiquette = item.find(["label", "h3"])
        valeur = item.find(class_="text")
        if etiquette and valeur:
            cle = re.sub(r"\s+", " ", etiquette.get_text(" ", strip=True)).strip(" :\u00a0")
            paires.setdefault(cle, re.sub(r"\s+", " ", valeur.get_text(" ", strip=True)))
    return paires


def lire_offre(html: str, numero: int) -> Offre | None:
    soup = BeautifulSoup(html, "html.parser")
    article = soup.find("article")
    if not article:
        return None
    h1 = article.find("h1")
    titre = h1.get_text(" ", strip=True) if h1 else ""
    entete = [re.sub(r"\s+", " ", td.get_text(" ", strip=True)) for td in article.select("table.tab_offre_infos td")]
    entete_txt = " | ".join(entete)
    if "Sujet de Thèse" in entete_txt:
        categorie, type_offre = "these", "Sujet de thèse"
    elif re.search(r"\bEmploi\b", entete_txt):
        categorie, type_offre = "autres", "Emploi"
    else:
        return None  # stages et autres : ignorés
    publication = next((lire_date_fr(x) for x in entete if lire_date_fr(x)), None)
    contrat = next((x for x in entete if re.search(r"\b(CDI|CDD|contrat|Financement|financement)\b", x)), "")
    societe = article.select_one(".societe")
    paires = _paires(article)
    texte = re.sub(r"[ \t]+", " ", article.get_text("\n"))
    texte = "\n".join(l.strip() for l in texte.split("\n") if l.strip())
    mots = " ".join(v for k, v in paires.items() if re.search(r"Champ|Mots|Intitulé du doctorat", k))
    # Étiquette ajoutée d'office à toutes les thèses du CEA : elle ne dit rien du sujet.
    mots = re.sub(r"Data intelligence dont Intelligence Artificielle", " ", mots, flags=re.I)
    lieu = paires.get("Lieu de travail", "")
    pays_these = ""
    m = re.search(r"Pays d'obtention du doctorat\s*\n\s*(.+)", texte)
    if m:
        pays_these = m.group(1).strip()
    m = re.search(r"Prise de fonction\s*:?\s*\n?\s*(\d{2}/\d{2}/\d{4})", texte)
    if m:  # date structurée : on la met en tête pour la lecture des dates
        texte = f"Prise de fonction : {m.group(1)}\n" + texte
    o = Offre(
        source=NOM, ident=str(numero), url=f"{BASE}{numero}", titre=titre, categorie=categorie,
        employeur=societe.get_text(" ", strip=True) if societe else "", lieu=lieu,
        contrat=f"{type_offre} · {contrat}".strip(" ·"), date_publication=publication,
        date_limite=paires.get("Date limite de candidature", ""), texte=texte, mots=mots,
    )
    if (pays_these and pays_these.lower() != "france") or PAYS_ETRANGERS.search(lieu):
        o.remarques.append("hors de France")
    return o


def collecter(client, conf: dict, etat: dict, deja_vu) -> tuple[list[Offre], dict]:
    stats = {"numeros_lus": 0, "annonces": 0, "nouvelles": 0, "erreurs": 0}
    dernier = int(etat.get("abg_dernier_id") or conf.get("id_depart", 140900))
    arret = int(conf.get("arret_apres_absences", 60))
    offres: list[Offre] = []
    absences, numero, plus_haut = 0, dernier + 1, dernier

    def lire(n):
        try:
            r = client.get(f"{BASE}{n}", allow_redirects=True)
            if r.status_code == 404 or "forward404" in r.url:
                return n, None, False
            r.raise_for_status()
            return n, lire_offre(r.text, n), True
        except Exception as e:  # noqa: BLE001
            log.warning("ABG %s : %s", n, e)
            stats["erreurs"] += 1
            return n, None, False

    with ThreadPoolExecutor(max_workers=3) as ex:
        while absences < arret and stats["numeros_lus"] < 3000:
            lot = list(range(numero, numero + 15))
            for n, offre, existe in ex.map(lire, lot):
                stats["numeros_lus"] += 1
                if existe:
                    absences = 0
                    plus_haut = max(plus_haut, n)
                    stats["annonces"] += 1
                    if offre and not deja_vu(offre.cle):
                        offres.append(offre)
                else:
                    absences += 1
            numero += len(lot)
    etat["abg_dernier_id"] = plus_haut
    stats["nouvelles"] = len(offres)
    stats["dernier_numero"] = plus_haut
    return offres, stats
