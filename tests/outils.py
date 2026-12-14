"""Outils communs aux tests (ce n'est pas un fichier de test)."""

import socket
import struct
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

from ssd.icd import Acteur
from ssd.messages import HK

RACINE = Path(__file__).resolve().parent.parent
DATE = datetime(2026, 11, 10, 14, 3, 21, 250000, tzinfo=timezone.utc)
SECONDES = 1794319401                # DATE, en secondes depuis le 01/01/1970

NOMINAL = {
    Acteur.DPF: {
        "latitude": 0.1, "longitude": -50.0, "altitude": 20000.0, "gnss_valide": 1,
        "tension_alim": 28.0, "courant_alim": 0.4, "temperature_carte": -20.0,
        "etat_treuil": 0, "consigne_distance": 0.0,
    },
    Acteur.PFP: {
        "latitude": 0.1, "longitude": -50.0, "altitude": 19000.0, "gnss_valide": 1,
        "tension_batterie": 15.0, "courant_batterie": 0.2, "etat_charge": 80,
        "tension_panneau": 18.0, "courant_panneau": 0.4, "temperature_interne": -10.0,
        "etat_instrument": 0, "courant_instrument": 0.0, "rechauffage": 0, "rssi_radio": -80,
    },
}


# -- messages ----------------------------------------------------------------

def hk(source, alertes=0, date=DATE, **mesures):
    """HK nominal de ``source``, avec les mesures données en remplacement."""
    return HK(source, date, {**NOMINAL[source], **mesures}, alertes)


def par_le_fil(message):
    """Le message tel qu'il est relu après codage."""
    from ssd.messages import Message
    return Message.decoder(message.coder())


def trame_brute(source, destinataire, type_, donnees=b"", version=1, longueur=None):
    """Trame au CRC juste, sans contrôle des champs : sert à fabriquer les cas invalides."""
    from ssd.messages import crc16
    longueur = len(donnees) if longueur is None else longueur
    corps = struct.pack(">BBBBH", version, int(source), int(destinataire), int(type_),
                        longueur) + bytes(donnees)
    return corps + struct.pack(">H", crc16(corps))


def date_brute(secondes, millisecondes):
    return struct.pack(">IH", secondes, millisecondes)


# -- doublures ---------------------------------------------------------------

class Horloge:
    """Horloge que le test avance à la main."""

    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


class LiaisonMemoire:
    """Liaison sans réseau : ``a_lire`` est ce qui arrive, ``envoyes`` ce qui part."""

    def __init__(self):
        self.a_lire = deque()
        self.envoyes = []

    def ouvrir(self):
        pass

    def fermer(self):
        pass

    def envoyer(self, m):
        self.envoyes.append(par_le_fil(m))     # codé puis relu, comme sur un vrai lien

    def recevoir(self):
        return self.a_lire.popleft() if self.a_lire else None


# -- réseau et boucle Qt -----------------------------------------------------

def port_libre():
    """Numéro d'un port UDP local libre à cet instant."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def attendre(condition, delai=3.0, application=None):
    """Attend que ``condition()`` soit vraie, en faisant vivre la boucle Qt s'il y en a une."""
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        if application is not None:
            application.processEvents()
        if condition():
            return True
        time.sleep(0.005)
    return False
