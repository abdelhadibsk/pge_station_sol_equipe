"""Lancement de la station sol :  python -m ssd

VERSION DE DÉPART : ouvre la fenêtre, sans fichier de configuration.
"""

from __future__ import annotations

import sys

import pyqtgraph as pg
from PySide6.QtWidgets import QApplication

from . import style
from .ihm import IHM


def main() -> int:
    pg.setConfigOptions(antialias=True)
    application = QApplication(sys.argv[:1])
    application.setStyle("Fusion")
    application.setStyleSheet(style.FEUILLE)
    fenetre = IHM()
    fenetre.show()
    return application.exec()


if __name__ == "__main__":
    sys.exit(main())
