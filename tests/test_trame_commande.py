"""Format commun des trames et commandes : EX-COM-050, 070, 110, EX-IHM-150."""

import math

import pytest

from ssd.icd import Acteur, TypeCommande, TypeMessage
from ssd.messages import Commande, ErreurMessage


# -- codage ------------------------------------------------------------------

def test_exemples_de_l_icd():
    consigne = bytes.fromhex("01 01 02 01 00 05 03 43 FA 00 00 9E B7")
    arret = bytes.fromhex("01 01 02 01 00 05 04 00 00 00 00 28 B0")
    assert Commande(TypeCommande.CONSIGNE_DISTANCE, 500.0).coder() == consigne
    assert Commande(TypeCommande.ARRET).coder() == arret


def test_entete():
    """EX-COM-050 : source, destinataire, type et longueur des données."""
    trame = Commande(TypeCommande.INSTRUMENT_ON).coder()
    assert list(trame[:4]) == [1, Acteur.SSD, Acteur.PFP, TypeMessage.COMMANDE]
    assert int.from_bytes(trame[4:6], "big") == len(trame) - 8 == 5


def test_charge_aux_limites():
    """235 octets de charge au plus : la trame fait alors 248 octets."""
    assert Commande.TAILLE_MAX_CHARGE == 235
    assert len(Commande(TypeCommande.COMMANDE_INSTRUMENT, charge=bytes(235)).coder()) == 248
    with pytest.raises(ErreurMessage, match="trop longues"):
        Commande(TypeCommande.COMMANDE_INSTRUMENT, charge=bytes(236)).coder()


def test_parametre_trop_grand_refuse():
    with pytest.raises(ErreurMessage):
        Commande(TypeCommande.CONSIGNE_DISTANCE, 1e39).coder()
