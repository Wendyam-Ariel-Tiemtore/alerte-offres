"""Lancement : python -m alerte [--essai] [--test-mail]."""
from __future__ import annotations

import argparse
import json
import logging
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import yaml

from . import courriel
from .etat import Etat
from .filtre import Criteres, evaluer
from .http import Client
from .sources import abg, csp, france_travail

RACINE = Path(__file__).resolve().parent.parent
log = logging.getLogger("alerte")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Alerte quotidienne d'offres d'emploi et de thèses.")
    p.add_argument("--essai", action="store_true", help="n'envoie rien et n'enregistre pas l'état ; affiche le détail")
    p.add_argument("--test-mail", action="store_true", help="envoie seulement un courriel de test")
    p.add_argument("--criteres", default=str(RACINE / "criteres.yaml"))
    p.add_argument("--etat", default=str(RACINE / "etat" / "etat.json"))
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s : %(message)s")
    jour = date.today()

    if args.test_mail:
        courriel.envoyer("Alerte offres : courriel de test",
                         "Si tu lis ce message, l'envoi fonctionne. L'alerte quotidienne est prête.")
        log.info("Courriel de test envoyé.")
        return 0

    conf = yaml.safe_load(Path(args.criteres).read_text(encoding="utf-8"))
    criteres = Criteres(conf)
    etat = Etat(Path(args.etat))
    client = Client()
    src = conf.get("sources", {})
    offres, bilan = [], {}

    if src.get("choisir_le_service_public", {}).get("actif"):
        o, s = csp.collecter(client, src["choisir_le_service_public"], etat.deja_vu)
        offres += o
        bilan["Choisir le service public"] = s
    if src.get("france_travail", {}).get("actif"):
        o, s = france_travail.collecter(client, src["france_travail"], etat.deja_vu)
        offres += o
        bilan["France Travail"] = s
    if src.get("abg", {}).get("actif"):
        o, s = abg.collecter(client, src["abg"], etat.donnees, etat.deja_vu)
        offres += o
        bilan["ABG"] = s

    gardees, raisons = [], Counter()
    for o in offres:
        garde, raison = evaluer(o, criteres)
        raisons[raison] += 1
        if garde:
            gardees.append(o)
        if args.essai:
            print(f"[{'GARDÉE' if garde else 'écartée'}] {o.source} | {o.titre[:90]} | {raison} | début {o.debut.libelle if o.debut else '-'} | {o.url}")
        else:
            etat.marquer(o.cle, jour)

    ordre = {"these": 0, "public": 1, "autres": 2}
    gardees.sort(key=lambda o: (ordre.get(o.categorie, 9), o.debut.periode.debut if o.debut and o.debut.periode else date.max))
    log.info("Bilan des sources : %s", json.dumps(bilan, ensure_ascii=False, default=str))
    log.info("Décisions : %s", dict(raisons))
    log.info("%d offre(s) retenue(s) sur %d nouvelle(s).", len(gardees), len(offres))

    fenetre = f"du {criteres.debut_min.strftime('%d/%m/%Y')} au {criteres.debut_max.strftime('%d/%m/%Y')}"
    if args.essai:
        sujet, texte, _ = courriel.composer(gardees, jour, fenetre)
        print("\n" + texte)
        return 0
    if gardees:
        sujet, texte, corps = courriel.composer(gardees, jour, fenetre)
        courriel.envoyer(sujet, texte, corps)
        log.info("Courriel envoyé : %s", sujet)
    etat.enregistrer(jour)
    erreurs = sum(int(s.get("erreurs", 0)) for s in bilan.values())
    if erreurs and not offres:
        log.error("Aucune offre lue et %d erreur(s) : une source a peut-être changé de format.", erreurs)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
