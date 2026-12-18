# Le backend

Le backend relie l'écran de Bruno à ses données, aux règles de TVA et au modèle de langage. Il prépare des pré-devis, mais n'envoie jamais rien au client : c'est Bruno qui valide.

Le nettoyage des fichiers de Bruno est expliqué dans [qualite-donnees.md](qualite-donnees.md).

## Architecture

```mermaid
flowchart LR
    F["Front React"] --> A["API FastAPI"]
    A --> P[("PostgreSQL<br/>devis, tarifs, planning, compta")]
    A --> N[("Neo4j<br/>règles, produits, majorations")]
    A --> L["Modèle de langage<br/>Ollama ou Anthropic"]
    A --> W["Whisper<br/>dictée vocale"]
    X["Fichiers de Bruno"] --> S["pipeline/"] --> P
    P --> G["load_graphe.py"] --> N
```

Chaque brique a un seul rôle :

| Brique | Ce qu'elle fait |
|---|---|
| PostgreSQL (Supabase) | Garde les données de Bruno et les pré-devis |
| Neo4j | Garde les règles de TVA, les majorations et les temps de pose |
| Modèle de langage | Choisit les produits cités dans une note. Il ne calcule ni prix ni TVA |
| Code Python | Calcule les prix, la pose, la TVA et les totaux |

## Les dossiers

| Dossier | Contenu |
|---|---|
| `backend/app/main.py` | Démarrage de l'API |
| `backend/app/db.py` | Connexion à PostgreSQL |
| `backend/app/routes/` | Les routes |
| `backend/app/schemas/` | Le format des données échangées avec le front |
| `backend/app/agent/` | Le pré-devis : lecture de la note, pose, TVA, totaux |
| `backend/app/rag/` | L'accès au graphe et aux modèles, les questions au référentiel |
| `backend/sql/` | Les tables et les requêtes SQL |

## La base de données

### Les tables

`schema.sql` contient 15 tables :

| Sujet | Tables |
|---|---|
| Clients et devis | `clients`, `devis`, `devis_pdf`, `devis_pdf_lignes` |
| Prix de Bruno | `tarifs_perso` |
| Référentiel | `categories`, `produits`, `regles`, `liens_regles`, `accords` |
| Chantiers | `poses` |
| Comptabilité et achats | `ecritures_compta`, `factures_fournisseurs`, `factures_lignes` |
| Noms | `correspondances` : les différentes écritures d'un même nom |

`pre_devis.sql` ajoute `pre_devis` et `pre_devis_lignes`. L'API les crée à son démarrage. Les lignes proposées par l'outil et celles validées par Bruno y sont gardées côte à côte.

### Nos choix

- Une case vide veut dire « inconnu ». Une valeur manquante n'est jamais remplacée par zéro.
- Les devis PDF ont leur propre table, car un même numéro y désigne parfois un autre devis.
- Les prix de Bruno (`tarifs_perso`) sont séparés du catalogue (`produits`). Le lien entre les deux sert à trouver les règles, pas à comparer les prix.
- Les routes du tableau de bord, des alertes et des devis ouvrent la base en lecture seule. L'API n'écrit que dans les tables du pré-devis.
- La protection RLS de Supabase est active sur toutes les tables : son API publique ne peut pas les lire.

### Les requêtes

Les requêtes du tableau de bord et des alertes sont dans des fichiers SQL, et non dans le code Python. On peut donc les relancer dans Supabase pour vérifier un chiffre affiché.

| Fichier | Requêtes |
|---|---|
| `dashboard.sql` | Taux de signature, devis en cours, devis signés par mois, devis à vérifier, chantiers de la semaine, devis en attente par mois |
| `alertes.sql` | Accords qui expirent, devis sans réponse, TVA à 5,5 % sans attestation, poses trop longues, personne prévue deux fois le même jour, hausses de prix, écritures comptables à vérifier |
| `api.sql` | Derniers devis, ventes facturées par mois |

L'API repère chaque requête par son titre numéroté, par exemple `-- 1. Taux de signature`. Il ne faut pas changer ces numéros.

## Le graphe

`pipeline/load_graphe.py` copie le référentiel de PostgreSQL vers Neo4j. Les règles de TVA sont donc des données que l'on peut consulter, et non du texte caché dans un prompt.

```mermaid
flowchart LR
    P["Produit"] -->|APPARTIENT_A| C["Categorie"]
    P -->|FOURNI_PAR| F["Fournisseur"]
    F -->|A_UN_ACCORD| A["Accord"]
    R["Regle"] -->|S_APPLIQUE_A| C
    R -->|S_APPLIQUE_DANS| T["ContexteTVA"]
    R -->|SE_DECLENCHE_SI| H["ContrainteChantier"]
```

Exemple : la règle `RGE-BAIE-02` s'applique à la catégorie « Baies Vitrées ».

## Les routes de l'API

Quand l'API est lancée, la documentation complète est sur `/docs`.

| Route | Rôle |
|---|---|
| `GET /sante` | Vérifie que l'API et la base répondent |
| `GET /monitoring` | Contrôle la base, le graphe, les tarifs et les modèles |
| `GET /dashboard` | Chiffres du tableau de bord |
| `GET /alertes` | Alertes, une liste par type |
| `GET /alertes/liste` | Les mêmes alertes en une seule liste, avec leur gravité |
| `GET /devis` | Tous les devis du suivi |
| `GET /devis/{numero}` | Le détail d'un devis |
| `GET /pre-devis` | Les pré-devis enregistrés |
| `GET /pre-devis/{id}` | Rouvre un pré-devis |
| `POST /pre-devis` | Crée un pré-devis à partir d'une note |
| `POST /pre-devis/progression` | Même chose, en envoyant les étapes au fur et à mesure |
| `PATCH /pre-devis/{id}` | Enregistre les corrections d'un brouillon |
| `POST /pre-devis/{id}/decision` | Valide ou rejette le pré-devis |
| `POST /pre-devis/lire-photo` | Transforme la photo d'une note en texte |
| `POST /pre-devis/transcrire-audio` | Transforme un enregistrement en texte |
| `POST /referentiel/question` | Répond à une question sur le référentiel, avec ses sources |

