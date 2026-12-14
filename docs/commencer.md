# Commencer à travailler

Ce tuto part du moment où la fenêtre s'ouvre et où les tests passent chez toi. Sinon, commence par la partie « Installation » du [README](../README.md).

## 1. Réunir les documents

| Document | Où | Pour quoi |
|---|---|---|
| `tickets/00_index.md` | Dossier `dossier_station_sol`, partagé avec l'équipe | La liste des tickets, leur ordre et ce qui est déjà fait |
| `tickets/SOL-XX_….md` | Idem | Ce qu'il y a à faire, ticket par ticket |
| `tests_fournis/SOL-XX/` | Idem | Les tests que ton code doit faire passer |
| `guide_git.pdf` | Idem | Les commandes git et la méthode de travail |
| [`ICD_messages_v0.md`](ICD_messages_v0.md) | Ce dépôt | Le format des messages, octet par octet |

Range `dossier_station_sol` **à côté** du dépôt, pas dedans. Les commandes plus bas supposent cette disposition :

```
PGE/
├── pge_station_sol_equipe/     le dépôt
└── dossier_station_sol/        les tickets, les tests fournis et le guide git
```

## 2. Découvrir l'interface (10 minutes)

Lance `python -m ssd`, puis essaie :

| Essai | Résultat |
|---|---|
| Consigne de distance `2500`, puis Envoyer | Refusée : la limite est 2000 m |
| Consigne `500`, puis Envoyer | « Consigne acceptée » : la saisie est valable, mais rien n'est encore envoyé |
| Bouton Descendre | Rien de visible : le bouton émet un signal que personne n'écoute encore |
| L'heure affichée en haut | Elle est en UTC, donc différente de celle de ta montre |

Faire vivre cette fenêtre, c'est le but des tickets.

## 3. Se repérer dans le code

| Pour comprendre… | Lire |
|---|---|
| Ce que les boutons demandent | `ssd/panneau_commandes.py` |
| Ce que la fenêtre affiche | `ssd/tableau_de_bord.py`, `ssd/vues.py` |
| Comment un message devient des octets | `ssd/messages.py`, avec l'ICD à côté |
| Les codes, les tailles et les listes de HK | `ssd/icd.py` |
| À quoi ressemble un bon test ici | `tests/test_crc_dates.py`, `tests/test_trame_commande.py` |

Vocabulaire : **SSD**, la station sol ; **DPF**, la nacelle avec le treuil ; **PFP**, la plate-forme qui porte l'instrument ; **HK** (*housekeeping*), le message d'état envoyé régulièrement par le DPF et la PFP.

## 4. Par où commencer

1. **SOL-01, tous ensemble.** La prise en main et la relecture de l'interface, en y ajoutant `ssd/messages.py`. Ses tests sont déjà dans le dépôt : ne pas les recopier.
2. **Puis un ticket chacun.** SOL-02, 03 et 04 sont déjà faits. Ces six tickets peuvent avancer en même temps :

| Ticket | Sujet | Taille |
|---|---|---|
| SOL-06 | Données de l'instrument et écart d'altitude | S |
| SOL-08 | Configuration dans un fichier | S |
| SOL-09 | Présence du DPF et de la PFP | S |
| SOL-11 | Enregistrement dans des fichiers CSV | S |
| SOL-05 | Coder et décoder les HK | M |
| SOL-07 | Échanges en UDP | M |

Pour un premier ticket, prends plutôt un S. SOL-05 débloque le plus de choses ensuite : ne le laissez pas traîner. SOL-05 et SOL-06 modifient tous les deux `ssd/messages.py` : prévenez-vous.

## 5. Ton premier ticket, pas à pas

Exemple avec SOL-09. Remplace le numéro, le nom de la branche et les fichiers par ceux de ton ticket.

**1. Prévenir l'équipe** que tu prends le ticket, et le lire jusqu'au bout.

**2. Partir d'un `main` à jour, sur une nouvelle branche.**

```
git switch main
git pull
git switch -c sol-09-surveillance
```

**3. Copier les tests du ticket, puis les lancer.**

Windows (PowerShell) :

```
Copy-Item -Recurse -Force ..\dossier_station_sol\tests_fournis\SOL-09\* .
python -m pytest tests/test_surveillance.py
```

Linux ou macOS :

```
cp -r ../dossier_station_sol/tests_fournis/SOL-09/. .
python -m pytest tests/test_surveillance.py
```

Ils échouent, et c'est normal : le code n'existe pas encore.

**4. Écrire le code par petites étapes**, en suivant celles du ticket. Relance les tests après chacune.

**5. Faire un commit dès qu'une étape marche.**

```
git status
git add ssd/surveillance.py tests/test_surveillance.py
git commit -m "SOL-09 Suit la présence du DPF et de la PFP"
```

**6. Vérifier que rien d'autre n'est cassé, puis pousser.**

```
python -m pytest
git push -u origin sol-09-surveillance
```

**7. Ouvrir une demande de fusion** (*pull request*) sur GitHub et demander une relecture à quelqu'un d'autre. On fusionne quand les tests passent et que la relecture est faite.

Le guide git explique chaque commande, et quoi faire en cas de conflit ou d'erreur.

## 6. Les règles qui évitent les ennuis

- Jamais de commit directement sur `main`.
- Un ticket, une branche, une personne.
- Un test fourni paraît faux ? On en parle avant de le modifier.
- Bloqué plus d'une demi-heure ? On demande. C'est plus rapide pour tout le monde.
- Tu dois pouvoir expliquer chaque ligne que tu proposes.
