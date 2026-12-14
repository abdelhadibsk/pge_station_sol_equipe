"""CRC et dates des messages (ICD, paragraphes 2 et 3)."""

import pytest

from ssd.messages import ErreurMessage, crc16


# -- CRC ---------------------------------------------------------------------

def test_crc16_valeur_de_controle():
    assert crc16(b"123456789") == 0x29B1


def test_crc16_zone_vide_et_octet_nul():
    assert crc16(b"") == 0xFFFF
    assert crc16(b"\x00") == 0xE1F0


def test_crc16_de_la_commande_arret_de_l_icd():
    assert crc16(bytes.fromhex("01 01 02 01 00 05 04 00 00 00 00")) == 0x28B0


def test_erreur_message_est_une_valueerror():
    assert issubclass(ErreurMessage, ValueError)
