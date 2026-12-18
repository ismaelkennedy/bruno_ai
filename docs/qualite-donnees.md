# Qualité des données

Cette page explique comment les fichiers de Bruno ont été nettoyés, les choix que nous avons faits et ce que les données ne permettent pas de dire.

Les nombres ci-dessous décrivent le jeu de fichiers traité pour la démonstration. Ils ne garantissent
pas que les bases en ligne contiennent actuellement les mêmes données.

## Nos règles

1. Les fichiers d'origine ne sont jamais modifiés. Les scripts écrivent de nouveaux CSV.
2. Une valeur inconnue reste vide ou « inconnu ». Elle n'est jamais devinée.
3. Une donnée douteuse est gardée et signalée. C'est Bruno ou son comptable qui décide.
4. Un script s'arrête s'il rencontre un nom inconnu ou un total faux.

## Les fichiers traités

| Source | Script | Résultat |
|---|---|---|
| Référentiel | `referentiel.py` | 14 produits, 9 règles, 5 accords |
| Suivi des devis | `devis.py` | 98 lignes, 95 devis après retrait de 3 doublons |
| Tarifs personnels de Bruno | `tarifs.py` | 8 produits |
| Anciens devis PDF | `devis_pdf.py` | 5 devis, 15 lignes de produits |
| Planning | `planning.py` | 109 poses |
| Comptabilité | `compta.py` | 219 écritures |
| Factures scannées | `factures.py` | 6 factures, 19 lignes de produits |

Le suivi, le planning et la comptabilité ont été comparés ligne par ligne avec les originaux après le nettoyage : aucun écart de copie. Les totaux des PDF et des factures ont été recalculés, à 2 centimes près.

### Lecture des factures scannées

Les factures sont lues par un OCR gratuit, RapidOCR, qui tourne sur l'ordinateur. Le script refait ensuite les calculs de chaque facture. Si le texte est peu sûr, s'il manque une information ou si un total est faux, la facture est refusée et signalée.

Les 6 factures ont aussi été recopiées à la main pour contrôler l'OCR : les deux lectures sont identiques.

## Nos choix

### Statuts des devis

| Ce que Bruno écrit | Statut retenu |
|---|---|
| `signé`, `SIGNE`, `ok` | signé |
| `perdu`, `à refaire` | refusé |
| `envoyé`, sans relance notée | envoyé |
| `relancé 2x`, ou `envoyé` avec une relance notée | relancé |
| Case vide, avec une relance notée | relancé |
| `en attente` | à compléter |
| Case vide, sans relance | inconnu |

Dans la colonne « relance », Bruno écrit `2`, `oui` ou `x`. Nous supposons que les trois veulent dire que le client a été relancé. Le nombre de relances n'est pas conservé.

Quand le statut est inconnu, la remarque de Bruno permet parfois de proposer un statut (`statut_propose`). Bruno doit le confirmer.

### Dates

- 33 devis ont une date sans année. Nous avons mis 2026, l'année du fichier, et `annee_supposee` l'indique.
- Le planning donne une semaine et un jour. La date de pose est calculée avec le calendrier ISO 2026.
- Les 5 devis PDF n'ont pas de date.

### Doublons

- 3 lignes marquées « DOUBLON » répétaient un autre devis : elles sont retirées.
- 15 devis marqués « doublon ? » sont gardés et signalés, car rien ne prouve que ce sont des doublons.

### Noms

La table `correspondances` donne un seul nom à chaque client, fournisseur et produit. Nous n'avons pas relié Kpro à K-Line, car rien n'indique que c'est la même entreprise.

Cette table est créée par `correspondances.py`. Le script regroupe les noms qui ne diffèrent que par les majuscules, les accents ou la ponctuation. Les autres rapprochements sont décidés à la main dans `data/relations/decisions_noms.csv`. Les cas douteux ne sont pas fusionnés : ils sont listés dans `data/processed/noms_a_valider.csv`.

### Lien avec le référentiel

Les références de Bruno ne sont pas celles du référentiel. Dans `tarifs_perso`, chaque produit de Bruno est relié au produit du référentiel du même type :

| Produit de Bruno | Produit du référentiel | Lien |
|---|---|---|
| Fenêtre PVC 2 vantaux | `PVC-FEN-CONF-04` | même type |
| Porte-fenêtre PVC | `PVC-PORTE-FEN-05` | même type |
| Baie coulissante alu 240 | `KL-BAIE-ALU-02` (210 cm de large) | même type |
| Porte d'entrée alu | `KL-PORTE-ALU-03` | même type |
| Volet roulant électrique | `VR-ELEC-SOMFY-09` | même type |
| Fenêtre bois 2 vantaux | `BOIS-FEN-MELEZE-13` | à confirmer : Bruno ne précise pas le bois |
| Fenêtre alu 1 vantail | aucun | sans équivalent |
| Volet battant bois | aucun | sans équivalent |

