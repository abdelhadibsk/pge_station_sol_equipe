"""Alertes relatives à l'état du DPF et de la PFP (diagramme de classes).

VERSION DE DÉPART : seulement l'objet Alerte affiché par le tableau de bord.
À écrire : la gestion de la liste des alertes actives [EX-IHM-160].

Ce module ne doit pas dépendre de Qt.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .icd import Acteur


@dataclass(frozen=True)
class Alerte:
    """Alerte : source, description, date (+ code interne d'identification)."""

    source: Acteur
    description: str
    date: datetime
    code: str = ""
