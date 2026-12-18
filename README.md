# Copilote de Bruno

Outil web pour Bruno, artisan menuisier (Ateliers Michel). Il transforme une note de chantier
(écrite, dictée ou prise en photo) en **pré-devis chiffré**. Il affiche aussi le suivi commercial et
les alertes, et répond aux questions sur le référentiel (TVA, aides, majorations).

Le pré-devis est un **brouillon** : Bruno le relit, le corrige, puis le valide ou le refuse.
L'outil ne décide jamais seul d'un prix ou d'un taux de TVA incertain : il pose une question.

Projet réalisé pendant le hackathon HETIC MD5 par Melissa, Rim, Kennedy et Elyas.

## Tester l'outil

- [Ouvrir le Copilote de Bruno](https://brunoai-five.vercel.app/)
- [Voir la vidéo de démonstration](https://drive.google.com/file/d/18VibCQXjXn0_RVLvASxuRNSN-oKly1lg/view?usp=sharing)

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

### Le pré-devis, en bref

Le code lit les informations claires de la note. Le modèle propose des produits, puis le code
vérifie les quantités, consulte les règles, calcule la pose et la TVA. En cas de doute, il demande
confirmation. Bruno relit et décide : rien n'est envoyé automatiquement au client.

Avec `LLM_PROVIDER=auto`, l'API choisit Ollama sur le PC s'il est disponible ; sinon, elle utilise
Groq si une clé est configurée. En ligne, les notes, photos ou enregistrements peuvent être envoyés
à Groq. La page **État de l'outil** indique quel modèle est utilisé. Les détails sont dans
[docs/agent.md](docs/agent.md).

## Lancer le projet en local (Windows)

Il faut Python 3.12 ou plus, [uv](https://docs.astral.sh/uv/), Node.js 20.19+ ou 22.12+,
et les accès à PostgreSQL et Neo4j. Les données de Bruno ne sont pas incluses dans Git.

### 1. Préparer l'API

Depuis la racine du dépôt, dans PowerShell :

```powershell
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
notepad .env
```

Renseigne au minimum les accès `DATABASE_URL`, `NEO4J_URI`, `NEO4J_USER` et `NEO4J_PASSWORD`.
Pour `LLM_PROVIDER=auto`, il faut soit Ollama avec le modèle configuré, soit une `GROQ_API_KEY`.
Laisse `FRONT_ORIGINS=http://localhost:5173` pour le front local. Ne partage pas et ne committe
jamais le fichier `.env`.
Si tu forces `LLM_PROVIDER=anthropic`, renseigne aussi `ANTHROPIC_API_KEY` ; ce fournisseur peut
être payant.

Dans ce premier terminal, toujours à la racine :

```powershell
uv sync
uv run uvicorn backend.app.main:app --reload
```

Laisse ce terminal ouvert. L'API doit répondre sur http://localhost:8000 ; sa documentation est
sur http://localhost:8000/docs.

### 2. Préparer et lancer le front

Ouvre un **deuxième terminal PowerShell** :

```powershell
Set-Location src\frontend
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
notepad .env
```

Dans `src/frontend/.env`, mets ces valeurs :

```dotenv
VITE_API_URL=http://localhost:8000
VITE_USE_MOCKS=false
```

Puis lance le front :

```powershell
npm ci
npm run dev
```

Ouvre http://localhost:5173. Le front et l'API doivent tous les deux rester lancés.
Si `VITE_USE_MOCKS=true`, certaines pages utilisent des données fictives ; ce n'est pas la base
de Bruno.

### Modèle local (facultatif)

Installe Ollama, puis télécharge le modèle utilisé par défaut :

```powershell
ollama pull qwen2.5vl:7b
```

Avec `LLM_PROVIDER=auto`, l'API utilise Ollama s'il répond avec le modèle configuré ; sinon, elle
utilise Groq si `GROQ_API_KEY` est renseignée. Les notes envoyées à Groq quittent le PC.

### Charger les données (uniquement si la base est vide)

Les fichiers source de Bruno ne sont pas dans Git : demande-les à l'équipe et place-les dans
`data/`. Il faut aussi avoir accès à une base de test que tu es autorisé à modifier. **Ne lance
pas l'import sur une base partagée ou de production sans accord.**

Place les fichiers aux emplacements attendus par les scripts :

| Fichier source | Emplacement |
|---|---|
| Référentiel Excel | `data/2-Referentiels-Ateliers-Michel.xlsx` |
| Suivi des devis et tarifs | `data/01-Tableurs-de-Bruno/SUIVI DEVIS 2026 v3 FINAL (2).xlsx` |
| Planning des poses | `data/01-Tableurs-de-Bruno/planning poses 2026.xlsx` |
| Devis PDF | `data/04-Devis-anciens/` |
| Export comptable | `data/02-Comptabilite/export_compta_2026_cabinet.csv` |
| Factures scannées | `data/03-Factures-fournisseurs-scannees/` |

Depuis la racine du dépôt :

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

Les étapes de nettoyage et les décisions prises sont détaillées dans
[docs/qualite-donnees.md](docs/qualite-donnees.md).

## Tests

Depuis la racine, les tests du backend et du pipeline se lancent ainsi :

```powershell
uv run --with-requirements src/pipeline/requirements.txt python -m pytest
```

Ils remplacent la base, le graphe et les modèles par des réponses de test. Ils n'envoient pas de
notes à un service externe. Pour vérifier le front, depuis `src/frontend` :

```powershell
npm run lint
npm run build
```

`uv run python tests/verifier_neo4j.py` vérifie la connexion au vrai graphe et nécessite un `.env`
configuré.

## Déploiement

- **API sur Render** (offre gratuite) : `render.yaml` décrit le service. Render installe avec
  `uv sync --frozen --no-dev` et lance `uv run --no-dev uvicorn backend.app.main:app`.
  Les secrets (`DATABASE_URL`, `NEO4J_*`, `GROQ_API_KEY`) se saisissent dans Render.
  `FRONT_ORIGINS` doit contenir l'adresse exacte du front. Contrôle de santé : `/sante`.
- **Front sur Vercel** : dossier racine `src/frontend`, variables `VITE_API_URL` (adresse Render) et
  `VITE_USE_MOCKS=false`.

Le site public passe par Vercel pour afficher les pages, puis par Render pour charger les données.
PostgreSQL et Neo4j sont des services distants : aucun PC de l'équipe n'a besoin de rester allumé.
Render peut mettre l'API en veille.

### Le site s'ouvre, mais les données ne s'affichent pas

1. Ouvre l'adresse Render suivie de `/sante`. La réponse attendue est `{"statut":"ok"}`.
   Une erreur indique que l'API ou son accès à PostgreSQL ne répond pas.
2. Si `/sante` répond, ouvre `/monitoring` sur le site. Il indique si PostgreSQL, Neo4j et les
   tarifs répondent ou s'ils sont vides.
3. Si les services répondent mais qu'il manque des données, vérifie que les fichiers ont été
   chargés dans les bases. Leur import n'est pas automatique.

## Vérifier l'état de l'outil

La page **État de l'outil** contrôle PostgreSQL, Neo4j, les tarifs, le modèle d'IA utilisé et la
dictée. Le contrôle est en lecture seule : il ne génère ni ne sauvegarde de devis. Un statut
« opérationnel » confirme que les services répondent, pas que les règles métier sont justes.

## Limites

- **Le pré-devis reste à relire.** Les prix « à vérifier » et les TVA incertaines sont signalés.
- **Pas de connexion par mot de passe.** Ne mets pas de données client réelles sur le site avant
  d'avoir protégé l'accès à l'application et à l'API.
- **Quota Groq gratuit** : il dépend du modèle et du compte. Si un quota est épuisé, l'API essaie
  un modèle de secours lorsqu'il est configuré ; sinon, elle affiche une erreur.
- **Render gratuit** peut mettre l'API en veille. La première demande peut être lente ; si l'API
  reste indisponible, vérifie son état et ses logs dans Render.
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

- [docs/backend.md](docs/backend.md) : API, bases de données, graphe et déploiement.
- [docs/frontend.md](docs/frontend.md) : pages, parcours de l'interface et appels API.
- [docs/agent.md](docs/agent.md) : génération d'un pré-devis et rôle des modèles.
- [docs/qualite-donnees.md](docs/qualite-donnees.md) : préparation des fichiers et limites des données.
- L'API documente chaque route sur `/docs` (Swagger, généré par FastAPI).
