"""Analyse des pages. Le HTML reprend la structure réelle relevée le 22/12/2026 (contenus abrégés)."""
from datetime import date

from alerte.sources import abg, csp, france_travail

CSP_LISTE = """
<div class="fr-card__content">
  <h3 class="fr-card__title">
    <a href="https://choisirleservicepublic.gouv.fr/offre-emploi/data-scientist-reference-2026-2507155/" class="is-same-domain" target="_blank">
      Data scientist aménagement, adaptation au changement climatique
    </a>
  </h3>
  <ul class="fr-card__desc">
    <li class="fr-icon-map-pin-2-line"><span class="sr-only">Localisation : </span> Seine Maritime <strong>(76)</strong></li>
    <li class="fr-icon-calendar-line"> En ligne depuis le 21 décembre 2026 </li>
  </ul>
</div>
"""

CSP_OFFRE = """
<html><body><main role="main" class="dsfr main-content-single-offer" data-reference="2026-2507155">
<h1 class="fr-mb-0">Data scientist aménagement, adaptation au changement climatique</h1>
<ul class="fr-grid-row">
 <li><span class="sr-only">Fonction publique : </span> <span>Fonction publique de l'État</span></li>
 <li><span class="sr-only">Employeur : </span> Centre d'Etudes et d'Expertise sur les Risques (CEREMA) <br>CEREMA - Direction territoriale Normandie-Centre</li>
 <li><span class="sr-only">Localisation : </span> Le Grand-Quevilly (76)</li>
</ul>
<p class="fr-text--sm"> Date limite de candidature : 20/01/2027 </p>
<dl><dt>Nature de l’emploi</dt><dd>Emploi ouvert uniquement aux contractuels</dd>
<dt>Nature du contrat</dt><dd>Non renseigné</dd></dl>
<h2>Vos missions en quelques mots</h2><p>Analyse statistique de séries temporelles sous R.</p>
<ul class="fr-accordions-group"><li><section><h3><button>Statut du poste</button></h3>
<div class="fr-collapse"><p>Vacant à partir du 01/03/2027</p></div></section></li></ul>
<h2>Des offres d'emplois recommandées pour vous</h2>
<p>Autre offre : Vacant à partir du 01/10/2027</p>
</main></body></html>
"""

ABG_THESE = """
<html><body><article class="contenu clearfix"><div class="offrePage">
<h1>Modèles bayésiens pour la démographie des petits domaines</h1>
<table class="tab_offre_infos"><tbody>
<tr><td><label>Réf</label> <strong>ABG-141400</strong></td><td>Sujet de Thèse</td></tr>
<tr><td>22/12/2026</td><td>Contrat doctoral</td></tr>
</tbody></table>
<div class="box"><div class="box_societe"><div class="societe">Université Exemple - Laboratoire X</div></div>
<div class="box_infosP">
 <div class="item"><label>Lieu de travail</label><div class="text infos">Paris - Île-de-France - France</div></div>
 <div class="item"><label>Champs scientifiques</label><div class="text infos">Mathématiques</div></div>
 <div class="item"><label>Mots clés</label><div class="text infos">statistique bayésienne, démographie</div></div>
</div></div>
<div class="desc"><p>Direction de thèse : Prof. Exemple.</p>
<p>Prise de fonction :</p><p>01/10/2027</p>
<p>Pays d'obtention du doctorat</p><p>France</p></div>
</div></article></body></html>
"""

ABG_STAGE = ABG_THESE.replace("Sujet de Thèse", "Stage master 2 / Ingénieur")
ABG_CANADA = ABG_THESE.replace("Paris - Île-de-France - France", "Laval - Canada").replace(
    "<p>France</p>", "<p>Canada</p>")


def test_csp_liste():
    cartes = csp.lire_liste(CSP_LISTE)
    assert len(cartes) == 1
    c = cartes[0]
    assert c["titre"].startswith("Data scientist aménagement")
    assert c["publication"] == date(2026, 12, 21)


def test_csp_offre_ignore_les_offres_recommandees():
    o = csp.lire_offre(CSP_OFFRE, "https://x/", {"publication": date(2026, 12, 21)})
    assert o.ident == "2026-2507155"
    assert o.employeur.startswith("Centre d'Etudes")
    assert o.lieu == "Le Grand-Quevilly (76)"
    assert o.date_limite == "20/01/2027"
    assert "contractuels" in o.nature_emploi
    assert o.contrat == ""
    assert "Vacant à partir du 01/03/2027" in o.texte
    assert "01/10/2027" not in o.texte  # offre recommandée coupée
    assert o.categorie == "public"


def test_csp_url_recherche():
    assert csp.url_recherche("chargé d'études", 2).endswith(
        "/mot-cles/charg%C3%A9%20d%27%C3%A9tudes/date-de-publication/7_derniers_jours/page/2/")


def test_abg_these():
    o = abg.lire_offre(ABG_THESE, 141400)
    assert o.categorie == "these"
    assert o.titre.startswith("Modèles bayésiens")
    assert o.employeur == "Université Exemple - Laboratoire X"
    assert o.lieu.endswith("France")
    assert "démographie" in o.mots
    assert o.date_publication == date(2026, 12, 22)
    assert o.texte.startswith("Prise de fonction : 01/10/2027")
    assert "hors de France" not in o.remarques


def test_abg_stage_ignore_et_etranger_signale():
    assert abg.lire_offre(ABG_STAGE, 1) is None
    o = abg.lire_offre(ABG_CANADA, 2)
    assert "hors de France" in o.remarques


def test_france_travail_resultat():
    res = {
        "id": "201ABCD", "intitule": "Data analyst (H/F)", "description": "Poste à pourvoir en septembre 2027.",
        "dateCreation": "2027-06-20T10:00:00.000Z", "lieuTravail": {"libelle": "69 - Lyon"},
        "entreprise": {"nom": "Exemple SA"}, "typeContrat": "CDI", "typeContratLibelle": "Contrat à durée indéterminée",
        "permis": [{"libelle": "B - Véhicule léger", "exigence": "S"}], "experienceLibelle": "Débutant accepté",
        "salaire": {"libelle": "Annuel de 38000 Euros"},
    }
    o = france_travail.lire_resultat(res)
    assert o.url.endswith("/detail/201ABCD")
    assert o.date_publication == date(2027, 6, 20)
    assert o.permis_exige is False
    res["permis"][0]["exigence"] = "E"
    res["origineOffre"] = {"urlOrigine": "https://partenaire.fr/offre/1"}
    o = france_travail.lire_resultat(res)
    assert o.permis_exige is True and o.url == "https://partenaire.fr/offre/1"
