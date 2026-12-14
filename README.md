# Station sol (SSD) — Système Profiler Ballon

IHM de la station sol du PGE, groupe Station sol & Communications. Elle pilotera un treuil et un instrument à travers le DPF, et affichera l'état du système.

```
SSD (ce dépôt)  <── UDP/IP ──>  DPF (nacelle, treuil)  <── radio ──>  PFP (instrument)
```

## État actuel

L'interface graphique est faite, et les commandes savent se coder et se décoder. La fenêtre s'ouvre, les saisies sont contrôlées, mais rien n'est relié : aucune commande ne part et aucun message n'est reçu.

| Fichier | État |
|---|---|
| `ssd/style.py`, `ssd/vues.py`, `ssd/panneau_commandes.py`, `ssd/tableau_de_bord.py` | Faits |
| `ssd/icd.py` | Fait : codes, tailles, listes des HK et des alertes |
| `ssd/ihm.py` | Mise en page faite ; branchements à écrire |
| `ssd/messages.py` | CRC, dates, trames et commandes faits ; HK, données de l'instrument et écart d'altitude à écrire |
| `ssd/alertes.py` | Objet `Alerte` fait ; gestion des alertes à écrire |
| `ssd/surveillance.py` | États faits ; surveillance à écrire |
| `ssd/__main__.py` | Ouvre la fenêtre ; lecture d'une configuration à écrire |

Restent aussi à créer : la liaison UDP, l'enregistrement dans des fichiers, la configuration et un simulateur du DPF et de la PFP.

## Installation

Python 3.10 ou plus récent.

```
python -m venv .venv
.venv\Scripts\activate          (Windows)     source .venv/bin/activate   (Linux, macOS)
pip install -r requirements.txt
```

## Lancer

```
python -m ssd                   ouvre la fenêtre
python -m pytest                lance les tests, sans écran
```

## Points de branchement de l'interface

| Sens | Méthode ou signal |
|---|---|
| L'opérateur demande une commande | Signal `PanneauCommandes.commandeDemandee(Commande)` |
| Une saisie est refusée | Signal `PanneauCommandes.saisieRefusee(str)` |
| État lu dans les HK, à côté des boutons | `PanneauCommandes.afficherEtatTreuil(str)`, `afficherEtatInstrument(str)` |
| HK et écart d'altitude reçus | `TableauDeBord.afficherHK(HK)`, `afficherEcartAltitude(float, date)` |
| Présence du DPF et de la PFP | `TableauDeBord.afficherPresenceDPF(etat)`, `afficherPresencePFP(etat)` |
| Alertes | `TableauDeBord.afficherAlerte(Alerte)`, `retirerAlerte(Alerte)` |
| État du port UDP | `TableauDeBord.afficherEtatLiaison(bool, str)` |
| Âge au-delà duquel l'écart est signalé ancien | Attribut `TableauDeBord.delaiPeremption`, en secondes (180 par défaut) |
| Dernier HK affiché de chaque source | Attribut `TableauDeBord.derniersHK` |
| Fichier d'enregistrement affiché dans l'onglet | `ConsoleInstrument.definirFichier(str)` |
| Heure et âges affichés | `TableauDeBord.rafraichir()`, à appeler chaque seconde |
| Onglets | `VueJournal.ajouter(date, categorie, texte)`, `ConsoleInstrument.ajouter(DonneeInstrument)`, `CourbesHK.ajouter(HK)` |

Catégories du journal : `COMMANDE`, `EVENEMENT`, `ALERTE`, `ERREUR`.

## Règles

- Le format des messages est dans `docs/ICD_messages_v0.md`. C'est une proposition, pas encore validée par les groupes DPF et PFP.
- `icd.py`, `messages.py`, `alertes.py`, `surveillance.py` et la liaison UDP ne dépendent pas de Qt.
- Les noms de classes, d'attributs et de méthodes suivent le diagramme de classes du groupe.
