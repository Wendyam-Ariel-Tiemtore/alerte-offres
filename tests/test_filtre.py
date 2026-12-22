from datetime import date
from pathlib import Path

import yaml

from alerte.filtre import Criteres, evaluer, permis_obligatoire
from alerte.modele import Offre
from alerte.texte import normaliser

CONF = yaml.safe_load((Path(__file__).resolve().parent.parent / "criteres.yaml").read_text(encoding="utf-8"))
C = Criteres(CONF)


def offre(titre, texte="", categorie="public", **kw):
    return Offre(source="test", ident=titre, url="https://exemple.fr", titre=titre, categorie=categorie,
                 texte=texte or titre, **kw)


def test_poste_data_dans_fenetre():
    ok, raison = evaluer(offre("Data scientist H/F", "Vacant à partir du 01/10/2027"), C)
    assert ok, raison


def test_poste_hors_fenetre():
    ok, raison = evaluer(offre("Data scientist H/F", "Vacant à partir du 01/03/2027"), C)
    assert not ok and "hors fenêtre" in raison


def test_intitule_hors_theme():
    ok, raison = evaluer(offre("Agent d'accueil", "Vacant à partir du 01/10/2027"), C)
    assert not ok and "hors thématique" in raison


def test_charge_etudes_confirme_par_le_texte():
    ok, _ = evaluer(offre("Chargé(e) d'études", "Analyse de données d'enquête sous R. Prise de poste : octobre 2027"), C)
    assert ok
    ok, raison = evaluer(offre("Chargé(e) d'études", "Accueil du public et conseil juridique. Prise de poste : octobre 2027"), C)
    assert not ok


def test_exclusions_titre():
    for t in ["Stage data scientist", "Alternance data analyst", "Data scientist senior", "Post-doc en statistique",
              "Data Scientist confirmé(e)"]:
        ok, raison = evaluer(offre(t, "Prise de poste : octobre 2027"), C)
        assert not ok and "intitulé exclu" in raison, t


def test_apprentissage_automatique_pas_exclu():
    ok, raison = evaluer(offre("Ingénieur en apprentissage automatique et statistique", "Prise de poste : octobre 2027"), C)
    assert ok, raison


def test_sig_mot_entier():
    ok, raison = evaluer(offre("Signalétique et design", "Prise de poste : octobre 2027"), C)
    assert not ok
    ok, _ = evaluer(offre("Technicien SIG", "Prise de poste : octobre 2027"), C)
    assert ok


def test_permis_et_nationalite():
    assert permis_obligatoire(normaliser("Permis B valide indispensable"))
    assert not permis_obligatoire(normaliser("Le permis B serait un plus"))
    ok, raison = evaluer(offre("Data analyst", "Permis B obligatoire. Prise de poste : octobre 2027"), C)
    assert not ok and "permis" in raison
    ok, raison = evaluer(offre("Data analyst", "Poste ouvert aux personnes de nationalité française. Prise de poste : octobre 2027"), C)
    assert not ok and "nationalité" in raison


def test_hdr_pas_confondue_avec_habilitation_defense():
    ok, raison = evaluer(offre("Thèse en statistique bayésienne",
                               "Directeur titulaire de l'habilitation à diriger des recherches.", categorie="these"), C)
    assert ok, raison


def test_fonctionnaires_seulement():
    ok, raison = evaluer(offre("Statisticien", "Vacant à partir du 01/10/2027",
                               nature_emploi="Emploi ouvert uniquement aux fonctionnaires"), C)
    assert not ok and "fonctionnaires" in raison


def test_these_sans_date_gardee_et_non_financee_exclue():
    ok, raison = evaluer(offre("Modèles de survie pour la démographie", "Sujet proposé par le laboratoire.",
                               categorie="these"), C)
    assert ok and raison == "thèse sans date"
    ok, raison = evaluer(offre("Modèles de survie pour la démographie", "Financement à rechercher par le candidat.",
                               categorie="these"), C)
    assert not ok


def test_these_hors_theme():
    ok, raison = evaluer(offre("Synthèse de polymères supramoléculaires", "", categorie="these", mots="Chimie"), C)
    assert not ok


def test_poste_sans_date_selon_publication():
    ok, _ = evaluer(offre("Data analyst", "Poste à pourvoir dès que possible", date_publication=date(2027, 7, 1)), C)
    assert ok
    ok, raison = evaluer(offre("Data analyst", "Poste à pourvoir dès que possible", date_publication=date(2027, 1, 5)), C)
    assert not ok and "non écrite" in raison


def test_contrat_exclu():
    ok, raison = evaluer(offre("Data analyst", "Prise de poste : octobre 2027", contrat="Contrat d'apprentissage"), C)
    assert not ok and "contrat" in raison


def test_hors_de_france():
    o = offre("Thèse en statistique", categorie="these")
    o.remarques.append("hors de France")
    ok, raison = evaluer(o, C)
    assert not ok and raison == "hors de France"


def test_theses_hors_profil_exclues():
    for t in ["Statistical physics of wet active systems", "Transfert d'objets humain–robot humanoïde",
              "Co-optimisation des budgets de représentation dans les modèles vision-langage"]:
        ok, raison = evaluer(offre(t, "Début : 01/10/2027", categorie="these",
                                   mots="Science de la donnée (stockage, sécurité, mesure, analyse)"), C)
        assert not ok, (t, raison)


def test_these_climat_gardee():
    ok, raison = evaluer(offre("Extrêmes saisonniers humides et secs dans les moyennes latitudes",
                               "Début : 01/10/2027", categorie="these"), C)
    assert ok, raison


def test_intitule_donnees_retenu():
    ok, raison = evaluer(offre("Chargé de mission gouvernance des données", "Prise de poste : octobre 2027"), C)
    assert ok, raison


def test_confirmation_exige_deux_mots():
    ok, _ = evaluer(offre("Ingénieur d'études en analyses des sources historiques",
                          "Traitement de corpus et de données anciennes. Prise de poste : octobre 2027"), C)
    assert not ok


def test_mecanismes_physiques_pas_exclus():
    ok, raison = evaluer(offre("Extrêmes saisonniers humides et secs : mécanismes physiques et prévisibilité",
                               "Début : 01/10/2027", categorie="these"), C)
    assert ok, raison
