"""IHM : fenêtre principale de la station sol (diagramme de classes).

VERSION DE DÉPART : la fenêtre et sa mise en page. Les boutons contrôlent les
saisies et émettent leurs signaux, mais rien n'est encore relié : aucune
commande ne part, aucun message n'est reçu, rien n'est enregistré.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QMainWindow, QScrollArea, QTabWidget, QWidget,
)

from .icd import Acteur
from .panneau_commandes import PanneauCommandes
from .tableau_de_bord import TableauDeBord
from .vues import ConsoleInstrument, CourbesHK, VueJournal


class IHM(QMainWindow):
    """Interface de contrôle-commande du Système Profiler Ballon."""

    def __init__(self) -> None:
        super().__init__()
        self.panneauCommandes = PanneauCommandes()
        self.tableauDeBord = TableauDeBord()
        self._construire()

    def _construire(self) -> None:
        self.setWindowTitle("Station sol – Système Profiler Ballon (PGE)")
        self.resize(1500, 900)
        self.setMinimumSize(1180, 700)

        self.vueJournal = VueJournal()
        self.console = ConsoleInstrument()
        self.courbes = CourbesHK()
        self.courbes.selectionner(Acteur.PFP, "temperature_interne")
        self.onglets = QTabWidget()
        self.onglets.addTab(self.vueJournal, "Journal")
        self.onglets.addTab(self.console, "Données instrument")
        self.onglets.addTab(self.courbes, "Courbes des HK")
        self.tableauDeBord.installerOnglets(self.onglets)

        defilement = QScrollArea()
        defilement.setWidget(self.panneauCommandes)
        defilement.setWidgetResizable(True)
        defilement.setFrameShape(QScrollArea.NoFrame)
        defilement.setFixedWidth(320)

        centre = QWidget()
        disposition = QHBoxLayout(centre)
        disposition.setContentsMargins(10, 10, 10, 6)
        disposition.setSpacing(10)
        disposition.addWidget(defilement)
        disposition.addWidget(self.tableauDeBord, 1)
        self.setCentralWidget(centre)

        self._etatCompteurs = QLabel("Messages émis : 0   reçus : 0   rejetés : 0")
        self._etatDossier = QLabel("Session : non démarrée")
        self.statusBar().addPermanentWidget(self._etatCompteurs)
        self.statusBar().addPermanentWidget(self._etatDossier)
