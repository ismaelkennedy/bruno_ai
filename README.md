# Copilote de Bruno

Outil web pour Bruno, artisan menuisier (Ateliers Michel). Il transforme une note de chantier
(écrite, dictée ou prise en photo) en **pré-devis chiffré**. Il affiche aussi le suivi commercial et
les alertes, et répond aux questions sur le référentiel (TVA, aides, majorations).

Le pré-devis est un **brouillon** : Bruno le relit, le corrige, puis le valide ou le refuse.
L'outil ne décide jamais seul d'un prix ou d'un taux de TVA incertain : il pose une question.

Projet réalisé pendant le hackathon HETIC MD5 par Melissa, Rim, Kennedy et Elyas.

## Architecture

```
Navigateur ──▶ Front React (Vercel) ──▶ API FastAPI (Render)
                                          ├─▶ PostgreSQL (Supabase) : clients, devis, tarifs de Bruno, pré-devis
                                          ├─▶ Neo4j : référentiel (produits, règles TVA / aides, majorations, temps de pose)
                                          └─▶ Modèle d'IA : Ollama sur le poste, sinon Groq en ligne (gratuit)
```

| Partie | Technologie | Rôle |
|---|---|---|
| `src/frontend` | React, TypeScript, Vite | Les écrans : accueil, tableau de bord, alertes, devis, pré-devis, référentiel, état de l'outil |
| `src/backend` | Python, FastAPI, Pydantic | L'API et la logique du pré-devis |
| `src/backend/sql` | SQL | Schéma de la base et requêtes du tableau de bord et des alertes |
| `src/pipeline` | Python, pandas | Nettoyage des fichiers de Bruno et chargement dans PostgreSQL puis Neo4j |
| `data/relations` | CSV | Liens entre règles et catégories de produits (données de référence) |
| `tests` | pytest | Tests automatiques (sans base, sans graphe, sans modèle d'IA) |

### Comment un pré-devis est construit

1. **Lecture sûre par regex** (`agent/extraction.py`) : client, année du bâtiment, usage, étage,
   quantités, récapitulatif « je répète… ». Ce qui a une forme fixe n'est pas confié au modèle.
2. **Rapprochement par le modèle d'IA** (`rag/rag.py`) : la note est rapprochée des produits de Bruno.
3. **Comparaison** : si les regex et le modèle ne sont pas d'accord, une question est posée à Bruno.
4. **Pose et majorations** (`agent/chiffrage.py`) : temps de pose et majorations du chantier (étage
   sans ascenseur, dépose totale…) viennent du graphe. Le forfait habituel de Bruno est comparé.
5. **TVA** (`agent/tva.py`) : un arbre de décision applique les règles du graphe, ligne par ligne
   (20 %, 10 % ou 5,5 %). En cas de doute, la question est posée.
6. **Totaux et enregistrement** : HT, TVA par taux, TTC. Le brouillon est enregistré dans la base.

### Le choix du modèle d'IA (automatique)

Avec `LLM_PROVIDER=auto` (valeur par défaut), l'API choisit seule :

- **Ollama** si il tourne sur la machine avec le modèle `qwen2.5vl:7b` : rien ne sort du poste ;
- sinon **Groq** (offre gratuite) si `GROQ_API_KEY` est renseignée : c'est le cas en ligne sur Render.

Si Ollama plante en cours de route, Groq refait la demande. Si le quota gratuit d'un modèle Groq est
atteint, un modèle de secours prend le relais (`gpt-oss-120b` → `gpt-oss-20b`,
`whisper-large-v3` → `whisper-large-v3-turbo`). La page **État de l'outil** montre le modèle utilisé.

| Usage | En local (Ollama) | En ligne (Groq) |
|---|---|---|
| Note écrite → produits | `qwen2.5vl:7b` | `openai/gpt-oss-120b` |
| Photo de note manuscrite | `qwen2.5vl:7b` | `qwen/qwen3.8-27b` |
| Dictée | Whisper `small` (faster-whisper) | `whisper-large-v3` |
| Question au référentiel | `qwen2.5vl:7b` | `openai/gpt-oss-120b` |

## Lancer le projet en local

Prérequis : [uv](https://docs.astral.sh/uv/) (Python), Node.js 20+, et un fichier `.env` à la racine.

```bash
# 1. Variables : copier le modèle puis remplir les valeurs (base, Neo4j, clé Groq…)
cp .env.example .env

# 2. Modèle local (facultatif : sans lui, l'API utilise Groq)
ollama pull qwen2.5vl:7b

# 3. API : http://localhost:8000 (essai des routes sur /docs)
uv sync
uv run uvicorn backend.app.main:app --reload

# 4. Front : http://localhost:5173
cd src/frontend
cp .env.example .env      # VITE_API_URL=http://localhost:8000 et VITE_USE_MOCKS=false
npm install
npm run dev
```

Le code de l'API est installé comme un paquet du projet par `uv sync` : la commande de lancement
reste `backend.app.main:app`, même si le code est rangé dans `src/backend`.

### Variables de `.env`

| Variable | Rôle |
|---|---|
| `DATABASE_URL` | Base PostgreSQL (Supabase, adresse du pooler) |
| `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` | Graphe du référentiel |
| `NEO4J_ACCES` | `https` si le port 7687 est bloqué par le réseau |
| `LLM_PROVIDER` | `auto` (conseillé), ou `ollama`, `groq`, `anthropic` pour forcer un choix |
| `OLLAMA_BASE_URL`, `OLLAMA_MODEL` | Modèle local (`http://localhost:11434`, `qwen2.5vl:7b`) |
| `GROQ_API_KEY` | Clé gratuite créée sur console.groq.com (API Keys) |
| `WHISPER_MODEL` | Modèle de dictée local (`small` par défaut) |
| `FRONT_ORIGINS` | Adresses du front autorisées à appeler l'API |

Le fichier `.env` n'est jamais versionné. Le front n'a aucun secret : ses variables `VITE_` sont
visibles dans le navigateur.

### Charger les données

Le dossier `data/` (fichiers de Bruno) n'est pas sur GitHub : il faut le demander à l'équipe.

```bash
pip install -r src/pipeline/requirements.txt
python src/pipeline/referentiel.py && python src/pipeline/devis.py && python src/pipeline/devis_pdf.py
python src/pipeline/tarifs.py && python src/pipeline/planning.py && python src/pipeline/compta.py
python src/pipeline/factures.py
python src/pipeline/load_sql.py      # crée les tables et range les CSV propres dans PostgreSQL
python src/pipeline/load_graphe.py   # copie le référentiel dans Neo4j
```

Les choix de nettoyage sont expliqués dans [docs/qualite-donnees.md](docs/qualite-donnees.md).
Les liens entre règles et catégories sont dans `data/relations/categories.csv` et
`data/relations/liens_regles.csv` : après une modification, relancer `load_sql.py` puis `load_graphe.py`.

## Tests

```bash
uv run --with-requirements src/pipeline/requirements.txt python -m pytest   # 186 tests, gratuits
uv run python tests/verifier_neo4j.py                                     # connexion au vrai graphe
cd src/frontend && npm run lint && npm run build                         # front
```

Les tests remplacent la base, le graphe et le modèle d'IA par des faux : ils ne coûtent rien et
n'envoient aucune note à l'extérieur. Ils couvrent les regex, la TVA, la pose, le choix du modèle,
les relais Ollama → Groq, les routes et le contrat avec le front.

## Déploiement

- **API sur Render** (offre gratuite) : `render.yaml` décrit le service. Render installe avec
  `uv sync --frozen --no-dev` et lance `uv run --no-dev uvicorn backend.app.main:app`.
  Les secrets (`DATABASE_URL`, `NEO4J_*`, `GROQ_API_KEY`, `FRONT_ORIGINS`) se saisissent dans
  l'interface de Render. Contrôle de santé : `/sante`.
- **Front sur Vercel** : dossier racine `src/frontend`, variables `VITE_API_URL` (adresse Render) et
  `VITE_USE_MOCKS=false`.

## Vérifier l'état de l'outil

La page **État de l'outil** contrôle PostgreSQL, Neo4j, les tarifs, le modèle d'IA utilisé et la
dictée. Le contrôle est en lecture seule : il ne génère ni ne sauvegarde de devis. Un statut
« opérationnel » confirme que les services répondent, pas que les règles métier sont justes.

## Limites

- **Le pré-devis reste à relire.** Les prix « à vérifier » et les TVA incertaines sont signalés.
- **Quota Groq gratuit** : environ 100 demandes par jour et par modèle (200 avec le modèle de
  secours). Au-delà, l'outil le dit clairement et il faut attendre le lendemain.
- **Render gratuit** met l'API en veille : la première demande après une pause prend ~1 minute.
- **Dictée** : la transcription doit être relue avant de générer le pré-devis (noms propres, chiffres).
- **Réseaux filtrés** : certains réseaux (école, entreprise) bloquent la base Supabase (ports 5432 et
  6543). Un partage de connexion règle le problème.
- **Données manquantes** : `FEN-ALU-1V` et `VB-BOIS` n'ont pas de temps de pose (pas de TTC tant que
  Bruno ne l'a pas précisé). Certains prix sont marqués « à vérifier » dans ses tarifs.
- **Produits rapprochés** : un produit de Bruno est relié à un produit « de même type » du référentiel.
  Une TVA réduite doit donc être justifiée par la fiche technique (Uw, Sw…).
- **Référentiel** : le modèle répond avec les seuls documents du graphe et cite ses sources, mais il
  peut reformuler une condition : les sources affichées font foi.
- **Chiffre d'affaires « encaissé »** : c'est le facturé du journal des ventes ; les virements bancaires
  sont trop incomplets pour être rapprochés.
- **Majorations** : leurs pourcentages s'additionnent (choix simple et explicable).

## Documentation

- [docs/qualite-donnees.md](docs/qualite-donnees.md) : nettoyage des données et leurs limites.
- [src/frontend/README.md](src/frontend/README.md) : organisation du front.
- L'API documente chaque route sur `/docs` (Swagger, généré par FastAPI).
