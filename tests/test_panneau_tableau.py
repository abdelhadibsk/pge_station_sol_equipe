"""Widgets seuls, sans réseau : saisies de l'opérateur et tableau de bord.

EX-IHM-020, 030, 040, 050, 060, 090, 110, 120, 130, 140, 160.
"""

import math
import time
from datetime import timedelta

import pytest

from outils import DATE, hk
from ssd import style
from ssd.alertes import Alerte
from ssd.icd import CHAMPS_HK, Acteur, TypeCommande
from ssd.messages import DonneeInstrument
from ssd.panneau_commandes import PanneauCommandes
from ssd.surveillance import EtatSousSysteme
from ssd.tableau_de_bord import TableauDeBord, _duree, _metres
from ssd.vues import ConsoleInstrument, CourbesHK, VueJournal


@pytest.fixture
def panneau(application):
    panneau = PanneauCommandes()
    panneau.commandes, panneau.refus = [], []
    panneau.commandeDemandee.connect(panneau.commandes.append)
    panneau.saisieRefusee.connect(panneau.refus.append)
    return panneau


@pytest.fixture
def tableau(application):
    return TableauDeBord()


# --------------------------------------------------------------------------
# PanneauCommandes : treuil
# --------------------------------------------------------------------------

def test_les_cinq_boutons_emettent_la_bonne_commande(panneau):
    """EX-IHM-030, 050, 120 : type et destinataire de chaque bouton."""
    for bouton in (panneau.boutonDescendre, panneau.boutonMonter, panneau.boutonArret,
                   panneau.boutonInstrumentOn, panneau.boutonInstrumentOff):
        bouton.click()
    assert [(c.typeCommande, c.destinataire, c.source) for c in panneau.commandes] == [
        (TypeCommande.DESCENTE, Acteur.DPF, Acteur.SSD),
        (TypeCommande.MONTEE, Acteur.DPF, Acteur.SSD),
        (TypeCommande.ARRET, Acteur.DPF, Acteur.SSD),
        (TypeCommande.INSTRUMENT_ON, Acteur.PFP, Acteur.SSD),
        (TypeCommande.INSTRUMENT_OFF, Acteur.PFP, Acteur.SSD),
    ]
    assert all(c.parametre == 0.0 and c.charge == b"" for c in panneau.commandes)
    assert panneau.refus == []


@pytest.mark.parametrize("valeur", [0, 0.0, -0.0, 2000, 2000.0, 1e-9, "12.5", " 7 "])
def test_verifier_consigne_valeurs_acceptees(panneau, valeur):
    assert panneau.verifierConsigne(valeur) is True


@pytest.mark.parametrize("valeur", [-1e-9, 2000.0001, math.nan, math.inf, -math.inf,
                                    None, "abc", "", [], "12,5"])
def test_verifier_consigne_valeurs_refusees(panneau, valeur):
    """EX-IHM-110 : hors de 0 à 2000 m, non numérique, NaN, infini."""
    assert panneau.verifierConsigne(valeur) is False


@pytest.mark.parametrize("texte, attendu", [
    ("150", 150.0), (" 150 ", 150.0), ("12,5", 12.5), ("12.5", 12.5), ("+5", 5.0),
    ("1e3", 1000.0), ("2000", 2000.0), ("2000,0", 2000.0), ("0", 0.0), (".5", 0.5),
])
def test_saisie_de_consigne_acceptee(panneau, texte, attendu):
    """EX-IHM-040 : la virgule décimale et les espaces autour sont admis."""
    panneau.saisieConsigne.setText(texte)
    panneau.boutonConsigne.click()
    assert [c.typeCommande for c in panneau.commandes] == [TypeCommande.CONSIGNE_DISTANCE]
    assert panneau.commandes[0].parametre == attendu and panneau.consigneDistance == attendu
    assert panneau._messageConsigne.text().startswith("Consigne acceptée : ")
    assert panneau.refus == []


