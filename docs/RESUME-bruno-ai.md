# Archive de passation — état du projet au 17 décembre 2026

> Ce document est une ancienne note de travail. Les branches, tâches restantes, commandes et
> consignes ci-dessous ne décrivent pas forcément le projet actuel. Pour installer ou comprendre
> la version actuelle, commencer par [README.md](../README.md) et les guides de ce dossier.

---

## 1. Le projet en bref

- **Hackathon HETIC MD5**, à rendre le **vendredi 18 décembre 2026**. Il faut fournir :
  - une URL publique de l'application ;
  - le dépôt GitHub avec un README (architecture, comment lancer, limites) ;
  - une vidéo de 10 minutes.
- **Le client fictif :** Bruno, menuisier (Ateliers Michel). L'outil l'aide à suivre ses devis, voir ses alertes et préparer un **pré-devis** à partir de la note d'un commercial.
- **Le dépôt :** `ismaelkennedy/bruno_ai` sur GitHub. En local, il se trouve dans `~/Documents/projets/bruno_ai`.

### L'équipe et ce que chacun a fait

| Personne | Compte GitHub | Rôle |
|---|---|---|
| **Melissa** (moi) | — | **API FastAPI** (back) et toute la logique du pré-devis |
| Rim | RIM1967 | Données et SQL : pipeline de nettoyage, `schema.sql`, `dashboard.sql`, `alertes.sql` |
| Kennedy | ismaelkennedy | Front React/Vite (Vercel), propriétaire du dépôt |
| Elyas | lsayah | Graphe Neo4j (`load_graphe.py`) et RAG ou agent pré-devis (`src/backend/app/rag/rag.py`, première version de `pre_devis.py`) |

---

## 2. Les règles de travail (à respecter absolument)

1. **Claude ne fait jamais de `git commit` ni de `git push`**, et n'ouvre jamais de PR. Il me donne les commandes, je les lance moi-même, pour ne pas avoir de mention de Claude sur GitHub. Aucune ligne « Co-Authored-By » ni aucune mention de Claude dans les commits ou les descriptions de PR.
2. **Jamais de `git add .`** : toujours ajouter les fichiers un par un.
3. **Ne jamais committer ni afficher `.env`.** Il contient `DATABASE_URL` (Supabase, avec mot de passe), les identifiants Neo4j et la clé Claude.
4. **Ne pas ajouter** `docs/*.pdf`, `docs/*.docx`, ni `tests/neo4j_test.py` : ils restent en local.
5. **Ne pas modifier les fichiers de Rim** (`schema.sql`, `dashboard.sql`, `alertes.sql`, le pipeline). Mes ajouts SQL vont dans mes propres fichiers.
6. Consignes d'Elyas : ne pas désactiver la vérification SSL, ne pas utiliser `neo4j+ssc`, ne pas relancer `load_graphe.py`, ne pas lancer d'appel payant à Claude sans mon accord.
7. Avant chaque étape, Claude m'explique ce qu'il fait, pourquoi, et ce qui manque.

---

## 3. État de Git

- **Branche de travail :** `fix/contrat-api`. **PR ouverte : `fix/contrat-api` → `dev`.** Elle contient tout mon travail, en 9 commits :
  1. `fix : format de l'API aligné sur les écrans du front`
  2. `feat : génération automatique des correspondances de noms`
  3. `feat : extraction par regex des notes de chantier et majorations du graphe`
  4. `feat : calcul de la TVA par ligne et totaux du pré-devis`
  5. `feat : pose chiffrée et comparée au forfait de Bruno, Neo4j en HTTPS`
  6. `feat : chiffre d'affaires facturé par mois dans le tableau de bord`
  7. `feat : client reconnu dans la note et questions regroupées`
  8. `feat : routes pré-devis, décision et référentiel avec enregistrement en base`
  9. `chore : déploiement de l'API sur Render`
- La branche `feat/api-pre-devis` était un doublon : on peut la supprimer.
- `dev` contient déjà les travaux de toute l'équipe (PR #33 à #38).
- **À faire :** mettre à jour la description de la PR (texte en section 9), la faire relire, puis merger.

---

## 4. Architecture

