"""Messages échangés entre la SSD, le DPF et la PFP (diagramme de classes).

VERSION DE DÉPART : seulement ce dont l'interface a besoin pour s'afficher.
Les objets portent leurs attributs, mais rien n'est codé ni décodé.

À écrire, selon docs/ICD_messages_v0.md : CRC, en-tête, codage et décodage des
quatre types de messages, contrôle des trames reçues. La classe EcartAltitude
n'existe pas encore.

Ce module ne doit pas dépendre de Qt.
"""

from __future__ import annotations

from datetime import datetime, timezone

from .icd import (
    DESTINATAIRE_COMMANDE, TAILLE_MAX_DONNEES, Acteur, ChampHK, TypeCommande, TypeMessage,
)


class ErreurMessage(ValueError):
    """Message impossible à coder, ou trame reçue invalide."""


# --------------------------------------------------------------------------
# Outils de codage
# --------------------------------------------------------------------------

def crc16(octets: bytes) -> int:
    """CRC-16/CCITT-FALSE (polynôme 0x1021, valeur initiale 0xFFFF)."""
    crc = 0xFFFF
    for octet in octets:
        crc ^= octet << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return crc


# --------------------------------------------------------------------------
# Outils d'affichage (complets)
# --------------------------------------------------------------------------

def maintenant_utc() -> datetime:
    """Date courante du PC, en UTC."""
    return datetime.now(timezone.utc)


def formater_date(date: datetime, millisecondes: bool = False) -> str:
    """Date UTC lisible : 2026-11-10 14:03:21 (ou .123 en plus)."""
    date = date.astimezone(timezone.utc)
    texte = date.strftime("%Y-%m-%d %H:%M:%S")
    if millisecondes:
        texte += f".{date.microsecond // 1000:03d}"
    return texte


def formater_valeur(champ: ChampHK, valeur: float | int) -> str:
    """Texte affiché pour une valeur de HK (avec son unité)."""
    if champ.valeurs is not None:
        return champ.valeurs.get(int(valeur), f"code {int(valeur)} inconnu")
    texte = f"{valeur:.{champ.decimales}f}".replace(".", ",")
    return f"{texte} {champ.unite}".strip()


# --------------------------------------------------------------------------
# Messages (attributs seulement)
# --------------------------------------------------------------------------

class Message:
    """Message générique : source, destinataire, type."""

    def __init__(self, source: Acteur, destinataire: Acteur, type: TypeMessage) -> None:
        self.source = Acteur(source)
        self.destinataire = Acteur(destinataire)
        self.type = TypeMessage(type)

    def coder(self) -> bytes:
        """Trame complète : en-tête, données, CRC (ICD, §2)."""
        raise NotImplementedError("codage des messages à écrire")

    @staticmethod
    def decoder(trame: bytes) -> "Message":
        """Analyse une trame et retourne le message du bon type (ICD, §2 et §3)."""
        raise NotImplementedError("décodage des messages à écrire")


class Commande(Message):
    """Commande de la SSD vers le DPF ou la PFP [EX-COM-070]."""

    #: octets disponibles pour l'instrument, après typeCommande (1) et parametre (4)
    TAILLE_MAX_CHARGE = TAILLE_MAX_DONNEES - 5

    def __init__(self, typeCommande: TypeCommande, parametre: float = 0.0,
                 charge: bytes = b"", source: Acteur = Acteur.SSD,
                 destinataire: Acteur | None = None) -> None:
        typeCommande = TypeCommande(typeCommande)
        if destinataire is None:
            destinataire = DESTINATAIRE_COMMANDE[typeCommande]
        super().__init__(source, destinataire, TypeMessage.COMMANDE)
        self.typeCommande = typeCommande
        self.parametre = float(parametre)
        self.charge = bytes(charge)


class HK(Message):
    """Housekeeping daté du DPF ou de la PFP [EX-COM-080].

    ``mesures`` associe le nom de chaque champ (voir icd.CHAMPS_HK) à sa
    valeur physique ; ``alertes`` est le champ de bits des alertes du bord.
    """

    def __init__(self, source: Acteur, date: datetime, mesures: dict[str, float],
                 alertes: int = 0, destinataire: Acteur = Acteur.SSD) -> None:
        super().__init__(source, destinataire, TypeMessage.HK)
        self.date = date
        self.mesures = dict(mesures)
        self.alertes = int(alertes)


class DonneeInstrument(Message):
    """Données brutes de l'instrument, datées par la PFP [EX-COM-080]."""

    def __init__(self, date: datetime, mesures: bytes, source: Acteur = Acteur.PFP,
                 destinataire: Acteur = Acteur.SSD) -> None:
        super().__init__(source, destinataire, TypeMessage.DONNEE_INSTRUMENT)
        self.date = date
        self.mesures = bytes(mesures)
