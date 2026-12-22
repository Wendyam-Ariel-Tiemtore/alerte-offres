from datetime import date

from alerte.dates import evaluer_debut, lire_date_fr, periodes_de_debut

A, B = date(2027, 9, 1), date(2027, 12, 31)


def statut(texte):
    return evaluer_debut(texte, A, B).statut


def test_vacant_a_partir_dans_fenetre():
    d = evaluer_debut("Statut du poste\nVacant à partir du 01/10/2027", A, B)
    assert d.statut == "dans_fenetre"
    assert d.libelle == "01/10/2027"


def test_vacant_hors_fenetre():
    assert statut("Statut du poste\nVacant à partir du 01/03/2027") == "hors_fenetre"


def test_date_limite_ignoree():
    assert statut("Date limite de candidature : 20/10/2027") == "inconnu"


def test_debut_et_limite():
    t = "Date de début : 01/10/2027 – Date limite de candidature : 15/05/2027"
    d = evaluer_debut(t, A, B)
    assert d.statut == "dans_fenetre" and d.libelle == "01/10/2027"


def test_mois_annee_avec_contexte():
    assert statut("Poste à pourvoir en septembre 2027.") == "dans_fenetre"
    assert statut("Prise de poste : novembre 2027") == "dans_fenetre"


def test_mois_annee_sans_contexte_ignore():
    assert statut("Le projet a été lancé en octobre 2027 par l'équipe.") == "inconnu"


def test_rentree_et_automne():
    assert statut("La thèse débutera à la rentrée universitaire 2027.") == "dans_fenetre"
    assert statut("PhD starting in fall 2027") == "dans_fenetre"
    assert statut("Contrat doctoral pour l'année universitaire 2027-2028") == "dans_fenetre"


def test_premier_jour_et_anglais():
    assert statut("Le contrat débute au 1er novembre 2027") == "dans_fenetre"
    assert statut("Expected start date: October 1, 2027") == "dans_fenetre"
    assert statut("Start date: 2027-10-01") == "dans_fenetre"


def test_jusqu_au_negatif():
    t = "CDD à pourvoir à partir de février jusqu'au 31 août 2027."
    assert statut(t) == "inconnu"


def test_debut_trop_tot():
    assert statut("Le projet de même que le soutien financier débutera à la session d'été 2027. Prise de fonction : 03/05/2027") == "hors_fenetre"


def test_lire_date_fr():
    assert lire_date_fr("En ligne depuis le 21 décembre 2026") == date(2026, 12, 21)
    assert lire_date_fr("22/12/2026") == date(2026, 12, 22)
    assert lire_date_fr("2026-12-21T14:02:11Z") == date(2026, 12, 21)
    assert lire_date_fr("rien") is None


def test_periodes_multiples():
    p = periodes_de_debut("Vacant à partir du 01/06/2027. Une prise de poste en octobre 2027 est possible.")
    assert len(p) == 2