@pytest.mark.parametrize("texte", [
    "", "   ", "-0,1", "2000,01", "abc", "12 5", "1 000", "12,5,5", "0x10", "inf", "-inf",
    "nan", "1e400", "12m", "--5", "١٢٣٤٥",
])
def test_saisie_de_consigne_refusee(panneau, texte):
    """EX-IHM-110 : rien n'est émis, le refus est affiché et signalé pour le journal."""
    panneau.consigneDistance = 42.0
    panneau.saisieConsigne.setText(texte)
    panneau.saisieConsigne.returnPressed.emit()            # touche Entrée
    assert panneau.commandes == []
    assert len(panneau.refus) == 1 and panneau.refus[0].startswith("Consigne refusée : ")
    assert panneau.refus[0].endswith("(attendu : 0 à 2000 m)")
    assert panneau._messageConsigne.text() == panneau.refus[0]
    assert panneau.consigneDistance == 42.0                # dernière consigne acceptée inchangée


def test_saisie_vide_signalee_comme_vide(panneau):
    panneau.boutonConsigne.click()
    assert panneau.refus == ["Consigne refusée : vide (attendu : 0 à 2000 m)"]


def test_saisie_avec_tiret_bas_acceptee(panneau):
    """Comportement actuel : « 1_000 » est lu 1000 m (syntaxe Python des nombres), sans avertissement."""
    panneau.saisieConsigne.setText("1_000")
    panneau.boutonConsigne.click()
    assert [c.parametre for c in panneau.commandes] == [1000.0]


def test_etats_connus_par_les_hk(panneau):
    assert panneau._etatTreuil.text() == "État connu (HK) : aucun HK reçu"
    panneau.afficherEtatTreuil("DESCENTE")
    panneau.afficherEtatInstrument("SOUS TENSION")
    assert panneau._etatTreuil.text() == "État connu (HK) : DESCENTE"
    assert panneau._etatInstrument.text() == "État connu (HK) : SOUS TENSION"


# --------------------------------------------------------------------------
# PanneauCommandes : commande à l'instrument
# --------------------------------------------------------------------------

@pytest.mark.parametrize("fin, octets", [("Aucune", b""), ("CR", b"\r"), ("LF", b"\n"),
                                         ("CR + LF", b"\r\n")])
def test_commande_instrument_ascii_et_fin_de_ligne(panneau, fin, octets):
    """EX-IHM-060 : texte ASCII, avec la fin de ligne choisie."""
    panneau.choixFinDeLigne.setCurrentText(fin)
    panneau.saisieInstrument.setText("MESURE?")
    panneau.boutonInstrument.click()
    assert [c.charge for c in panneau.commandes] == [b"MESURE?" + octets]
    assert panneau.commandes[0].typeCommande is TypeCommande.COMMANDE_INSTRUMENT
    assert panneau.commandes[0].destinataire is Acteur.PFP
    assert panneau.saisieInstrument.text() == ""           # champ vidé après l'envoi
    assert panneau._messageInstrument.text() == f"Commande acceptée : {7 + len(octets)} octets"


@pytest.mark.parametrize("texte, octets", [
    ("01 A0 ff", b"\x01\xa0\xff"), ("01a0FF", b"\x01\xa0\xff"), ("  00  ", b"\x00"),
])
def test_commande_instrument_hexadecimale(panneau, texte, octets):
    panneau.choixFinDeLigne.setCurrentText("CR + LF")
    panneau.choixFormat.setCurrentIndex(1)
    assert panneau.choixFinDeLigne.isEnabled() is False    # sans objet en hexadécimal
    panneau.saisieInstrument.setText(texte)
    panneau.saisieInstrument.returnPressed.emit()
    assert [c.charge for c in panneau.commandes] == [octets]   # pas de fin de ligne ajoutée
    panneau.choixFormat.setCurrentIndex(0)
    assert panneau.choixFinDeLigne.isEnabled() is True