```
Notes du commercial ─┐
                     ▼
            ┌─────────────────────┐      ┌───────────────────────────┐
Front React │  API FastAPI        │─────▶│ PostgreSQL (Supabase)     │ données de Bruno
(Vercel) ──▶│  src/backend/app/main.py│      │ + tables pre_devis        │ + pré-devis enregistrés
            │                     │─────▶│ Neo4j Aura (graphe)       │ règles TVA, majorations,
            │                     │      │                           │ produits, temps de pose
            │                     │─────▶│ Claude (Anthropic)        │ choix des produits,
            └─────────────────────┘      └───────────────────────────┘ questions au référentiel
```

### Les routes de l'API (toutes au format de `src/frontend/src/types/api.ts`)

| Route | Rôle |
|---|---|
| `GET /sante` | Vérifie que l'API et la base répondent |
| `GET /dashboard` | Taux de signature, devis en cours, CA signé par mois, **CA facturé par mois**, devis à vérifier, chantiers de la semaine, devis récents, limites |
| `GET /alertes` | Les 7 listes d'alertes au format du front |
| `GET /alertes/liste` | Les mêmes alertes, enrichies avec gravité, titre et message |
| `POST /pre-devis` | Note → pré-devis chiffré, **enregistré** en brouillon |
| `POST /pre-devis/{id}/decision` | Bruno valide (avec ses corrections) ou rejette |
| `POST /referentiel/question` | Question en français → réponse et sources tirées du graphe |

### Les fichiers principaux

- **API :** `src/backend/app/main.py`, `db.py` (connexions, lecture seule pour `lire`, transaction pour `ecrire`, `migrer()` au démarrage), `routes/` et `schemas/`.
- **SQL :** `src/backend/sql/api.sql` (devis récents, CA facturé) et `src/backend/sql/pre_devis.sql` (tables du pré-devis, créées automatiquement au démarrage). Les fichiers de Rim ne sont pas touchés.
- **Pré-devis :** `src/backend/app/agent/`
  - `extraction.py` : regex sur la note (âge, étage, ascenseur, quantités, usage, dimensions, RAL, budget, doutes « ?? »), et **reconnaissance du client** parmi ceux de la base ;
  - `pre_devis.py` : l'enchaînement complet ;
  - `tva.py` : l'arbre de décision de la TVA ;
  - `chiffrage.py` : pose, majorations en euros, TVA en euros, totaux, comparaison avec le forfait.
- **RAG :** `src/backend/app/rag/rag.py` (Elyas, complété) et `src/backend/app/rag/referentiel.py` (questions au référentiel).
- **Pipeline :** `src/pipeline/correspondances.py` génère `correspondances.csv` (rapprochement des noms). Les décisions manuelles sont dans `data/relations/decisions_noms.csv`.
- **Déploiement :** `render.yaml`.
- **Tests :** `tests/`. **115 tests passent, 1 est ignoré.**

---

## 5. Le pré-devis : comment ça marche, étape par étape

1. **Les regex lisent la note** : sûr, gratuit, vérifiable. Chaque information est rendue avec l'extrait de la note d'où elle vient. Si rien n'est trouvé, la valeur reste vide.
2. **Le client est reconnu** en cherchant les noms des clients de la base dans la note : « Tilleuls » donne « SCI Les Tilleuls ». Un client inconnu devient une question, jamais un nom inventé.
3. **Claude choisit les produits de Bruno.** Il reçoit la note et les informations sûres, et ne peut choisir que parmi les 8 codes de ses tarifs. C'est son seul rôle dans le pré-devis.
4. **Comparaison regex ↔ Claude** : un désaccord sur une quantité, un âge, un ouvrage oublié ou un chantier mixte devient une **question pour Bruno**.
5. **Les prix** viennent des tarifs de Bruno (table `tarifs_perso`).
6. **La pose** = temps de pose × quantité × taux horaire, lus dans le graphe. S'y ajoutent les **majorations** du chantier : +15 % étage sans ascenseur, +25 % dépose totale, +10 % hyper-centre. Les pourcentages s'additionnent.
7. **Le forfait de Bruno** (780 € sur 3 de ses 4 devis, lu dans la table `devis_pdf`) est comparé à l'estimation, en heures et en euros.
8. **La TVA**, par un arbre de décision dans le code, sans IA :
   - agencement ou local professionnel → **20 %** ;
   - âge ou usage inconnu → **pas de taux**, question ;
   - logement de moins de 2 ans → **20 %** ;
   - logement de plus de 2 ans avec un produit qui respecte le seuil du graphe (Uw, Ud ou Delta R) → **5,5 %**, sinon **10 %** ;
   - **jamais 5,5 % sans preuve de performance** ;
   - chantier mixte → pas de taux, avec les deux possibilités indiquées.
