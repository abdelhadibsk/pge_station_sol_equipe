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

**L'objectif à atteindre** (fonctionnalités, architecture, fonctionnement) est décrit dans [docs/documentation_projet.md](docs/documentation_projet.md).

## Installation

À faire une seule fois. Il faut :

| Outil | Remarque |
|---|---|
| [Git](https://git-scm.com) | Options par défaut |
| [Python](https://www.python.org/downloads/) 3.10 ou plus récent | Sous Windows, cocher « Add python.exe to PATH » à l'installation |
| Environ 1 Go libre | Les bibliothèques sont téléchargées dans le dossier `.venv` |

Le dépôt est privé : il faut d'abord accepter l'invitation GitHub reçue par mail.

**1. Récupérer le projet**

```
git clone https://github.com/abdelhadibsk/pge_station_sol_equipe.git
cd pge_station_sol_equipe
```

**2. Créer l'environnement Python et l'activer**

Windows (PowerShell) :

```
python -m venv .venv
.venv\Scripts\activate
```

Linux ou macOS :

```
python3 -m venv .venv
source .venv/bin/activate
```

Le terminal affiche alors `(.venv)` au début de la ligne.

**3. Installer les bibliothèques** (PySide6 pour l'interface, pyqtgraph pour les courbes, pytest pour les tests)

```
python -m pip install -r requirements.txt
```

## Lancer

Dans chaque nouveau terminal, se placer dans le dossier du projet et réactiver l'environnement (`.venv\Scripts\activate`, ou `source .venv/bin/activate`). Ensuite :

```
python -m ssd
```

La fenêtre s'ouvre. Pour l'arrêter, fermer la fenêtre.

![Fenêtre de la station sol au démarrage](docs/interface.png)

Au point où en est le projet, il est normal que tout reste « EN ATTENTE » et que les boutons n'aient pas d'effet visible.

```
python -m pytest
```

Les tests se lancent sans ouvrir de fenêtre. Ils doivent tous passer.

### Si ça coince

| Message ou symptôme | Solution |
|---|---|
| `running scripts is disabled on this system` (« l'exécution de scripts est désactivée ») | PowerShell bloque l'activation. Taper une seule fois `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, répondre oui, puis réactiver |
| `python` est introuvable, ou ouvre le Microsoft Store | Python n'est pas installé, ou pas dans le PATH : relancer son installateur et cocher « Add python.exe to PATH », puis ouvrir un nouveau terminal |
| `No module named 'pyqtgraph'`, `'PySide6'` ou `pytest` | L'environnement n'est pas activé (pas de `(.venv)` dans le terminal), ou l'étape 3 n'a pas été faite |
| `No module named ssd` | Le terminal n'est pas dans le dossier `pge_station_sol_equipe` |
| `git clone` répond `Repository not found` | Invitation GitHub pas encore acceptée, ou connexion avec un autre compte |
| Ubuntu ou Debian : `ensurepip is not available`, ou `Could not load the Qt platform plugin "xcb"` | `sudo apt install python3-venv libxcb-cursor0` |

## Commencer à travailler

Le projet se lance chez toi ? La suite est dans **[docs/commencer.md](docs/commencer.md)** : découvrir l'interface, choisir un ticket et le mener de la branche à la fusion.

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
