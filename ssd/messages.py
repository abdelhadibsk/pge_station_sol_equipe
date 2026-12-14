"""Messages échangés entre la SSD, le DPF et la PFP (diagramme de classes).

VERSION DE DÉPART : seulement ce dont l'interface a besoin pour s'afficher.
Les objets portent leurs attributs, mais rien n'est codé ni décodé.

À écrire, selon docs/ICD_messages_v0.md : CRC, en-tête, codage et décodage des
quatre types de messages, contrôle des trames reçues. La classe EcartAltitude
n'existe pas encore.

Ce module ne doit pas dépendre de Qt.
"""

from __future__ import annotations

import struct
from datetime import datetime, timedelta, timezone

from .icd import (
    DESTINATAIRE_COMMANDE, LIBELLE_COMMANDE, TAILLE_CRC, TAILLE_ENTETE,
    TAILLE_MAX_DONNEES, VERSION_PROTOCOLE, Acteur, ChampHK, TypeCommande, TypeMessage,
)


_FMT_ENTETE = ">BBBBH"     # version, source, destinataire, type, longueur
_FMT_DATE = ">IH"          # secondes depuis le 01/01/1970 UTC, puis millisecondes
TAILLE_DATE = struct.calcsize(_FMT_DATE)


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


def coder_date(date: datetime) -> bytes:
    """Date sur 6 octets, arrondie à la milliseconde. Sans fuseau, elle est prise en UTC."""
    if date.tzinfo is None:
        date = date.replace(tzinfo=timezone.utc)
    secondes, millisecondes = divmod(round(date.timestamp() * 1000), 1000)
    try:
        return struct.pack(_FMT_DATE, secondes, millisecondes)
    except struct.error:
        raise ErreurMessage(f"date hors du format (1970 à 2106) : {date}") from None


def decoder_date(octets: bytes) -> datetime:
    """Date UTC lue dans les 6 premiers octets."""
    if len(octets) < TAILLE_DATE:
        raise ErreurMessage(f"date incomplète ({len(octets)} octets)")
    secondes, millisecondes = struct.unpack(_FMT_DATE, octets[:TAILLE_DATE])
    if millisecondes > 999:
        raise ErreurMessage(f"date invalide ({millisecondes} ms)")
    return (datetime.fromtimestamp(secondes, tz=timezone.utc)
            + timedelta(milliseconds=millisecondes))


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

    @property
    def donnees(self) -> bytes:
        """Données utiles, entre l'en-tête et le CRC : propres à chaque type de message."""
        raise NotImplementedError(f"données de {type(self).__name__} à écrire")

    def coder(self) -> bytes:
        """Trame complète : en-tête, données, CRC (ICD, §2)."""
        donnees = self.donnees
        if len(donnees) > TAILLE_MAX_DONNEES:
            raise ErreurMessage(f"données trop longues : {len(donnees)} octets "
                                f"(maximum {TAILLE_MAX_DONNEES})")
        corps = struct.pack(_FMT_ENTETE, VERSION_PROTOCOLE, self.source, self.destinataire,
                            self.type, len(donnees)) + donnees
        return corps + struct.pack(">H", crc16(corps))

    @staticmethod
    def decoder(trame: bytes) -> "Message":
        """Analyse une trame et retourne le message du bon type (ICD, §2 et §3).

        Lève ErreurMessage à la première anomalie. Le CRC est vérifié avant
        d'interpréter la source, le destinataire et le type.
        """
        if len(trame) < TAILLE_ENTETE + TAILLE_CRC:
            raise ErreurMessage(f"trame trop courte ({len(trame)} octets)")
        version, source, destinataire, type_, longueur = struct.unpack(
            _FMT_ENTETE, trame[:TAILLE_ENTETE])
        if version != VERSION_PROTOCOLE:
            raise ErreurMessage(f"version de protocole inconnue ({version})")
        if longueur > TAILLE_MAX_DONNEES:
            raise ErreurMessage(f"longueur de données trop grande : {longueur} octets "
                                f"(maximum {TAILLE_MAX_DONNEES})")
        attendu = TAILLE_ENTETE + longueur + TAILLE_CRC
        if len(trame) != attendu:
            raise ErreurMessage(f"longueur incohérente : {len(trame)} octets reçus, "
                                f"{attendu} attendus")
        corps = trame[:-TAILLE_CRC]
        if crc16(corps) != int.from_bytes(trame[-TAILLE_CRC:], "big"):
            raise ErreurMessage("CRC incorrect")
        try:
            source, destinataire = Acteur(source), Acteur(destinataire)
            type_ = TypeMessage(type_)
        except ValueError as erreur:
            raise ErreurMessage(f"en-tête invalide : {erreur}") from None
        if type_ not in _CLASSES:
            raise ErreurMessage(f"type de message pas encore décodé : {type_.name}")
        return _CLASSES[type_]._depuis_donnees(source, destinataire, bytes(corps[TAILLE_ENTETE:]))


class Commande(Message):
    """Commande de la SSD vers le DPF ou la PFP [EX-COM-070]."""

    _FMT = ">Bf"               # typeCommande, parametre
    #: octets disponibles pour l'instrument, après typeCommande (1) et parametre (4)
    TAILLE_MAX_CHARGE = TAILLE_MAX_DONNEES - struct.calcsize(_FMT)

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

    @property
    def donnees(self) -> bytes:
        try:
            debut = struct.pack(self._FMT, self.typeCommande, self.parametre)
        except OverflowError:
            raise ErreurMessage(f"paramètre hors plage : {self.parametre}") from None
        return debut + self.charge

    @classmethod
    def _depuis_donnees(cls, source: Acteur, destinataire: Acteur, donnees: bytes) -> "Commande":
        taille = struct.calcsize(cls._FMT)
        if len(donnees) < taille:
            raise ErreurMessage(f"commande : {len(donnees)} octets reçus, {taille} au moins attendus")
        code, parametre = struct.unpack(cls._FMT, donnees[:taille])
        try:
            typeCommande = TypeCommande(code)
        except ValueError:
            raise ErreurMessage(f"type de commande inconnu ({code})") from None
        return cls(typeCommande, parametre, donnees[taille:], source, destinataire)

    def description(self) -> str:
        """Texte de la commande pour le journal [EX-IHM-150]."""
        texte = LIBELLE_COMMANDE[self.typeCommande]
        if self.typeCommande is TypeCommande.CONSIGNE_DISTANCE:
            texte += f" : {self.parametre:.1f} m".replace(".", ",")
        elif self.typeCommande is TypeCommande.COMMANDE_INSTRUMENT:
            texte += f" : {len(self.charge)} octets [{self.charge.hex(' ').upper()}]"
        return f"{texte} (vers {self.destinataire.name})"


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


#: Classe de chaque type de message, pour le décodage.
_CLASSES = {
    TypeMessage.COMMANDE: Commande,
}