9. **Les totaux** : fourniture, pose, total HT, TVA ventilée par taux, TTC. **Jamais de faux total** : si une valeur manque, le TTC reste vide.
10. **L'enregistrement** : le brouillon complet est gardé en JSON, avec les lignes proposées. À la validation, les lignes de Bruno sont enregistrées à côté, et la pose est recalculée si la quantité change.

### Vérifications faites sur les vraies données (sans Claude)
- **SQL local :** chiffres identiques à Supabase (95 devis, 109 poses, 219 écritures…).
- **Dashboard :** signature 30/13/43/95, taux 69,8 %, CA facturé 408 199,30 €.
- **Alertes :** 5 / 35 / 2 / 42 / 12 / 4 / 4.
- **Graphe Neo4j :** les 9 règles, les seuils et les temps de pose sont bien lus. 6 produits passent à 5,5 %, les 2 sans référence restent à 10 %.
- **Parcours complet dans l'API**, avec Claude remplacé par une réponse fixe : note Gaudin → client reconnu → 3 lignes à 5,5 % → TTC 5 448,55 € → Bruno passe à 4 volets → validé, TTC 6 086,82 € → deuxième décision refusée (409).

---

## 6. Problèmes de réseau (déjà résolus, à connaître)

- **Le Wi-Fi de l'école (« SMPR ») bloque les ports 5432 et 6543 (Supabase) et 7687 (Neo4j bolt)**, et intercepte le HTTPS. Le code n'y est pour rien.
- **Solutions mises en place :**
  - **Base locale Docker (secours seulement)** : on travaille sur Supabase (adresse du `.env`). Le conteneur `bruno-db` (postgres:17, port 5433) n'est qu'une copie de secours pour un réseau qui bloque Supabase (Wi-Fi de l'école) : ce qui y est enregistré n'est pas dans Supabase. Lancement : `docker start bruno-db`, puis préfixer les commandes avec `DATABASE_URL=postgresql://postgres:bruno-local@localhost:5433/postgres`. Ce mot de passe n'est valable que pour la base Docker locale.
  - **Neo4j en HTTPS** : `NEO4J_ACCES=https` dans `.env` (port 443).
  - **`truststore`** : Python utilise les certificats du système. La vérification SSL reste active.
- **Sur un autre PC ou un autre réseau**, si les ports sont ouverts, Supabase marche directement avec le `.env` normal.

---

## 7. Comment lancer et tester

```bash
# Dépendances (uv est le gestionnaire du projet ; s'il manque : brew install uv)
uv sync

# Tous les tests (gratuit, sans base ni modèle d'IA)
uv run --with-requirements src/pipeline/requirements.txt python -m pytest

# Vérifier la connexion au graphe Neo4j (à la main)
uv run python tests/verifier_neo4j.py

# L'API (http://localhost:8000/docs pour essayer les routes)
uv run uvicorn backend.app.main:app --reload

# L'extraction par regex seule (gratuit)
uv run python -m backend.app.agent.extraction data/05-Notes-de-chantier/*.txt

# Essai réel du pré-devis (un appel au modèle par note : Ollama en local, sinon Groq)
uv run python -m backend.app.agent.pre_devis data/05-Notes-de-chantier/note_01.txt
```

**Variables de `.env`** (noms seulement, le modèle est dans `.env.example`) : `DATABASE_URL`, `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`, `NEO4J_ACCES` (https), `LLM_PROVIDER` (auto), `OLLAMA_MODEL` (`qwen2.5vl:7b`), `GROQ_API_KEY`, `FRONT_ORIGINS`.

Le dossier `data/` n'est pas dans Git : il faut copier les fichiers bruts et les notes de chantier sur l'autre PC.

---

## 8. Ce qui reste à faire (par priorité)

| # | Tâche | Qui | Détail |
|---|---|---|---|
| 1 | **Clé Claude dans `.env` et essai réel** | Melissa | La clé vient de console.anthropic.com → API Keys. Une clé existante ne se réaffiche pas : la recopier depuis l'autre PC ou en créer une nouvelle. C'est le **seul maillon jamais testé en vrai**. |
| 2 | **Merger la PR `fix/contrat-api` → `dev`** | Équipe | Mettre à jour la description d'abord (section 9) |
| 3 | **Brancher le front** | Kennedy et Melissa | `src/frontend/.env.local` : `VITE_USE_MOCKS=false` et `VITE_API_URL=http://localhost:8000`. Node doit être installé (`brew install node`). Tester : note → pré-devis → validation dans l'appli. |
| 4 | **Déployer l'API sur Render** | Melissa | render.com → New → Blueprint → dépôt `bruno_ai`. Saisir les secrets dans Render : `DATABASE_URL` Supabase, Neo4j, clé Claude, `FRONT_ORIGINS` = l'adresse Vercel. Vérifier `/sante`. La version gratuite s'endort : ouvrir `/sante` avant la démo. |
| 5 | **Front en ligne (Vercel)** | Kennedy | `VITE_API_URL` = l'adresse Render |
| 6 | **README** | Équipe | Architecture, comment lancer, **limites** (section 10) |
| 7 | **Vidéo de 10 minutes** | Équipe | Messages forts en section 11 |
| 8 | Plus tard, hors délai | — | Photo dans le pré-devis (Claude lit les images, aucun modèle à ajouter), dictée vocale dans le front (Web Speech API, gratuit), nœud Chantier dans le graphe après validation, `pdfplumber` et `rapidocr` à ajouter au `pyproject.toml` (Rim) |

### Messages à envoyer
- **Kennedy :** toutes les routes du front existent. Il peut mettre `VITE_USE_MOCKS=false`. Le pré-devis renvoie aussi `totaux`, `pose_ht`, `pose_vs_forfait`, `majorations`, `client_detail`, et `avertissements` à la validation, à afficher s'il le veut. L'usage « mixte » n'existe pas dans ses types : le pré-devis envoie quand même logement, local ou inconnu.
- **Elyas :** j'ai complété `pre_devis.py` (regex, comparaison, pose, TVA, client, questions regroupées) et `rag.py` (accès HTTPS en option, `truststore`, lecture des clients et du forfait), et créé `rag/referentiel.py`. J'ai adapté un de ses tests : la TVA n'est plus toujours vide, mais reste vide si la règle manque dans le graphe.
- **Rim :** les tables du pré-devis sont dans `src/backend/sql/pre_devis.sql`, son `schema.sql` n'est pas touché. Le CA mensuel est calculé sur le journal des ventes, parce que la banque est inexploitable (7 virements clients propres sur 18). Il y a le script `src/pipeline/correspondances.py`. Il faut confirmer « FENÊTRALU SAS → FenêtrAlu » dans `decisions_noms.csv`.

---

## 9. Texte de la PR (description à mettre à jour sur GitHub)

> **Titre :** API complète : dashboard, alertes, pré-devis, décision et référentiel
>
> - `/dashboard` et `/alertes` au format du front, avec en plus le CA facturé par mois.
> - Pré-devis : lecture de la note (regex + Claude), client reconnu dans la base, prix de Bruno, pose comparée à son forfait, majorations et TVA tirées du graphe, totaux HT/TTC. Chaque doute devient une question pour Bruno.
> - `POST /pre-devis`, `POST /pre-devis/{id}/decision` et `POST /referentiel/question`, avec enregistrement en base. Les tables sont dans un fichier séparé, le schéma existant n'est pas modifié.
> - `correspondances.csv` généré par script, Neo4j accessible en HTTPS, fichier de déploiement Render.
>
> 115 tests passent.

---

## 10. Limites à écrire dans le README (honnêtes)

- **Performance des produits** : les produits de Bruno sont rapprochés d'un produit du référentiel de « même type », pas du même produit. La TVA réduite doit donc être justifiée par la fiche technique, et le pré-devis le demande. Le facteur solaire Sw des fenêtres n'est pas dans le graphe.
- **Pose** : estimée avec les temps du référentiel. Bruno applique un forfait (souvent 780 €) : l'outil compare les deux et Bruno choisit. 2 produits (`FEN-ALU-1V`, `VB-BOIS`) n'ont pas de temps de pose : une question est posée.
- **CA « encaissé »** : c'est le CA facturé, issu du journal des ventes. Les virements bancaires sont trop incomplets.
- **CA signé** : rangé au mois du devis, parce que la date de signature n'est pas connue.
- **Majorations** : leurs pourcentages s'additionnent. C'est un choix simple et explicable.
- **Référentiel** : petit (28 éléments), envoyé en entier à Claude. S'il grossit, il faudra d'abord filtrer.
- **Accords fournisseurs** : ce sont des données de démo.
- **Rapprochement des noms** : décisions manuelles dans `decisions_noms.csv`, et cas douteux listés dans `noms_a_valider.csv`.
- **Hébergement gratuit** : Render met l'API en veille, d'où une première requête lente.

## 11. Messages forts pour la vidéo

- **« L'IA ne décide rien qui compte »** : Claude choisit seulement les produits. Prix, pose, TVA et majorations viennent de la base et du graphe, avec leur source (`RGE-BAIE-02`, `MAJ-CHNT-ACCES-08`…).
- **« Jamais de faux chiffre »** : une information manque, alors c'est une question à Bruno, pas une invention.
- **« Regex + IA, comparés »** : la note Pasquier dit 4 fenêtres ; si Claude en propose 3, Bruno voit l'écart.
- **« Le forfait de pose n'est pas proportionnel »** : sur les petits chantiers Bruno facture trop cher, sur les gros il perd de l'argent. L'outil chiffre l'écart.
- **« Humain dans la boucle »** : Bruno corrige et valide. Les lignes proposées et validées sont gardées côte à côte, et rien n'est envoyé au client.

---

## 12. PROMPT À COLLER DANS MA PROCHAINE CONVERSATION CLAUDE (autre PC)

```
Salut. Je suis Melissa, étudiante HETIC (hackathon MD5, rendu le vendredi 18/12/2026).
Je reprends sur un autre PC le projet "Copilote de Bruno" : dépôt GitHub ismaelkennedy/bruno_ai.
Lis d'abord le fichier RESUME-bruno-ai.md que je te joins : il décrit tout ce qui a été fait.

Mon rôle : l'API FastAPI (back) et la logique du pré-devis.
Rim = données/SQL, Kennedy = front React (Vercel), Elyas (compte lsayah) = graphe Neo4j et RAG.

RÈGLES À RESPECTER ABSOLUMENT :
- Tu ne fais JAMAIS de git commit, git push ni de PR toi-même. Tu me donnes les commandes et je les lance.
  Aucune mention de Claude ni de "Co-Authored-By" dans les commits ou les PR.
- Jamais "git add ." : les fichiers un par un.
- Ne jamais afficher ni committer .env (mots de passe Supabase et Neo4j, clé Claude).
- Ne pas ajouter docs/*.pdf, docs/*.docx ni tests/neo4j_test.py.
- Ne pas modifier les fichiers de Rim (schema.sql, dashboard.sql, alertes.sql, pipeline).
- Ne pas désactiver le SSL, ne pas utiliser neo4j+ssc, ne pas relancer load_graphe.py.
- Aucun appel payant à Claude (essai réel du pré-devis) sans mon accord.
- À chaque étape, explique-moi simplement ce que tu fais, pourquoi, et ce qui manque.
  Je veux des solutions propres, utilisables en production, pas du bricolage.

ÉTAT ACTUEL :
- Branche fix/contrat-api, PR ouverte vers dev, 9 commits.
- Toutes les routes existent : /sante, /dashboard, /alertes, /alertes/liste,
  POST /pre-devis, POST /pre-devis/{id}/decision, POST /referentiel/question.
- 115 tests passent.
- Seul maillon jamais testé en vrai : l'appel à Claude, parce que la clé n'était pas dans .env.

CE QUE JE VEUX FAIRE MAINTENANT (dans l'ordre) :
1. Vérifier mon .env (noms des variables seulement, sans afficher les valeurs) et lancer les tests.
2. Faire l'essai réel du pré-devis avec Claude sur les notes de data/05-Notes-de-chantier/
   et vérifier que les produits choisis et les chiffres sont justes.
3. Brancher le front sur l'API en local et tester le parcours complet dans l'appli.
4. Déployer l'API sur Render (render.yaml est prêt) et aider Kennedy pour Vercel.
5. Écrire le README (architecture, lancement, limites : voir section 10 du résumé).

Si une connexion échoue (Supabase ou Neo4j), pense d'abord au réseau (ports bloqués),
pas au code : voir la section 6 du résumé.
Commence par me dire ce que tu as compris et la première commande à lancer.
```