Sur les 19 lignes de factures, 11 sont reliées, 4 sont à confirmer et 4 sont sans équivalent.

« Même type » ne veut pas dire « même produit » : le fournisseur et le prix sont différents. Ce lien ne doit pas servir à comparer les prix.

### Taux de signature

Il est calculé sur les devis signés ou refusés : 30 sur 43, soit 69,8 %. Les autres devis n'ont pas encore de réponse connue.

## Les problèmes trouvés

### À vérifier par Bruno

| Problème | Nombre |
|---|---|
| Devis sans taux de TVA | 20 |
| Devis au statut inconnu | 9 |
| Devis marqués « doublon ? » | 15 |
| Devis PDF à 5,5 % avec une attestation « NON FOURNIE » | 2 |
| Devis PDF dont la pose est notée « incluse ? » | 1 |
| Poses sans heures réelles | 17 sur 109 |
| Poses qui dépassent les heures prévues | 42 sur 92 connues |
| Jours où une personne est prévue sur deux poses | 6 |

Le numéro D2026-018 désigne deux devis : Mme Pasquier dans le suivi, la Mairie de Saint-Sylvain dans un PDF. Les devis PDF ont donc leur propre table.

Le nom des fichiers PDF ne correspond pas au client. Nous utilisons le nom écrit dans le devis.

### À vérifier par le comptable

| Problème | Nombre |
|---|---|
| Avoirs enregistrés au débit, comme des achats | 28 |
| Écritures de banque sans montant | 9 |
| Écritures de banque avec un débit et un crédit | 10 |
| Écritures de banque dont le sens semble inversé | 14 |

- Les 6 factures scannées ne se retrouvent pas dans la comptabilité, ni par numéro ni par montant.
- Une facture du 1er septembre 2026 porte la mention « payé chq 12/03 ».

### Dans le référentiel

- Le volet solaire a un coefficient de 0,22. La règle RGE-VOLET-04 demande plus de 0,22 : il n'y a pas droit. Nous avons compris que ce coefficient est le « Delta R » de la règle.
- Les règles `MAJ-*` affichent 5,5 % de TVA, mais elles changent seulement le temps de pose.
- La règle RGE-FEN-01 demande aussi un facteur solaire (Sw), absent du catalogue.
- Les accords fournisseurs sont des données de démonstration.

## Les limites

- **L'argent encaissé n'est pas fiable** : 33 des 48 écritures de banque sont à vérifier.
- **Le chiffre d'affaires signé est daté du devis**, car la date de signature n'est pas connue.
- **Le total facturé (408 199,30 €) dépasse les devis signés (157 238 € HT).** Les fichiers ne permettent pas d'expliquer cet écart.
- **La lecture des factures est testée sur 6 scans du même modèle.** Une facture présentée autrement sera sans doute refusée et devra être saisie à la main.
- **La remise des accords ne peut pas être vérifiée sur les factures** : leurs fournisseurs n'ont pas d'accord dans le référentiel. L'alerte compare donc les prix payés avec la liste de prix de Bruno.
- **Le planning s'arrête au 4 décembre 2026.** Après cette date, « chantiers de la semaine » montre la dernière semaine du planning.

## Les tests

```powershell
uv run --with-requirements src/pipeline/requirements.txt python -m pytest
```

Les tests vérifient les règles de nettoyage, le refus des devis et des factures faux, et la lecture des 6 scans par l'OCR. Sans le dossier `data/`, les deux tests qui en ont besoin sont ignorés. Les requêtes SQL ne sont pas couvertes : elles ont été essayées à la main sur une base de test.

## Relancer le nettoyage

Les fichiers de Bruno, dans `data/`, ne sont pas sur GitHub : il faut les demander à l'équipe et les placer dans le dossier `data/` du projet. L'adresse de la base se met dans un fichier `.env` (`DATABASE_URL`).

Avant de lancer ces commandes, vérifie que `DATABASE_URL` pointe vers une base de test que tu peux
modifier. Le chargement met les données à jour ; ne le lance pas sur une base partagée ou de
production sans accord.

```powershell
uv sync
uv pip install -r src/pipeline/requirements.txt
uv run python src/pipeline/referentiel.py
uv run python src/pipeline/devis.py
uv run python src/pipeline/devis_pdf.py
uv run python src/pipeline/correspondances.py
uv run python src/pipeline/tarifs.py
uv run python src/pipeline/planning.py
uv run python src/pipeline/compta.py
uv run python src/pipeline/factures.py
uv run python src/pipeline/load_sql.py
uv run python src/pipeline/load_graphe.py
```

Si un script signale un nom inconnu, il faut l'ajouter dans `data/relations/decisions_noms.csv`, puis relancer `correspondances.py`. Une ligne ajoutée directement dans `data/correspondances.csv` serait effacée au prochain lancement.