@pytest.mark.parametrize("texte, hexadecimal, motif", [
    ("", False, "vide"), ("", True, "vide"), ("   ", True, "vide"),
    ("ZZ", True, "hexadécimal"), ("ABC", True, "hexadécimal"), ("0x01", True, "hexadécimal"),
    ("é", False, "texte ASCII"), ("température", False, "texte ASCII"),
    ("A" * 236, False, "236 octets (maximum 235)"), ("AB" * 236, True, "236 octets (maximum 235)"),
])
def test_commande_instrument_refusee(panneau, texte, hexadecimal, motif):
    panneau.choixFormat.setCurrentIndex(1 if hexadecimal else 0)
    panneau.saisieInstrument.setText(texte)
    panneau.boutonInstrument.click()
    assert panneau.commandes == []
    assert len(panneau.refus) == 1 and panneau.refus[0].startswith("Commande instrument refusée : ")
    assert motif in panneau.refus[0]
    assert panneau.saisieInstrument.text() == texte        # la saisie reste à corriger


def test_commande_instrument_tailles_limites(panneau):
    """235 octets acceptés ; 234 caractères + CR LF = 236 octets refusés."""
    assert panneau.envoyerCommandeInstrument("A" * 235) is True
    assert len(panneau.commandes[-1].charge) == 235
    assert panneau.envoyerCommandeInstrument("A" * 233, finDeLigne=b"\r\n") is True
    assert panneau.envoyerCommandeInstrument("A" * 234, finDeLigne=b"\r\n") is False
    assert len(panneau.commandes) == 2


def test_commande_instrument_reduite_a_la_fin_de_ligne(panneau):
    """Comportement actuel : un texte vide avec une fin de ligne est accepté (envoi du seul CR)."""
    assert panneau.envoyerCommandeInstrument("", finDeLigne=b"\r") is True
    assert panneau.commandes[-1].charge == b"\r"


# --------------------------------------------------------------------------
# TableauDeBord : HK, présence, liaison
# --------------------------------------------------------------------------

def test_etat_initial_du_tableau(tableau):
    assert tableau.textePresence(Acteur.DPF) == tableau.textePresence(Acteur.PFP) == "EN ATTENTE"
    assert tableau.texteEcart() == "—" and tableau._detailEcart.text() == "Aucune mesure reçue"
    assert tableau.texteValeurHK(Acteur.DPF, "tension_alim") == "—"
    assert tableau.nombreAlertes() == 0 and tableau._groupeAlertes.title() == "Alertes actives"
    assert tableau._agesHK[Acteur.PFP].text() == "Aucun HK reçu depuis le démarrage"
    with pytest.raises(KeyError):
        tableau.texteValeurHK(Acteur.DPF, "tension_batterie")


def test_affichage_d_un_hk_et_valeur_hors_seuil_en_rouge(tableau):
    """EX-IHM-020 : chaque champ avec son unité, la date GNSS, le rouge hors seuil."""
    tableau.afficherHK(hk(Acteur.DPF, tension_alim=36.5, etat_treuil=7))
    assert tableau.texteValeurHK(Acteur.DPF, "tension_alim") == "36,50 V"
    assert tableau.texteValeurHK(Acteur.DPF, "temperature_carte") == "-20,0 °C"
    assert tableau.texteValeurHK(Acteur.DPF, "etat_treuil") == "code 7 inconnu"
    assert tableau._datesHK[Acteur.DPF].text() == "Daté du 2026-11-10 14:03:21 UTC (GNSS)"
    champs = [champ.nom for champ in CHAMPS_HK[Acteur.DPF]]
    couleur = lambda nom: tableau._tables[Acteur.DPF].item(champs.index(nom), 1).foreground().color().name()
    assert couleur("tension_alim") == style.ROUGE and couleur("courant_alim") == style.TEXTE
    tableau.afficherHK(hk(Acteur.DPF))
    assert couleur("tension_alim") == style.TEXTE          # retour à la normale
    assert tableau.dernierHK.source is Acteur.DPF and Acteur.PFP not in tableau.derniersHK
    assert tableau._agesHK[Acteur.DPF].text() == "Dernier HK reçu il y a 0 s"


