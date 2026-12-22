# Alerte offres

Chaque matin, ce dépôt cherche les nouvelles offres qui correspondent aux critères de `criteres.yaml` et envoie un courriel s'il en trouve. Chaque offre n'est signalée qu'une fois.

## Ce qui est surveillé

| Source | Contenu | Accès |
|---|---|---|
| Choisir le service public | Postes des trois fonctions publiques, du CNRS, de l'INRAE, du Cerema…, contrats doctoraux publiés par les organismes | pages publiques, offres des 7 derniers jours |
| France Travail | Offres France Travail et des sites partenaires (CDI et CDD) | API officielle « Offres d'emploi v2 », gratuite, identifiants à créer |
| ABG | Sujets de thèse proposés par les laboratoires (sujet et encadrement fournis) et emplois de recherche | pages publiques, chaque nouvelle annonce |

Pour chaque offre, le script lit la date de prise de poste (« Vacant à partir du 01/10/2027 », « prise de poste en septembre 2027 », « rentrée 2027 »…) et ne garde que celles qui tombent dans la fenêtre choisie. Il écarte aussi les stages, alternances, post-docs, postes seniors, postes réservés aux fonctionnaires ou aux personnes de nationalité française, postes qui exigent le permis, et thèses sans financement.

LinkedIn, l'Apec, Welcome to the Jungle et Indeed ne sont pas couverts : ils n'offrent pas d'accès ouvert pour ce type d'outil (LinkedIn interdit la collecte automatique). Leurs propres alertes par courriel font ce travail.

## Mise en route (une seule fois)

1. **Mot de passe d'application Gmail.** Sur le compte Google qui enverra les courriels : la validation en deux étapes doit être active, puis aller sur https://myaccount.google.com/apppasswords, créer un mot de passe nommé « alerte-offres » et le copier (16 lettres).
2. **Secrets du dépôt.** Dans ce dépôt : Settings → Secrets and variables → Actions → New repository secret. Créer :
   - `SMTP_USER` : l'adresse Gmail qui envoie (ex. prenom.nom@gmail.com) ;
   - `SMTP_PASSWORD` : le mot de passe d'application ;
   - `MAIL_TO` (facultatif) : l'adresse qui reçoit, si elle est différente.
   **Si Google ne propose pas de mot de passe d'application**, passer par Resend (gratuit, 100 courriels par jour) : créer un compte sur https://resend.com avec l'adresse qui doit recevoir les alertes, puis API Keys → Create API Key (permission « Sending access »). Ajouter le secret `RESEND_API_KEY` et vérifier que `MAIL_TO` (ou à défaut `SMTP_USER`) est cette même adresse. Resend est alors utilisé à la place de Gmail ; l'expéditeur affiché est onboarding@resend.dev.
3. **France Travail (facultatif, recommandé).** Créer un compte sur https://francetravail.io, créer une application, l'abonner à l'API « Offres d'emploi v2 », puis ajouter deux secrets : `FT_CLIENT_ID` et `FT_CLIENT_SECRET`. Sans eux, cette source est simplement ignorée.
4. **Tester.** Onglet Actions → « Alerte offres » → Run workflow → mode `test-mail` : un courriel de test doit arriver. Puis mode `essai` : le journal affiche chaque offre lue, gardée ou écartée, avec la raison, sans rien envoyer.

Ensuite tout est automatique, chaque jour vers 6 h 23 (7 h 23 en été).

## Changer les critères

Modifier `criteres.yaml` directement sur GitHub (icône crayon) : dates de prise de poste, mots des intitulés, exclusions, mots-clés de recherche par site. Les explications sont dans le fichier.

## Fonctionnement

- `alerte/sources/` : lecture de chaque site.
- `alerte/dates.py` : repérage des dates de début dans le texte.
- `alerte/filtre.py` : décision gardée / écartée.
- `etat/etat.json` : empreintes des offres déjà vues (aucune donnée personnelle), mises à jour par le workflow.
- `python -m alerte --essai` en local : même chose sans envoi.
