# Station sol PGE — Documentation du projet

> **Ceci est l'objectif à atteindre, pas l'état de ce dépôt.** Le simulateur, l'option `--config`, les alertes et d'autres parties décrites ici restent à développer, ticket par ticket. Ce qui existe déjà est dans la partie « État actuel » du [README](../README.md) ; pour démarrer, voir [commencer.md](commencer.md).

Ce document décrit la station sol complète : à quoi elle sert, ce qu'elle sait faire, comment le code est organisé, ce qui est terminé et ce qu'on peut faire ensuite. Il peut servir de cible à quelqu'un qui développe une partie du projet.

État décrit : version 0.1.0, au 14/12/2026.

| Tu veux… | Va à |
|---|---|
| Comprendre le projet en cinq minutes | [1](#1-en-bref), [2](#2-le-système-autour), [3](#3-fonctionnalités) |
| Comprendre le code | [4](#4-architecture), [5](#5-comment-ça-marche), [6](#6-le-protocole) |
| Lancer, configurer, tester | [7](#7-le-simulateur), [8](#8-lancer-et-configurer), [9](#9-les-tests) |
| Savoir où on en est et quoi faire après | [10](#10-ce-qui-est-fait), [11](#11-défauts-connus), [12](#12-la-suite) |
| Modifier quelque chose | [13](#13-où-modifier-quoi) |

## 1. En bref

La station sol est une application de bureau en Python. Un opérateur y pilote un treuil et un instrument scientifique suspendus sous un ballon, et y surveille l'état de l'ensemble.

![La station sol face au simulateur, après une descente à 300 m](interface_en_service.png)

*La station sol face au simulateur (treuil accéléré, un HK par seconde) : la consigne de 300 m est atteinte, l'instrument est sous tension et une panne de froid a été provoquée.*

| | |
|---|---|
| Langage et bibliothèques | Python 3.10 ou plus, PySide6 (interface), pyqtgraph (courbes), pytest (tests) |
| Communication | UDP/IP avec le DPF, messages binaires protégés par un CRC |
| Taille | 2194 lignes pour la station sol, 485 pour le simulateur, 2948 pour les tests |
| État | Toutes les exigences IHM sont réalisées et essayées face à un simulateur. **Rien n'a encore été essayé sur le vrai réseau ni avec une vraie carte** |

## 2. Le système autour

```mermaid
flowchart LR
  OP([Opérateur]) <--> SSD
  subgraph SOL [Au sol]
    SSD["SSD<br/>station sol, PC"]
  end
  subgraph BORD [Sous le ballon]
    DPF["DPF<br/>nacelle et treuil"]
    PFP["PFP<br/>plate-forme et instrument"]
  end
  SSD <-- "UDP/IP" --> DPF
  DPF <-- "radio" --> PFP
```

| Sigle | Ce que c'est | Rôle |
|---|---|---|
| **SSD** | La station sol, ce projet | Envoie les commandes, affiche, enregistre |
| **DPF** | La nacelle qui porte le treuil | Déroule le fil, sert de relais vers la PFP, calcule l'écart d'altitude |
| **PFP** | La plate-forme suspendue au fil | Porte l'instrument, la batterie et le panneau solaire |
| **HK** | *Housekeeping* | Message d'état envoyé régulièrement par le DPF et la PFP |
| **GNSS** | Positionnement par satellite | Donne la position, l'altitude et la date |
| **ICD** | Document d'interface | Décrit le format des messages, octet par octet |

La SSD ne parle qu'au DPF. Tout ce qui concerne la PFP passe par lui, dans les deux sens.

**Le point le plus important à comprendre : il n'y a pas d'acquittement.** Quand la station sol envoie une commande, rien ne confirme qu'elle est arrivée. L'opérateur en voit l'effet dans le HK suivant, que le bord envoie juste après avoir exécuté la commande.

## 3. Fonctionnalités

### Piloter

| Fonction | Détail | Exigence |
|---|---|---|
| Descendre, monter | Jusqu'à 2000 m ou 0 m, ou jusqu'à un arrêt | EX-IHM-030 |
| Arrêter le mouvement | Gros bouton rouge ; le treuil s'arrête là où il est | EX-IHM-120 |
| Consigne de distance | De 0 à 2000 m ; toute autre saisie est refusée avec un message | EX-IHM-040, 110 |
| Instrument sous ou hors tension | Relayé à la PFP par le DPF | EX-IHM-050 |
| Commande à l'instrument | Texte ASCII avec fin de ligne au choix, ou octets en hexadécimal ; 235 octets au plus | EX-IHM-060 |

### Surveiller

| Fonction | Détail | Exigence |
|---|---|---|
| HK du DPF et de la PFP | Deux tableaux datés, valeurs hors seuil en rouge | EX-IHM-020 |
| Écart d'altitude | Valeur, courbe, comparaison à la consigne (tolérance ±5 m) | EX-IHM-090, 100 |
| Valeur ancienne signalée | Après 5 s en déplacement, ou après le délai de perte sinon | — |
| Présence du DPF et de la PFP | En attente, présent ou perdu ; perte déclarée après 3 périodes sans HK | EX-IHM-130, 140, EX-COM-130 |
| Alertes | Alertes du bord, valeurs hors seuil, pertes, port indisponible ; elles s'effacent seules quand la cause disparaît | EX-IHM-160 |
| Courbes | N'importe quel paramètre numérique des HK | — |

### Garder une trace

| Fonction | Détail | Exigence |
|---|---|---|
| Journal | Commandes, événements, alertes et erreurs, datés | EX-IHM-150 |
| Données de l'instrument | Fichier dédié, écrit au fil de l'eau | EX-IHM-070, 080 |
| Archive des HK | Un fichier pour le DPF, un pour la PFP | — |

## 4. Architecture

### 4.1 Quatre couches

Une couche n'utilise que celles du dessous. **Seule celle du haut dépend de Qt** : le reste se teste sans fenêtre, et le simulateur peut le réutiliser.

```mermaid
flowchart TB
  subgraph I ["Interface (Qt)"]
    IHM["IHM<br/>fenêtre, minuteries, aiguillage"]
    PC["PanneauCommandes<br/>boutons et saisies"]
    TDB["TableauDeBord<br/>HK, écart, voyants, alertes"]
    V["Vues<br/>journal, données, courbes"]
  end
  subgraph S ["Services"]
    SP["SurveillancePresence"]
    GA["GestionAlertes"]
    EN["enregistrement<br/>fichiers CSV"]
    CF["Configuration<br/>fichier .ini"]
  end
  subgraph L ["Liaison"]
    LE["LiaisonEthernet<br/>UDP non bloquant"]
  end
  subgraph M ["Protocole"]
    ME["messages<br/>codage, décodage, CRC"]
    IC["icd<br/>codes, tailles, tables des HK"]
  end
  I --> S --> L --> M
  ME --> IC
```

### 4.2 Les fichiers

| Fichier | Lignes | Rôle |
|---|---|---|
| `ssd/icd.py` | 197 | Toutes les constantes du protocole et **la liste des HK**, avec unités et seuils |
| `ssd/messages.py` | 340 | Les quatre types de messages : fabriquer une trame, la relire, la refuser si elle est abîmée |
| `ssd/liaison.py` | 115 | Envoyer et recevoir en UDP sans jamais bloquer |
| `ssd/surveillance.py` | 104 | Dire si le DPF et la PFP sont présents ou perdus |
| `ssd/alertes.py` | 90 | Tenir la liste des alertes actives, sans doublon |
| `ssd/config.py` | 48 | Lire le fichier `.ini` |
| `ssd/enregistrement.py` | 88 | Créer le dossier de session et écrire les fichiers CSV |
| `ssd/panneau_commandes.py` | 236 | Les boutons et les saisies, avec leurs contrôles |
| `ssd/tableau_de_bord.py` | 399 | Les voyants, l'écart d'altitude, les alertes, les tableaux de HK |
| `ssd/vues.py` | 157 | Les trois onglets : journal, données de l'instrument, courbes |
| `ssd/ihm.py` | 300 | La fenêtre principale : relie tout le reste |
| `ssd/style.py` | 73 | Couleurs et feuille de style |
| `ssd/__main__.py` | 40 | Le lancement : `python -m ssd` |
| `simulateur/` | 485 | Un DPF et une PFP simulés, avec des pannes à la demande |

### 4.3 Les classes

Les noms suivent le diagramme de classes du groupe.

```mermaid
classDiagram
  class IHM {
    +demarrer()
    +arreter()
    +envoyerCommande(Commande)
    +traiterMessage(Message)
    +journaliser(date, texte, categorie)
    +enregistrerDonnee(DonneeInstrument)
  }
  class PanneauCommandes {
    +commandeDemandee : signal
    +saisieRefusee : signal
    +verifierConsigne(d) bool
  }
  class TableauDeBord {
    +afficherHK(HK)
    +afficherEcartAltitude(valeur, date)
    +afficherAlerte(Alerte)
    +rafraichir()
  }
  class SurveillancePresence {
    +signalerReceptionHK(source)
    +verifierPeriode()
    +surChangement : rappel
  }
  class GestionAlertes {
    +alertesActives : liste
    +declencher(Alerte)
    +effacer(Alerte)
    +analyserHK(HK)
  }
  class Liaison {
    <<interface>>
    +envoyer(Message)
    +recevoir() Message
  }
  class LiaisonEthernet {
    +ouvrir()
    +fermer()
    +nbEmis
    +nbRecus
    +nbRejetes
  }
  class Message {
    +source
    +destinataire
    +type
    +coder() octets
    +decoder(trame)$ Message
  }
  IHM *-- PanneauCommandes
  IHM *-- TableauDeBord
  IHM *-- SurveillancePresence
  IHM *-- GestionAlertes
  IHM *-- LiaisonEthernet
  Liaison <|.. LiaisonEthernet
  LiaisonEthernet ..> Message
  Message <|-- Commande
  Message <|-- HK
  Message <|-- DonneeInstrument
  Message <|-- EcartAltitude
```

### 4.4 Les choix de conception

| Choix | Pourquoi |
|---|---|
| **Aucun thread dans l'IHM.** Deux minuteries suffisent | Pas de verrou, pas de donnée partagée, un comportement facile à tester |
| **Les modules ne se connaissent pas entre eux.** Le panneau émet un signal, la surveillance et les alertes appellent une fonction de rappel ; seule l'IHM les relie | Chacun se teste et se remplace seul |
| **Le format des messages est à un seul endroit**, `icd.py` et `messages.py` | Il n'est pas encore validé, donc il changera. L'affichage des HK, les courbes, les seuils et les fichiers se construisent à partir des tables de `icd.py` |
| **Une trame invalide est comptée, signalée et ignorée** | Un parasite ne doit jamais arrêter la réception |
| **Chaque ligne est écrite tout de suite dans le fichier** | Une fermeture brutale de l'application ne fait pas perdre ce qui est déjà reçu |
| **Toutes les dates sont en UTC** | Pas de confusion entre l'heure du PC et celle du GNSS |

## 5. Comment ça marche

### 5.1 Au démarrage

1. Lire les options et le fichier `.ini`. En cas d'erreur : un message, et le programme s'arrête.
2. Construire la fenêtre et relier les modules entre eux.
3. Créer le dossier de la session et ses quatre fichiers.
4. Ouvrir le port UDP. S'il est déjà pris, l'application démarre quand même, affiche « PORT FERMÉ » et lève une alerte.
5. Lancer les deux minuteries.

| Minuterie | Travail |
|---|---|
| Toutes les **20 ms** | Lire les messages arrivés, 200 au plus pour garder l'interface réactive |
| Toutes les **secondes** | Vérifier la présence du DPF et de la PFP, mettre à jour l'heure et l'âge des valeurs |

### 5.2 Le trajet d'une commande

```mermaid
sequenceDiagram
  actor O as Opérateur
  participant P as PanneauCommandes
  participant I as IHM
  participant L as LiaisonEthernet
  participant D as DPF
  O->>P: saisit 300 m, clique Envoyer
  P->>P: contrôle la saisie
  alt saisie refusée
    P-->>I: signal saisieRefusee
    I->>I: ligne ERREUR au journal
  else saisie acceptée
    P-->>I: signal commandeDemandee
    I->>L: envoyer(commande)
    L->>D: trame UDP
    I->>I: ligne COMMANDE au journal
    D-->>L: HK envoyé juste après l'exécution
    L-->>I: HK décodé
    I->>I: « État du treuil : ARRÊT → DESCENTE » au journal
  end
```

La dernière ligne est le seul compte rendu. Si le DPF n'est pas vu présent, la commande part quand même et l'IHM affiche un avertissement.

### 5.3 Le trajet d'un message reçu

La liaison décode la trame et la refuse si la taille, la version, le CRC ou l'en-tête est faux. L'IHM aiguille ensuite selon le type.

| Message | Ce que fait l'IHM |
|---|---|
| HK | Signale la réception à la surveillance, met à jour le tableau et les courbes, archive, analyse les alertes, puis journalise les changements d'état (treuil, instrument…) |
| Donnée instrument | L'écrit dans son fichier et l'affiche en hexadécimal et en ASCII |
| Écart d'altitude | Met à jour la valeur et la courbe. Une mesure déjà reçue est ignorée, pour ne pas paraître récente |
| Destiné à un autre, ou inattendu | Une ligne ERREUR au journal, rien d'autre |

### 5.4 La présence du DPF et de la PFP

```mermaid
stateDiagram-v2
  attente : EN ATTENTE
  present : PRÉSENT
  perdu : PERDU
  [*] --> attente
  attente --> present : premier HK
  attente --> perdu : 3 périodes sans HK
  present --> perdu : 3 périodes sans HK
  perdu --> present : un HK arrive
```

Les deux sont suivis séparément. Avec la période normale de 60 s, une perte est déclarée au bout de 180 s. Si le DPF se tait, les HK de la PFP n'arrivent plus non plus : elle finit donc affichée « PERDU » elle aussi, alors que son état réel est inconnu. C'est un [point à trancher](#121-à-décider-en-équipe).

### 5.5 Les alertes

Une alerte est reconnue par sa source et un code. La même cause ne crée donc jamais deux alertes.

| Code | Cause | Disparaît quand |
|---|---|---|
| `BORD:n` | Le bit `n` des alertes d'un HK est levé (défaut du treuil, radio perdue, instrument disjoncté, batterie faible, tampon plein) | Un HK de la même source arrive sans ce bit |
| `SEUIL:champ` | Une valeur sort des limites du cahier des charges | La valeur revient dans les limites |
| `PERTE` | 3 périodes sans HK | Un HK arrive |
| `PORT` | Le port UDP n'a pas pu être ouvert | Au redémarrage de l'application |

Seuils surveillés :

| Source | Grandeur | Limites |
|---|---|---|
| DPF | Tension d'alimentation | 10 à 35 V |
| DPF | Courant d'alimentation | 5 A au plus |
| DPF | Température de la carte | −40 à 60 °C |
| PFP | Tension de la batterie | 8 à 25 V |
| PFP | Température interne | −30 °C au moins |

### 5.6 L'écart d'altitude

C'est la différence entre l'altitude GNSS du DPF et celle de la PFP. Le **DPF** la calcule, la station sol l'affiche et la compare à la consigne en cours, lue dans les HK du DPF.

| Étiquette affichée | Condition, dans cet ordre |
|---|---|
| VALEUR ANCIENNE | Le DPF ou la PFP est perdu, ou la valeur a plus de 5 s en déplacement (plus que le délai de perte à l'arrêt) |
| DÉPLACEMENT EN COURS | Le treuil bouge |
| DANS LA TOLÉRANCE ±5 m | L'écart est à 5 m au plus de la consigne |
| HORS TOLÉRANCE ±5 m | Les autres cas |

### 5.7 Les fichiers produits

Un dossier par session dans `enregistrements/`, nommé d'après la date UTC de démarrage (`AAAAMMJJ_HHMMSS`).

| Fichier | Contenu |
|---|---|
| `journal.csv` | Date, catégorie (`COMMANDE`, `EVENEMENT`, `ALERTE`, `ERREUR`), texte |
| `donnees_instrument.csv` | Date GNSS, date de réception, nombre d'octets, octets en hexadécimal |
| `hk_dpf.csv`, `hk_pfp.csv` | Tous les HK reçus, une colonne par grandeur |

Séparateur « ; », nombres avec un point décimal, encodage UTF-8 : les fichiers s'ouvrent dans un tableur ou avec pandas.

## 6. Le protocole

Le détail octet par octet est dans [`ICD_messages_v0.md`](ICD_messages_v0.md). **C'est une proposition, pas encore validée par les groupes DPF et PFP.**

Tous les messages ont la même enveloppe, en gros-boutiste :

| Octets | 1 | 1 | 1 | 1 | 2 | 0 à 240 | 2 |
|---|---|---|---|---|---|---|---|
| Contenu | version | source | destinataire | type | longueur | données | CRC-16 |

Une trame fait donc 248 octets au plus : elle tient dans un seul paquet radio et le DPF peut la relayer telle quelle.

| Type | Sens | Données |
|---|---|---|
| 1 — Commande | SSD → DPF ou PFP | Code de la commande, un paramètre, et les octets destinés à l'instrument s'il y en a |
| 2 — HK | DPF ou PFP → SSD | Date, mesures, octet d'alertes (29 octets pour le DPF, 37 pour la PFP) |
| 3 — Donnée instrument | PFP → SSD | Date, puis 234 octets au plus, transmis sans les interpréter |
| 4 — Écart d'altitude | DPF → SSD | Date, valeur en mètres |

| Commande | Code | Pour |
|---|---|---|
| Descente, montée | 1, 2 | DPF |
| Consigne de distance | 3 | DPF |
| Arrêt | 4 | DPF |
| Instrument sous tension, hors tension | 5, 6 | PFP |
| Commande à l'instrument | 7 | PFP |

Exemple, une consigne de 500 m : `01 01 02 01 00 05 03 43 FA 00 00 9E B7`.

## 7. Le simulateur

Il remplace le DPF et la PFP, pour développer et tester sans matériel. Il tourne dans un second terminal et répond vraiment en UDP.

Il simule le treuil (1,5 m/s par défaut), les GNSS avec leur bruit, la radio, la passerelle du DPF, l'énergie et l'instrument. On provoque des pannes en tapant une commande :

| Commande | Effet | Ce qu'on doit voir dans l'IHM |
|---|---|---|
| `radio off` | Coupe la radio entre DPF et PFP | PFP perdue, et alerte radio remontée par le DPF |
| `eth off` | Le DPF ne répond plus | DPF et PFP perdus |
| `froid on` | PFP à −34 °C | Alerte de seuil |
| `cc on` | Court-circuit de l'instrument | Alerte du bord, instrument hors tension |
| `treuil off` | Défaut du treuil | Alerte du bord, arrêt |
| `etat`, `aide`, `quitter` | — | — |

`radio on`, `eth on`, `froid off`, `cc off` et `treuil on` rétablissent la situation.

**Sa limite** : il utilise le même code que la station sol pour coder les messages. Si ce code contenait une erreur, les deux se comprendraient quand même. D'autres tests comparent donc la station sol au logiciel embarqué, écrit en C séparément.

Ce n'est pas le logiciel embarqué : ses délais sont optimistes, car il ne simule ni le temps d'émission de la radio ni les pertes de messages.

## 8. Lancer et configurer

```
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

Sous Linux et macOS, l'activation est `source .venv/bin/activate`.

Puis, dans deux terminaux où l'environnement est activé :

```
python -m simulateur --vitesse 20
python -m ssd --config config_demo.ini
```

Avec le vrai DPF, seule la seconde commande change : `python -m ssd --config config.ini`.

| Réglage du `.ini` | Défaut | Sens |
|---|---|---|
| `adresse_dpf` | 172.20.4.10 | Où envoyer les commandes |
| `port_dpf` | 5001 | Port d'écoute du DPF |
| `port_ecoute` | 5000 | Port d'écoute de la station sol |
| `adresse_locale` | 0.0.0.0 | Interface réseau du PC ; 0.0.0.0 pour toutes |
| `periode_hk_s` | 60 | Période attendue des HK. **Doit être la même à bord** |
| `seuil_perte` | 3 | Périodes sans HK avant de déclarer la perte |
| `dossier` | enregistrements | Où créer les sessions |

Les adresses et les ports sont à confirmer avec le groupe DPF.

## 9. Les tests

```
python -m pytest
```

| Ce qui est testé | Comment |
|---|---|
| Messages, liaison, présence, alertes, configuration, fichiers | Chaque module seul, sans fenêtre. Les délais de perte utilisent une horloge simulée |
| Panneau et tableau de bord | Saisies et textes affichés, fenêtre invisible |
| IHM complète | Face au simulateur : fonctionnement normal, pannes, pertes et retours |
| Accord avec le logiciel embarqué | Trames de référence et constantes comparées au code C, puis IHM face au vrai code embarqué compilé pour PC |

Résultat au 14/12/2026 sous Windows 11 : **380 réussis, aucun échec**, et 25 essais marqués « échec attendu » qui décrivent les 9 défauts de la [section 11](#11-défauts-connus). Six des essais réussis ont besoin du programme embarqué compilé pour PC (`demo_pc`) ; sans lui, ils sont sautés : 374 réussis, 6 sautés.

## 10. Ce qui est fait

| Partie | État |
|---|---|
| Interface, commandes, affichage, alertes, journal, enregistrements | Fait et testé |
| Protocole | Fait et testé, accord vérifié avec le code C embarqué. **Format à valider avec les groupes DPF et PFP** |
| Simulateur | Fait |
| Exigences EX-IHM-010 à 160 et EX-COM-130 | Réalisées |
| 9 défauts hors de l'usage normal | Connus, pas encore corrigés |

**Jamais essayé :**

- le vrai réseau : tout a tourné sur un seul PC ;
- une vraie carte DPF ou PFP ;
- une session longue (24 h) : taille des fichiers et mémoire ne sont pas mesurées ;
- macOS. Sous Linux, la suite actuelle est à rejouer.

## 11. Défauts connus

Aucun ne gêne l'usage normal. La colonne de droite est le comportement à atteindre.

| N° | Aujourd'hui | Attendu |
|---|---|---|
| D1 | Une trame trop longue est acceptée si son CRC est juste | Refuser toute trame de plus de 248 octets |
| D2 | Un port hors de 0 à 65535 dans le `.ini` fait planter l'application | Un message clair au lancement |
| D3 | La période des HK accepte `nan` et `inf` | Exiger un nombre fini, plus grand que 0 |
| D4 | Un `.ini` mal formé, ou enregistré avec un BOM, affiche une trace Python | Accepter le BOM, et un message clair sinon |
| D5 | Certaines erreurs de codage d'un HK ne deviennent pas une `ErreurMessage` | Toujours une `ErreurMessage` |
| D6 | Déclarer perdu un acteur non surveillé marque la PFP perdue | L'ignorer |
| D7 | Latitude et longitude archivées avec 5 décimales, soit environ 1 m | 7 décimales, la précision reçue |
| D8 | « VALEUR ANCIENNE » peut rester affiché si aucun HK du DPF n'est arrivé | L'effacer quand la valeur redevient récente |
| D9 | Un message traité après l'arrêt écrit dans un fichier fermé | L'ignorer sans erreur |

D7 fait perdre de l'information : à corriger avant tout essai dont on veut garder les fichiers.

## 12. La suite

### 12.1 À décider en équipe

Ces choix touchent le protocole ou les exigences. Ils sont à trancher avant d'aller plus loin sur ces points.

| Sujet | La question | Pistes |
|---|---|---|
| **Acquittement** | Une commande perdue est notée « envoyée » et personne ne le sait. C'est le principal risque | Numéro de séquence et accusé de réception, ou alerte quand le HK suivant ne montre pas l'effet attendu |
| Format des messages | Liste des HK, adresses, ports, alertes | Valider l'ICD avec les groupes DPF et PFP |
| PFP quand le DPF est perdu | Affichée « PERDU » alors qu'on n'en sait rien | Ajouter un état « INCONNU » |
| Perte pendant un déplacement | 180 s pour voir une perte, soit 270 m de fil à 1,5 m/s | Délai plus court en déplacement, arrêt automatique à bord |
| Origine des messages | Toute machine du réseau peut envoyer de faux HK | N'accepter que l'adresse du DPF, ou l'admettre sur un réseau fermé |

### 12.2 À faire ensuite

Dans l'ordre conseillé :

1. Corriger D7, D4, D2, D3 et D1, puis les quatre autres.
2. Essayer entre deux PC reliés par un câble, avec les vraies adresses.
3. Essayer avec une vraie carte DPF.
4. Faire tourner une session de 24 h et mesurer fichiers et mémoire.
5. Rejouer les tests sous Linux.

### 12.3 Améliorer

| Amélioration | Intérêt |
|---|---|
| Retenter l'ouverture du port UDP chaque seconde | Ne plus devoir relancer l'application |
| Avertir si une clé du `.ini` est inconnue | Une faute de frappe passe aujourd'hui en silence |
| Griser les alertes d'un sous-système perdu | Elles ne sont plus à jour |
| Signaler un bit d'alerte ou un code d'état inconnu | Détecter un bord plus récent que le sol |
| Simuler les pertes de messages et le temps d'émission radio | Des essais plus proches de la réalité |

### 12.4 Idées pour plus tard

Rien n'est décidé ici : ce sont des pistes à discuter.

- Relire une session enregistrée dans l'interface, pour analyser un vol après coup.
- Fournir un exécutable Windows, sans installer Python.
- Régler les seuils d'alerte dans le `.ini`.
- Afficher la qualité de la liaison : HK attendus et non reçus, évolution du niveau radio.
- Afficher la position du ballon sur une carte.
- Décoder les données de l'instrument, quand leur format sera connu.

## 13. Où modifier quoi

| Pour… | Modifier |
|---|---|
| Ajouter ou changer un HK, une unité, un seuil | La table de `ssd/icd.py`, et l'ICD. Affichage, courbes, alertes et fichiers suivent. Le simulateur et le bord doivent envoyer la même chose |
| Ajouter une alerte du bord | `ALERTES_BORD` dans `ssd/icd.py` |
| Ajouter une commande | `TypeCommande`, son destinataire et son libellé dans `ssd/icd.py`, puis un bouton dans `ssd/panneau_commandes.py` |
| Ajouter un type de message | `TypeMessage` dans `ssd/icd.py`, une classe dans `ssd/messages.py`, son traitement dans `IHM.traiterMessage` |
| Changer l'enveloppe des trames | `ssd/messages.py`, et le logiciel embarqué en même temps |
| Remplacer UDP par autre chose | Une classe avec `envoyer` et `recevoir`, comme `LiaisonEthernet` |
| Ajouter un onglet | `ssd/vues.py`, puis `IHM._construire` |
| Changer les couleurs | `ssd/style.py` |
| Ajouter une panne simulée | `Simulateur.commander` dans `simulateur/simulateur.py` |

Après chaque changement, lancer `python -m pytest`. Si le protocole change, mettre à jour l'ICD et prévenir les groupes DPF et PFP.

## 14. Lien avec les tickets

Pour ceux qui développent la station sol étape par étape, voici ce que chaque ticket ajoute.

| Tickets | Ce qu'ils construisent | Sections |
|---|---|---|
| SOL-01, 02 | Interface relue et testée | 3 |
| SOL-03 à 06 | `messages.py`, tout le protocole | 6 |
| SOL-07 | `liaison.py` | 5.3 |
| SOL-08 | `config.py` et les fichiers `.ini` | 8 |
| SOL-09 | `surveillance.py` | 5.4 |
| SOL-10 | `alertes.py` | 5.5 |
| SOL-11 | `enregistrement.py` | 5.7 |
| SOL-12 à 15 | Le simulateur et ses pannes | 7 |
| SOL-16 à 19 | `ihm.py` : tout relier | 5.1 à 5.6 |
| SOL-20, 21 | Essais de bout en bout et validation | 9 |

Les tickets font foi pour le détail : ils demandent déjà les comportements attendus de la section 11.
