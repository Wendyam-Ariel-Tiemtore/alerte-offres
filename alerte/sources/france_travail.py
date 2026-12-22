"""API officielle « Offres d'emploi v2 » de France Travail (offres France Travail et sites partenaires)."""
from __future__ import annotations

import logging
import os
from datetime import datetime

from ..modele import Offre

NOM = "France Travail"
JETON = "https://entreprise.francetravail.fr/connexion/oauth2/access_token"
RECHERCHE = "https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search"
log = logging.getLogger(__name__)


def jeton(client, ident: str, secret: str) -> str:
    r = client.post(
        JETON, params={"realm": "/partenaire"},
        data={"grant_type": "client_credentials", "client_id": ident, "client_secret": secret,
              "scope": "api_offresdemploiv2 o2dsoffre"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    r.raise_for_status()
    return r.json()["access_token"]


def lire_resultat(res: dict) -> Offre:
    ident = str(res.get("id", ""))
    origine = (res.get("origineOffre") or {})
    url = origine.get("urlOrigine") or f"https://candidat.francetravail.fr/offres/recherche/detail/{ident}"
    publication = None
    if res.get("dateCreation"):
        try:
            publication = datetime.fromisoformat(res["dateCreation"].replace("Z", "+00:00")).date()
        except ValueError:
            publication = None
    permis = res.get("permis") or []
    exige = any((p.get("exigence") == "E") for p in permis)
    lieu = (res.get("lieuTravail") or {}).get("libelle", "")
    entreprise = (res.get("entreprise") or {}).get("nom", "")
    texte = "\n".join(x for x in [res.get("intitule", ""), res.get("description", ""),
                                  (res.get("entreprise") or {}).get("description", "")] if x)
    return Offre(
        source=NOM, ident=ident, url=url, titre=res.get("intitule", ""), categorie="autres",
        employeur=entreprise, lieu=lieu,
        contrat=res.get("typeContratLibelle") or res.get("typeContrat", ""),
        date_publication=publication, texte=texte, permis_exige=exige,
        experience=res.get("experienceLibelle", ""),
        salaire=(res.get("salaire") or {}).get("libelle", ""),
    )


def collecter(client, conf: dict, deja_vu) -> tuple[list[Offre], dict]:
    stats = {"requetes": 0, "annonces": 0, "nouvelles": 0, "erreurs": 0}
    ident, secret = os.environ.get("FT_CLIENT_ID"), os.environ.get("FT_CLIENT_SECRET")
    if not (ident and secret):
        log.warning("France Travail ignoré : secrets FT_CLIENT_ID / FT_CLIENT_SECRET absents.")
        stats["ignore"] = "secrets absents"
        return [], stats
    try:
        tok = jeton(client, ident, secret)
    except Exception as e:  # noqa: BLE001
        log.error("France Travail : jeton refusé (%s)", e)
        stats["erreurs"] += 1
        return [], stats
    vus: dict[str, Offre] = {}
    for mot in conf.get("mots_cles", []):
        for debut in range(0, 450, 150):
            try:
                r = client.get(RECHERCHE, headers={"Authorization": f"Bearer {tok}", "Accept": "application/json"},
                               params={"motsCles": mot, "typeContrat": "CDI,CDD", "publieeDepuis": 7,
                                       "range": f"{debut}-{debut + 149}"})
                stats["requetes"] += 1
                if r.status_code == 204:
                    break
                r.raise_for_status()
            except Exception as e:  # noqa: BLE001
                log.warning("France Travail %s : %s", mot, e)
                stats["erreurs"] += 1
                break
            resultats = r.json().get("resultats", [])
            for res in resultats:
                o = lire_resultat(res)
                vus.setdefault(o.ident, o)
            if r.status_code != 206 or len(resultats) < 150:
                break
    stats["annonces"] = len(vus)
    nouvelles = [o for o in vus.values() if not deja_vu(o.cle)]
    stats["nouvelles"] = len(nouvelles)
    return nouvelles, stats
