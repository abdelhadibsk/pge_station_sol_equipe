"""Surveillance de la présence du DPF et de la PFP (diagramme de classes).

VERSION DE DÉPART : seulement les états affichés par le tableau de bord.
À écrire : la surveillance elle-même [EX-COM-130].

Ce module ne doit pas dépendre de Qt.
"""

from __future__ import annotations

import enum


class EtatSousSysteme(enum.Enum):
    """État de présence d'un sous-système."""

    EN_ATTENTE = "EN ATTENTE"      # aucun HK reçu depuis le démarrage
    PRESENT = "PRÉSENT"
    PERDU = "PERDU"