def test_presence_et_port_ferme(tableau):
    """EX-IHM-130, 140 : les trois états, et le port UDP fermé qui masque l'état du DPF."""
    tableau.afficherPresenceDPF(EtatSousSysteme.PRESENT)
    tableau.afficherPresencePFP(EtatSousSysteme.PERDU)
    assert (tableau.textePresence(Acteur.DPF), tableau.textePresence(Acteur.PFP)) == ("PRÉSENT", "PERDU")
    tableau.afficherEtatLiaison(False, "Port UDP 5000 indisponible")
    assert tableau.textePresence(Acteur.DPF) == "PORT FERMÉ"
    assert tableau._voyantDPF._detail.text() == "Port UDP 5000 indisponible"
    assert tableau.textePresence(Acteur.PFP) == "PERDU"
    tableau.afficherEtatLiaison(True)
    assert tableau.textePresence(Acteur.DPF) == "PRÉSENT"


# --------------------------------------------------------------------------
# TableauDeBord : écart d'altitude et tolérance
# --------------------------------------------------------------------------

@pytest.mark.parametrize("ecart, treuil, etiquette, difference", [
    (100.0, 0, "DANS LA TOLÉRANCE ±5 m", "+0,0 m"),
    (105.0, 0, "DANS LA TOLÉRANCE ±5 m", "+5,0 m"),
    (95.0, 0, "DANS LA TOLÉRANCE ±5 m", "-5,0 m"),
    (105.5, 0, "HORS TOLÉRANCE ±5 m", "+5,5 m"),
    (94.5, 0, "HORS TOLÉRANCE ±5 m", "-5,5 m"),
    (100.0, 1, "DÉPLACEMENT EN COURS", "+0,0 m"),
    (40.0, 2, "DÉPLACEMENT EN COURS", "-60,0 m"),
])
def test_tolerance_de_l_ecart_autour_de_la_consigne(tableau, ecart, treuil, etiquette, difference):
    """CDC SSD-0030 : ±5 m autour de la consigne en cours, limite comprise."""
    tableau.afficherHK(hk(Acteur.DPF, consigne_distance=100.0, etat_treuil=treuil))
    tableau.afficherEcartAltitude(ecart, DATE)
    assert tableau._tolerance.text() == etiquette
    assert tableau._consigne.text() == ("Consigne en cours (HK DPF) : 100,0 m\n"
                                        f"Écart − consigne : {difference}")
    assert tableau.texteEcart() == f"{ecart:.1f} m".replace(".", ",")
    assert tableau._ligneConsigne.isVisible() and tableau._ligneConsigne.value() == 100.0


def test_consigne_affichee_avant_le_premier_ecart(tableau):
    tableau.afficherHK(hk(Acteur.DPF, consigne_distance=250.0))
    assert tableau._consigne.text() == "Consigne en cours (HK DPF) : 250,0 m"
    assert tableau.texteEcart() == "—" and tableau._tolerance.text().strip() == ""


def test_ecart_de_meme_date_non_reaffiche(tableau):
    """Une mesure déjà affichée ne rajeunit pas la valeur (règle R5 de l'ICD)."""
    tableau.afficherEcartAltitude(10.0, DATE)
    tableau.afficherEcartAltitude(20.0, DATE)
    assert tableau.ecartAltitude == 10.0 and len(tableau._pointsEcart) == 1
    tableau.afficherEcartAltitude(20.0, DATE + timedelta(seconds=1))
    assert tableau.ecartAltitude == 20.0 and len(tableau._pointsEcart) == 2
    assert "Mesure GNSS du 2026-11-10 14:03:22 UTC" in tableau._detailEcart.text()


def test_ecart_sans_date_date_par_le_pc(tableau):
    tableau.afficherEcartAltitude(-3.25)
    assert tableau.texteEcart() == "-3,2 m" or tableau.texteEcart() == "-3,3 m"
    assert tableau._dateEcart is not None and tableau._dateEcart.tzinfo is not None


def test_ecart_nan_affiche_tel_quel(tableau):
    """Comportement actuel : aucune validation de la valeur reçue ; NaN s'affiche « nan m », hors tolérance."""
    tableau.afficherHK(hk(Acteur.DPF, consigne_distance=100.0))
    tableau.afficherEcartAltitude(math.nan, DATE)
    assert tableau.texteEcart() == "nan m" and tableau._tolerance.text() == "HORS TOLÉRANCE ±5 m"


