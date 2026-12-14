"""Format commun des trames et commandes : EX-COM-050, 070, 110, EX-IHM-150."""

import math
import struct

import pytest

from outils import par_le_fil, trame_brute
from ssd.icd import DESTINATAIRE_COMMANDE, Acteur, TypeCommande, TypeMessage
from ssd.messages import Commande, ErreurMessage, Message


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


# -- décodage ----------------------------------------------------------------

@pytest.mark.parametrize("type_commande", list(TypeCommande))
def test_commande_aller_retour(type_commande):
    """EX-COM-070, 110 : la commande est relue à l'identique."""
    envoyee = Commande(type_commande, parametre=1234.5, charge=b"\x01\xA0\xFF")
    recue = Message.decoder(envoyee.coder())
    assert isinstance(recue, Commande)
    assert recue.typeCommande is type_commande
    assert recue.parametre == 1234.5 and recue.charge == b"\x01\xA0\xFF"
    assert recue.source is Acteur.SSD
    assert recue.destinataire is DESTINATAIRE_COMMANDE[type_commande]
    assert recue.coder() == envoyee.coder()


def test_charge_maximale_aller_retour():
    charge = bytes(range(235))
    assert par_le_fil(Commande(TypeCommande.COMMANDE_INSTRUMENT, charge=charge)).charge == charge


@pytest.mark.parametrize("parametre", [0.0, 2000.0, 1e-30, 3.4e38, math.inf, -math.inf])
def test_parametre_valeurs_extremes(parametre):
    recu = par_le_fil(Commande(TypeCommande.CONSIGNE_DISTANCE, parametre)).parametre
    assert recu == pytest.approx(parametre, rel=1e-6)


def test_parametre_nan_transporte_tel_quel():
    """Le format ne filtre pas NaN : c'est à l'émetteur et au DPF de le refuser."""
    assert math.isnan(par_le_fil(Commande(TypeCommande.CONSIGNE_DISTANCE, math.nan)).parametre)


def test_un_bytearray_est_accepte():
    assert Message.decoder(bytearray(Commande(TypeCommande.ARRET).coder())).charge == b""


# -- trames invalides --------------------------------------------------------

def test_chaque_bit_faux_est_detecte():
    trame = Commande(TypeCommande.CONSIGNE_DISTANCE, 500.0).coder()
    for position in range(len(trame) * 8):
        alteree = bytearray(trame)
        alteree[position // 8] ^= 1 << (position % 8)
        with pytest.raises(ErreurMessage):
            Message.decoder(bytes(alteree))


def test_trame_tronquee_ou_trop_longue_refusee():
    trame = Commande(TypeCommande.MONTEE).coder()
    for taille in range(len(trame)):
        with pytest.raises(ErreurMessage):
            Message.decoder(trame[:taille])
    with pytest.raises(ErreurMessage, match="longueur"):
        Message.decoder(trame + b"\x00")


def test_ordre_des_controles():
    """Version, puis longueur, puis CRC, puis en-tête : la première anomalie est signalée."""
    trame = bytearray(Commande(TypeCommande.ARRET).coder())
    trame[0], trame[-1] = 9, trame[-1] ^ 0xFF                  # version et CRC faux
    with pytest.raises(ErreurMessage, match="version"):
        Message.decoder(bytes(trame))
    trame = bytearray(Commande(TypeCommande.ARRET).coder())
    trame[5], trame[-1] = 6, trame[-1] ^ 0xFF                  # longueur et CRC faux
    with pytest.raises(ErreurMessage, match="longueur"):
        Message.decoder(bytes(trame))
    trame = bytearray(Commande(TypeCommande.ARRET).coder())
    trame[1], trame[-1] = 7, trame[-1] ^ 0xFF                  # source et CRC faux
    with pytest.raises(ErreurMessage, match="CRC"):
        Message.decoder(bytes(trame))


@pytest.mark.parametrize("code", [0, 4, 255])
def test_acteur_inconnu(code):
    for source, destinataire in ((code, Acteur.DPF), (Acteur.SSD, code)):
        with pytest.raises(ErreurMessage, match="en-tête"):
            Message.decoder(trame_brute(source, destinataire, TypeMessage.COMMANDE, bytes(5)))


@pytest.mark.parametrize("type_", [0, 5, 255])
def test_type_de_message_inconnu(type_):
    with pytest.raises(ErreurMessage, match="en-tête"):
        Message.decoder(trame_brute(Acteur.SSD, Acteur.DPF, type_, bytes(5)))


@pytest.mark.parametrize("taille", [241, 1000])
def test_plus_de_240_octets_de_donnees_refuse(taille):
    donnees = struct.pack(">Bf", TypeCommande.COMMANDE_INSTRUMENT, 0.0) + bytes(taille - 5)
    with pytest.raises(ErreurMessage):
        Message.decoder(trame_brute(Acteur.SSD, Acteur.PFP, TypeMessage.COMMANDE, donnees))


@pytest.mark.parametrize("code", [0, 9, 42, 255])
def test_code_de_commande_inconnu(code):
    trame = trame_brute(Acteur.SSD, Acteur.DPF, TypeMessage.COMMANDE, struct.pack(">Bf", code, 0.0))
    with pytest.raises(ErreurMessage, match="type de commande inconnu"):
        Message.decoder(trame)


@pytest.mark.parametrize("taille", range(5))
def test_commande_incomplete_refusee(taille):
    """Une commande a au moins 5 octets de données."""
    with pytest.raises(ErreurMessage):
        Message.decoder(trame_brute(Acteur.SSD, Acteur.DPF, TypeMessage.COMMANDE,
                                    b"\x04\x00\x00\x00\x00"[:taille]))


# -- texte pour le journal ---------------------------------------------------

@pytest.mark.parametrize("commande, texte", [
    (Commande(TypeCommande.DESCENTE), "Descente (vers DPF)"),
    (Commande(TypeCommande.CONSIGNE_DISTANCE, 120.5), "Consigne de distance : 120,5 m (vers DPF)"),
    (Commande(TypeCommande.INSTRUMENT_ON), "Instrument sous tension (vers PFP)"),
    (Commande(TypeCommande.COMMANDE_INSTRUMENT, charge=b"\x01\xa0\xff"),
     "Commande instrument : 3 octets [01 A0 FF] (vers PFP)"),
])
def test_description_pour_le_journal(commande, texte):
    """EX-IHM-150."""
    assert commande.description() == texte
