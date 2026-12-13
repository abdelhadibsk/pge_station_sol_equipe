"""Interface de départ : la fenêtre s'ouvre et affiche ce qu'on lui donne."""

from datetime import datetime, timezone

import pytest

from ssd.alertes import Alerte
from ssd.icd import CHAMPS_HK, Acteur, TypeCommande
from ssd.ihm import IHM
from ssd.messages import HK, DonneeInstrument
from ssd.surveillance import EtatSousSysteme

DATE = datetime(2026, 11, 10, 14, 3, 21, tzinfo=timezone.utc)


@pytest.fixture
def ihm(application):
    fenetre = IHM()
    fenetre.show()
    application.processEvents()
    yield fenetre
    fenetre.close()


def test_la_fenetre_s_ouvre(ihm):
    assert ihm.isVisible()
    assert ihm.onglets.count() == 3
    assert ihm.tableauDeBord.textePresence(Acteur.DPF) == "EN ATTENTE"


def test_les_boutons_emettent_une_commande(ihm):
    """EX-IHM-030, 040, 050, 120."""
    commandes = []
    panneau = ihm.panneauCommandes
    panneau.commandeDemandee.connect(commandes.append)
    panneau.boutonDescendre.click()
    panneau.boutonArret.click()
    panneau.boutonInstrumentOn.click()
    panneau.saisieConsigne.setText("500")
    panneau.boutonConsigne.click()
    assert [c.typeCommande for c in commandes] == [
        TypeCommande.DESCENTE, TypeCommande.ARRET, TypeCommande.INSTRUMENT_ON,
        TypeCommande.CONSIGNE_DISTANCE]
    assert commandes[-1].parametre == 500.0
    assert commandes[-1].destinataire is Acteur.DPF


def test_consigne_hors_plage_refusee(ihm):
    """EX-IHM-110."""
    commandes, refus = [], []
    ihm.panneauCommandes.commandeDemandee.connect(commandes.append)
    ihm.panneauCommandes.saisieRefusee.connect(refus.append)
    ihm.panneauCommandes.saisieConsigne.setText("2500")
    ihm.panneauCommandes.boutonConsigne.click()
    assert commandes == [] and len(refus) == 1


def test_le_tableau_de_bord_affiche_ce_qu_on_lui_donne(ihm):
    """EX-IHM-020, 090, 130, 160."""
    tableau = ihm.tableauDeBord
    mesures = {champ.nom: 0 for champ in CHAMPS_HK[Acteur.DPF]} | {"tension_alim": 28.0}
    tableau.afficherHK(HK(Acteur.DPF, DATE, mesures))
    assert tableau.texteValeurHK(Acteur.DPF, "tension_alim") == "28,00 V"
    tableau.afficherPresenceDPF(EtatSousSysteme.PRESENT)
    assert tableau.textePresence(Acteur.DPF) == "PRÉSENT"
    tableau.afficherEcartAltitude(350.0, DATE)
    assert tableau.ecartAltitude == 350.0
    alerte = Alerte(Acteur.DPF, "Essai", DATE, "ESSAI")
    tableau.afficherAlerte(alerte)
    assert tableau.nombreAlertes() == 1
    tableau.retirerAlerte(alerte)
    assert tableau.nombreAlertes() == 0


def test_la_console_affiche_les_donnees_de_l_instrument(ihm):
    """EX-IHM-070."""
    ihm.console.ajouter(DonneeInstrument(DATE, b"ABC"))
    assert ihm.console.nbMessages == 1 and ihm.console.nbOctets == 3