def test_ecart_signale_ancien_quand_un_sous_systeme_est_perdu_puis_retabli(tableau):
    """EX-IHM-090 : sans le DPF ou sans la PFP, l'écart ne peut plus être à jour."""
    tableau.afficherHK(hk(Acteur.DPF, consigne_distance=100.0))
    tableau.afficherEcartAltitude(101.0, DATE)
    for afficher in (tableau.afficherPresencePFP, tableau.afficherPresenceDPF):
        afficher(EtatSousSysteme.PERDU)
        assert tableau._tolerance.text() == "VALEUR ANCIENNE"
        afficher(EtatSousSysteme.PRESENT)
        assert tableau._tolerance.text() == "DANS LA TOLÉRANCE ±5 m"


def test_ecart_signale_ancien_par_son_age(tableau):
    """Au repos : après le délai de perte. En déplacement : après 5 s (réglage du tableau)."""
    assert tableau.delaiPeremption == 180.0 and tableau.PEREMPTION_EN_MOUVEMENT_S == 5.0
    tableau.afficherHK(hk(Acteur.DPF, consigne_distance=100.0))
    tableau.afficherEcartAltitude(101.0, DATE)
    tableau.delaiPeremption = 0.05
    time.sleep(0.08)
    tableau.rafraichir()
    assert tableau._tolerance.text() == "VALEUR ANCIENNE"
    tableau.delaiPeremption = 180.0
    tableau.rafraichir()
    assert tableau._tolerance.text() == "DANS LA TOLÉRANCE ±5 m"
    tableau.PEREMPTION_EN_MOUVEMENT_S = 0.05               # sur cette instance seulement
    tableau.afficherHK(hk(Acteur.DPF, consigne_distance=100.0, etat_treuil=1))
    assert tableau._tolerance.text() == "VALEUR ANCIENNE"   # en mouvement : limite courte
    tableau.afficherEcartAltitude(90.0, DATE + timedelta(seconds=1))
    assert tableau._tolerance.text() == "DÉPLACEMENT EN COURS"


def test_etiquette_valeur_ancienne_retiree_meme_sans_hk_du_dpf(tableau):
    tableau.afficherEcartAltitude(101.0, DATE)
    tableau.afficherPresencePFP(EtatSousSysteme.PERDU)
    assert tableau._tolerance.text() == "VALEUR ANCIENNE"
    tableau.afficherPresencePFP(EtatSousSysteme.PRESENT)
    assert tableau._tolerance.text() != "VALEUR ANCIENNE"


def test_historique_de_l_ecart_borne(application):
    class Petit(TableauDeBord):
        HISTORIQUE_ECART = 5
    tableau = Petit()
    for i in range(8):
        tableau.afficherEcartAltitude(float(i), DATE + timedelta(seconds=i))
    assert [p[1] for p in tableau._pointsEcart] == [3.0, 4.0, 5.0, 6.0, 7.0]
    assert TableauDeBord.HISTORIQUE_ECART == 7200


# --------------------------------------------------------------------------
# TableauDeBord : alertes
# --------------------------------------------------------------------------

def test_liste_des_alertes(tableau):
    """EX-IHM-160 : une ligne par alerte active, retirée par source et code."""
    perte = Alerte(Acteur.PFP, "La PFP ne répond plus", DATE, "PERTE")
    seuil = Alerte(Acteur.PFP, "Température interne sous le minimum", DATE, "SEUIL:temperature_interne")
    tableau.afficherAlerte(perte)
    tableau.afficherAlerte(seuil)
    assert tableau.nombreAlertes() == 2 and tableau._groupeAlertes.title() == "Alertes actives (2)"
    assert tableau._listeAlertes.item(0).text() == "2026-11-10 14:03:21   PFP   La PFP ne répond plus"
    assert not tableau._listeAlertes.isHidden() and tableau._aucuneAlerte.isHidden()
    tableau.retirerAlerte(Alerte(Acteur.DPF, "", DATE, "PERTE"))           # autre source : rien
    assert tableau.nombreAlertes() == 2
    tableau.retirerAlerte(Alerte(Acteur.PFP, "autre texte", DATE, "PERTE"))  # même code
    assert tableau.nombreAlertes() == 1
    tableau.retirerAlerte(seuil)
    assert tableau.nombreAlertes() == 0 and tableau._groupeAlertes.title() == "Alertes actives"
    assert tableau._listeAlertes.isHidden() and not tableau._aucuneAlerte.isHidden()