## De la note au pré-devis

1. **Lire la note.** Des règles de lecture simples (regex) relèvent ce qui est écrit clairement : année, étage, quantités, dimensions. Le client est cherché dans la base.
2. **Choisir les produits.** Le modèle de langage choisit seulement parmi les produits de Bruno.
3. **Comparer.** Si le modèle et la note ne disent pas la même chose, l'outil pose une question à Bruno. Quand la quantité est écrite clairement dans la note, c'est elle qui est retenue.
4. **Chiffrer.** Les prix viennent de `tarifs_perso`. La pose est calculée avec le temps de pose et le taux horaire du graphe, plus les majorations du chantier. Elle est ensuite comparée au forfait habituel de Bruno.
5. **Choisir la TVA.** Le code suit l'ordre ci-dessous, avec les taux et les seuils du graphe.
6. **Enregistrer.** Le pré-devis est gardé en brouillon jusqu'à la décision de Bruno.

### La TVA

| Situation | Taux |
|---|---|
| Agencement sur mesure, ou local professionnel | 20 % |
| Logement de moins de 2 ans | 20 % |
| Logement de plus de 2 ans, produit qui respecte le seuil de performance | 5,5 % |
| Logement de plus de 2 ans, seuil non respecté ou performance inconnue | 10 % |
| Âge ou usage inconnu, logement d'environ 2 ans, ou chantier mixte | Aucun taux : question à Bruno |

Chaque taux est accompagné du code de sa règle, par exemple `RGE-BAIE-02`. Si un taux ou un temps de pose manque, la TVA totale et le TTC restent vides. Bruno doit choisir tous les taux avant de valider.

### Les questions au référentiel

Les règles, les produits et les accords sont lus dans le graphe, puis envoyés au modèle avec la question. Le modèle doit répondre avec ces seuls documents et donner leurs codes. Les extraits affichés comme sources viennent du graphe : le modèle ne les écrit pas.

## Les modèles utilisés

| Fonction | Modèle |
|---|---|
| Pré-devis | Ollama ou Anthropic, selon `LLM_PROVIDER` |
| Photo d'une note | Ollama seulement |
| Dictée vocale | Whisper, sur la machine qui fait tourner l'API |
| Questions au référentiel | Anthropic seulement |

## Lancer le backend

Il faut Python 3.12 ou plus et [uv](https://docs.astral.sh/uv/). Les commandes se lancent à la racine du projet.

1. Copier `.env.example` vers `.env` et le remplir. Ce fichier contient des mots de passe : il ne va jamais sur GitHub.

| Variable | Utilité |
|---|---|
| `DATABASE_URL` | Adresse de la base PostgreSQL |
| `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` | Accès au graphe |
| `NEO4J_ACCES` | `https` si le réseau bloque le port 7687, sinon vide |
| `LLM_PROVIDER` | `ollama` ou `anthropic` |
| `OLLAMA_BASE_URL`, `OLLAMA_MODEL` | Adresse et modèle Ollama |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | Clé et modèle Anthropic |
| `WHISPER_MODEL` | Taille du modèle vocal |
| `FRONT_ORIGINS` | Adresses du front autorisées |

2. Si la base est vide, préparer les données en suivant [qualite-donnees.md](qualite-donnees.md), puis charger le graphe :

```
uv run python pipeline/load_graphe.py
```

3. Lancer l'API :

```
uv sync
uv run uvicorn backend.app.main:app --reload
```

L'API répond sur http://localhost:8000 et sa documentation sur http://localhost:8000/docs.

Pour la mise en ligne, `render.yaml` contient la configuration de Render. Les mots de passe se saisissent dans Render.

## Les tests

```
uv run --with-requirements pipeline/requirements.txt python -m pytest
```

Le 18 décembre 2026, les 140 tests passent. Ils couvrent le nettoyage des données, la lecture des notes, la pose, la TVA et les routes. Ils remplacent la base, le graphe et les modèles par de fausses réponses : ils ne prouvent donc pas que ces services répondent, ni que le modèle choisit toujours le bon produit.

## Les limites

- **L'API n'a pas de connexion par mot de passe.** Toute personne qui connaît son adresse peut l'utiliser. Cela suffit pour une démonstration avec des données fictives, pas pour de vraies données.
- **Les produits de Bruno sont reliés à des produits du même type, pas identiques.** Un taux de 5,5 % doit être confirmé avec la fiche technique du produit posé.
- **Le facteur solaire des fenêtres n'est pas vérifié**, car il n'est pas dans le catalogue.
- **Deux produits n'ont pas de temps de pose** : la fenêtre alu 1 vantail et le volet battant bois. Bruno doit donner les heures. S'il valide sans pose, un avertissement indique qu'elle n'est pas comprise dans le total.
- **Les majorations s'additionnent.** C'est notre choix : +15 % et +10 % donnent +25 %.
- **La lecture de photo a besoin d'Ollama** sur une machine accessible par l'API.
- **Les questions au référentiel ont besoin d'une clé Anthropic**, qui est payante. La question et le référentiel sont envoyés à ce service.
- **Tout le référentiel est envoyé à chaque question.** C'est possible avec une trentaine d'éléments. Avec un grand catalogue, il faudra d'abord choisir les éléments utiles.
- **Les paiements reçus ne sont pas calculés**, car les écritures de banque ne sont pas assez fiables.
