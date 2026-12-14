"""CRC et dates des messages (ICD, paragraphes 2 et 3)."""

from datetime import datetime, timedelta, timezone

import pytest

from outils import DATE, SECONDES, date_brute
from ssd.messages import ErreurMessage, coder_date, crc16, decoder_date, formater_date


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


# -- dates -------------------------------------------------------------------

def test_date_codee_sur_6_octets_en_gros_boutiste():
    assert coder_date(DATE) == bytes.fromhex("6A F3 24 29 00 FA") == date_brute(SECONDES, 250)
    assert decoder_date(coder_date(DATE)) == DATE


@pytest.mark.parametrize("secondes", [0, SECONDES, 0xFFFFFFFF])
def test_toutes_les_millisecondes_aller_retour(secondes):
    for millisecondes in range(1000):
        octets = date_brute(secondes, millisecondes)
        date = decoder_date(octets)
        assert date.microsecond == millisecondes * 1000
        assert coder_date(date) == octets


def test_dates_extremes():
    """Secondes sur 32 bits non signés : du 01/01/1970 au 07/02/2106."""
    assert formater_date(decoder_date(date_brute(0, 0)), True) == "1970-01-01 00:00:00.000"
    assert formater_date(decoder_date(date_brute(0xFFFFFFFF, 999)), True) == "2106-02-07 06:28:15.999"


def test_arrondi_a_la_milliseconde():
    assert coder_date(DATE.replace(microsecond=250499)) == date_brute(SECONDES, 250)
    assert coder_date(DATE.replace(microsecond=999600)) == date_brute(SECONDES + 1, 0)


def test_date_sans_fuseau_prise_en_utc_et_autre_fuseau_converti():
    assert coder_date(DATE.replace(tzinfo=None)) == coder_date(DATE)
    assert coder_date(DATE.astimezone(timezone(timedelta(hours=2)))) == coder_date(DATE)


@pytest.mark.parametrize("annee", [1969, 2107])
def test_date_hors_du_format_refusee(annee):
    with pytest.raises(ErreurMessage):
        coder_date(datetime(annee, 1, 1, tzinfo=timezone.utc))


@pytest.mark.parametrize("millisecondes", [1000, 5000, 65535])
def test_plus_de_999_millisecondes_refuse(millisecondes):
    with pytest.raises(ErreurMessage, match="date invalide"):
        decoder_date(date_brute(SECONDES, millisecondes))


@pytest.mark.parametrize("taille", range(6))
def test_date_incomplete_refusee(taille):
    with pytest.raises(ErreurMessage):
        decoder_date(bytes(taille))