@pytest.mark.parametrize("secondes, texte", [
    (0, "0 s"), (59.9, "59 s"), (60, "1 min 00 s"), (125, "2 min 05 s"), (3599, "59 min 59 s"),
    (3600, "1 h 00 min"), (7384, "2 h 03 min"),
])
def test_duree_lisible(secondes, texte):
    assert _duree(secondes) == texte


def test_metres():
    assert _metres(1499.46) == "1499,5 m" and _metres(-3.0) == "-3,0 m"
    assert _metres(3.0, signe=True) == "+3,0 m" and _metres(-0.04, signe=True) == "-0,0 m"


# --------------------------------------------------------------------------
# Vues secondaires
# --------------------------------------------------------------------------

def test_console_instrument_vidage_hexadecimal_et_compteurs(application):
    """EX-IHM-070 : données au fil de l'eau, datées, en hexadécimal et en ASCII."""
    console = ConsoleInstrument()
    assert console._resume.text() == "Aucune donnée reçue"
    console.definirFichier("C:/session/donnees_instrument.csv")
    console.ajouter(DonneeInstrument(DATE, b"RECU:AB\x00\xff" + bytes(range(48, 58))))
    console.ajouter(DonneeInstrument(DATE, b""))
    assert (console.nbMessages, console.nbOctets) == (2, 19)
    lignes = console._texte.toPlainText().splitlines()
    assert lignes[0] == "2026-11-10 14:03:21.250 UTC   19 octets"
    assert lignes[1] == ("  0000  52 45 43 55 3A 41 42 00 FF 30 31 32 33 34 35 36"
                         "  |RECU:AB..0123456|")
    assert lignes[2].startswith("  0010  37 38 39 ") and lignes[2].endswith("|789|")
    assert lignes[3] == "2026-11-10 14:03:21.250 UTC   0 octets"
    assert console._resume.text().startswith("2 messages · 0,0 Ko reçus")
    assert console._resume.text().endswith("Enregistré dans : C:/session/donnees_instrument.csv")


def test_vue_journal_texte_non_interprete(application):
    """Les caractères HTML d'un événement sont affichés tels quels."""
    vue = VueJournal()
    vue.ajouter(DATE, "ERREUR", "trame <b>rejetée</b> & ignorée")
    vue.ajouter(DATE, "INCONNUE", "autre")
    texte = vue.toPlainText()
    assert "trame <b>rejetée</b> & ignorée" in texte and "2026-11-10 14:03:21" in texte
    assert vue.isReadOnly() and vue.maximumBlockCount() == 5000


def test_courbes_des_hk(application):
    courbes = CourbesHK()
    numeriques = sum(champ.numerique for champs in CHAMPS_HK.values() for champ in champs)
    assert courbes.choix.count() == numeriques == 18      # 7 du DPF, 11 de la PFP
    assert courbes.choix.findText("DPF · État du treuil") == -1        # champs énumérés exclus
    courbes.selectionner(Acteur.PFP, "temperature_interne")
    assert courbes.choix.currentData() == "PFP:temperature_interne"
    courbes.selectionner(Acteur.PFP, "inconnu")                         # sans effet
    assert courbes.choix.currentData() == "PFP:temperature_interne"
    for i in range(3):
        courbes.ajouter(hk(Acteur.PFP, date=DATE + timedelta(seconds=i), temperature_interne=-10.0 - i))
    courbes.ajouter(hk(Acteur.DPF))
    assert [p[1] for p in courbes._historique["PFP:temperature_interne"]] == [-10.0, -11.0, -12.0]
    assert len(courbes._historique["DPF:tension_alim"]) == 1
    assert "PFP:etat_instrument" not in courbes._historique
    x, y = courbes._courbe.getData()
    assert list(y) == [-10.0, -11.0, -12.0] and x[0] == DATE.timestamp()
