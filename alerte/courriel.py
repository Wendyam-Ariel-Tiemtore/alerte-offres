"""Mise en forme et envoi du courriel (SMTP, par défaut Gmail avec un mot de passe d'application)."""
from __future__ import annotations

import html
import logging
import os
import re
import smtplib
import ssl
from datetime import date
from email.message import EmailMessage

import requests

from .modele import Offre

log = logging.getLogger(__name__)

RUBRIQUES = [
    ("these", "Thèses avec sujet et encadrement fournis"),
    ("public", "Postes du secteur public"),
    ("autres", "Autres postes (France Travail, sites partenaires, organismes de recherche)"),
]
MAX_OFFRES = 80


def _ligne_details(o: Offre) -> list[str]:
    d = []
    if o.employeur:
        d.append(o.employeur)
    if o.lieu:
        d.append(o.lieu)
    if o.contrat:
        d.append(o.contrat)
    return d


def _debut(o: Offre) -> str:
    return o.debut.libelle if o.debut else "non précisée"


def composer(offres: list[Offre], jour: date, fenetre: str = "") -> tuple[str, str, str]:
    n = len(offres)
    sujet = f"Alerte offres : {n} nouvelle{'s' if n > 1 else ''} offre{'s' if n > 1 else ''} ({jour.strftime('%d/%m/%Y')})"
    montrees = offres[:MAX_OFFRES]
    texte = [sujet, ""]
    h = [f"<div style='font-family:Arial,sans-serif;max-width:760px'><h2 style='margin:0 0 4px'>{html.escape(sujet)}</h2>",
         f"<p style='color:#555;margin:0 0 16px'>Prise de poste recherchée : {html.escape(fenetre)}. "
         "Chaque offre n'est signalée qu'une fois.</p>"]
    for cat, titre_rubrique in RUBRIQUES:
        lot = [o for o in montrees if o.categorie == cat]
        if not lot:
            continue
        texte += [f"== {titre_rubrique} ({len(lot)}) ==", ""]
        h.append(f"<h3 style='border-bottom:1px solid #ddd;padding-bottom:4px'>{html.escape(titre_rubrique)} ({len(lot)})</h3><ul style='padding-left:18px'>")
        for o in lot:
            details = " · ".join(_ligne_details(o))
            infos = [f"Début : {_debut(o)}"]
            if o.date_limite:
                infos.append(f"Date limite : {o.date_limite}")
            if o.experience:
                infos.append(o.experience)
            if o.salaire:
                infos.append(o.salaire)
            infos.append(o.source)
            remarques = "; ".join(o.remarques)
            texte += [f"- {o.titre}", f"  {details}", f"  {' | '.join(infos)}"]
            if remarques:
                texte.append(f"  ({remarques})")
            texte += [f"  {o.url}", ""]
            h.append(
                "<li style='margin-bottom:12px'>"
                f"<a href='{html.escape(o.url, quote=True)}' style='font-weight:bold;color:#1a4e8a'>{html.escape(o.titre)}</a><br>"
                f"<span>{html.escape(details)}</span><br>"
                f"<span style='color:#555'>{html.escape(' · '.join(infos))}</span>"
                + (f"<br><em style='color:#8a5a00'>{html.escape(remarques)}</em>" if remarques else "")
                + "</li>"
            )
        h.append("</ul>")
    if n > MAX_OFFRES:
        reste = f"… et {n - MAX_OFFRES} autres offres non affichées (critères à resserrer ?)."
        texte.append(reste)
        h.append(f"<p>{html.escape(reste)}</p>")
    h.append("<p style='color:#888;font-size:12px'>Critères modifiables dans criteres.yaml du dépôt alerte-offres.</p></div>")
    return sujet, "\n".join(texte), "".join(h)


def verifier_identifiants(utilisateur: str, mot_de_passe: str) -> list[str]:
    """Contrôles de forme, sans jamais afficher les valeurs."""
    problemes = []
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", utilisateur, flags=re.I):
        problemes.append(f"SMTP_USER ne ressemble pas à une adresse mail ({len(utilisateur)} caractères)")
    if not re.fullmatch(r"[a-z]{16}", mot_de_passe):
        problemes.append(
            f"SMTP_PASSWORD fait {len(mot_de_passe)} caractères une fois les espaces retirés ; "
            "un mot de passe d'application Google fait 16 lettres minuscules"
        )
    return problemes


def envoyer(sujet: str, texte: str, corps_html: str | None = None):
    """Envoi par l'API Resend si RESEND_API_KEY existe, sinon par SMTP (Gmail par défaut)."""
    cle_resend = (os.environ.get("RESEND_API_KEY") or "").strip()
    utilisateur = (os.environ.get("SMTP_USER") or "").strip()
    destinataire = (os.environ.get("MAIL_TO") or "").strip() or utilisateur
    if cle_resend:
        if not destinataire:
            raise RuntimeError("Ajoute le secret MAIL_TO : l'adresse de ton compte Resend.")
        envoyer_resend(cle_resend, destinataire, sujet, texte, corps_html)
        return
    mot_de_passe = re.sub(r"\s+", "", os.environ["SMTP_PASSWORD"])  # « abcd efgh ijkl mnop » → 16 lettres
    hote_defaut = not os.environ.get("SMTP_HOST")
    if hote_defaut:
        for p in verifier_identifiants(utilisateur, mot_de_passe):
            log.warning(p)
    hote = os.environ.get("SMTP_HOST") or "smtp.gmail.com"
    port = int(os.environ.get("SMTP_PORT") or 465)
    msg = EmailMessage()
    msg["Subject"] = sujet
    msg["From"] = utilisateur
    msg["To"] = destinataire
    msg.set_content(texte)
    if corps_html:
        msg.add_alternative(corps_html, subtype="html")
    with smtplib.SMTP_SSL(hote, port, context=ssl.create_default_context(), timeout=60) as s:
        s.login(utilisateur, mot_de_passe)
        s.send_message(msg)


def envoyer_resend(cle: str, destinataire: str, sujet: str, texte: str, corps_html: str | None):
    """API Resend : sans domaine vérifié, l'envoi part de onboarding@resend.dev vers l'adresse du compte."""
    expediteur = os.environ.get("RESEND_FROM") or "Alerte offres <onboarding@resend.dev>"
    donnees = {"from": expediteur, "to": [destinataire], "subject": sujet, "text": texte}
    if corps_html:
        donnees["html"] = corps_html
    r = requests.post("https://api.resend.com/emails", json=donnees, timeout=60,
                      headers={"Authorization": f"Bearer {cle}", "Content-Type": "application/json"})
    if r.status_code >= 300:
        raise RuntimeError(f"Resend a refusé l'envoi ({r.status_code}) : {r.text[:300]}")
    log.info("Courriel remis à Resend (%s).", r.json().get("id", "?"))
