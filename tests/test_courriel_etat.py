from datetime import date

from alerte.courriel import composer
from alerte.dates import evaluer_debut
from alerte.etat import Etat
from alerte.modele import Offre


def test_composer_regroupe_par_rubrique():
    o1 = Offre("ABG", "1", "https://a/1", "Thèse en démographie", "these", employeur="Labo", lieu="Paris")
    o1.debut = evaluer_debut("rentrée 2027", date(2027, 9, 1), date(2027, 12, 31))
    o2 = Offre("France Travail", "2", "https://a/2", "Data analyst <H/F>", "autres", date_limite="01/08/2027")
    sujet, texte, corps = composer([o1, o2], date(2027, 6, 1), "du 01/09/2027 au 31/12/2027")
    assert sujet.startswith("Alerte offres : 2 nouvelles offres")
    assert "Thèses avec sujet" in texte and "Autres postes" in texte
    assert "&lt;H/F&gt;" in corps  # échappement HTML
    assert "09/2027 – 10/2027" in texte


def test_etat_memoire(tmp_path):
    e = Etat(tmp_path / "etat.json")
    assert not e.deja_vu("ABG:1")
    e.marquer("ABG:1", date(2027, 1, 1))
    e.marquer("ABG:2", date(2026, 1, 1))
    e.donnees["abg_dernier_id"] = 141318
    e.enregistrer(date(2027, 1, 2))
    e2 = Etat(tmp_path / "etat.json")
    assert e2.deja_vu("ABG:1")
    assert not e2.deja_vu("ABG:2")  # oubliée après 150 jours
    assert e2.donnees["abg_dernier_id"] == 141318
    assert "ABG:1" not in (tmp_path / "etat.json").read_text()


def test_verifier_identifiants():
    from alerte.courriel import verifier_identifiants
    assert verifier_identifiants("prenom.nom@gmail.com", "abcdefghijklmnop") == []
    assert len(verifier_identifiants("prenom nom", "abc")) == 2


def test_envoi_resend(monkeypatch):
    import alerte.courriel as c
    appels = {}

    class Rep:
        status_code = 200
        text = "{}"

        def json(self):
            return {"id": "abc"}

    def faux_post(url, json, timeout, headers):
        appels.update(url=url, json=json, headers=headers)
        return Rep()

    monkeypatch.setattr(c.requests, "post", faux_post)
    monkeypatch.setenv("RESEND_API_KEY", "re_test")
    monkeypatch.setenv("SMTP_USER", "moi@gmail.com")
    monkeypatch.delenv("MAIL_TO", raising=False)
    c.envoyer("Sujet", "Texte", "<p>Texte</p>")
    assert appels["url"] == "https://api.resend.com/emails"
    assert appels["json"]["to"] == ["moi@gmail.com"]
    assert appels["json"]["from"].endswith("<onboarding@resend.dev>")
    assert appels["headers"]["Authorization"] == "Bearer re_test"
