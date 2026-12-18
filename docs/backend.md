# Le backend

Le backend relie l'écran de Bruno à ses données, aux règles de TVA et au modèle de langage. Il prépare des pré-devis, mais n'envoie jamais rien au client : c'est Bruno qui valide.

Les autres pages de la documentation :

- [frontend.md](frontend.md) : les écrans de Bruno ;
- [agent.md](agent.md) : l'agent de pré-devis et les questions au référentiel ;
- [qualite-donnees.md](qualite-donnees.md) : le nettoyage des fichiers de Bruno.

## Architecture

```mermaid
flowchart LR
    F["Front React"] --> A["API FastAPI"]
    A --> P[("PostgreSQL<br/>devis, tarifs, planning, compta")]
    A --> N[("Neo4j<br/>règles, produits, majorations")]
    A --> L["Modèle de langage<br/>Ollama en local, Groq en ligne"]
    A --> W["Whisper<br/>dictée vocale, en local ou chez Groq"]
    X["Fichiers de Bruno"] --> S["src/pipeline/"] --> P
    P --> G["load_graphe.py"] --> N
```

Chaque brique a un seul rôle :

| Brique | Ce qu'elle fait |
|---|---|
| PostgreSQL (Supabase) | Garde toutes les données : celles de Bruno, les pré-devis et le référentiel (produits, règles, accords). C'est la source |
| Neo4j (Aura) | Garde une copie du référentiel sous forme de graphe, pour suivre les liens entre produits et règles |
| Modèle de langage | Choisit les produits cités dans une note. Il ne calcule ni prix ni TVA |
| Code Python | Calcule les prix, la pose, la TVA et les totaux |

## Les dossiers

| Dossier | Contenu |
|---|---|
| `src/backend/app/main.py` | Démarrage de l'API |
| `src/backend/app/db.py` | Connexion à PostgreSQL |
| `src/backend/app/routes/` | Les routes |
| `src/backend/app/schemas/` | Le format des données échangées avec le front |
| `src/backend/app/agent/` | Le pré-devis : lecture de la note, pose, TVA, totaux |
| `src/backend/app/rag/` | L'accès au graphe et aux modèles, les questions au référentiel |
| `src/backend/sql/` | Les tables et les requêtes SQL |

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

## Le graphe et le GraphRAG

Le **RAG** consiste à donner des documents au modèle avant qu'il réponde, pour qu'il n'invente pas. Avec le **GraphRAG**, ces informations viennent d'un graphe : on y trouve les éléments, mais aussi les liens entre eux.

Pour Bruno, la réponse dépend souvent de plusieurs éléments liés. Par exemple, la TVA d'une baie dépend de sa catégorie, de la règle de cette catégorie et de la performance du produit.

### Ce que contient le graphe

Les nombres ci-dessous décrivent le jeu de données de démonstration ; ils ne sont pas un relevé de
la base en ligne. Pour vérifier l'état actuel, utilise la page `/monitoring`.

La source du référentiel est PostgreSQL, dans les tables `produits`, `categories`, `regles`, `liens_regles` et `accords`. Neo4j en est une copie, faite par `src/pipeline/load_graphe.py`. Une correction se fait donc dans les données de départ, jamais directement dans Neo4j. Les règles de TVA sont donc des données que l'on peut consulter, et non du texte caché dans un prompt.

```mermaid
flowchart LR
    P["Produit"] -->|APPARTIENT_A| C["Categorie"]
    P -->|FOURNI_PAR| F["Fournisseur"]
    F -->|A_UN_ACCORD| A["Accord"]
    R["Regle"] -->|S_APPLIQUE_A| C
    R -->|S_APPLIQUE_DANS| T["ContexteTVA"]
    R -->|SE_DECLENCHE_SI| H["ContrainteChantier"]
```

| Nœud | Nombre | Ce qu'il représente |
|---|---|---|
| `Produit` | 14 | Un produit du référentiel : prix, performance thermique, temps de pose |
| `Regle` | 9 | Une règle de TVA ou une majoration de pose, avec sa source |
| `Categorie` | 7 | Une famille de produits, comme « Baies Vitrées » |
| `Fournisseur` | 6 | Le fournisseur d'un produit |
| `Accord` | 5 | La remise d'un fournisseur et sa date de fin |
| `ContrainteChantier` | 3 | Dépose totale, étage sans ascenseur, hyper-centre |
| `ContexteTVA` | 2 | Les cas où la TVA ne dépend pas de la performance du produit |

Cela fait 46 nœuds et 44 liens.

Les liens entre les règles et leurs cibles sont écrits dans `data/relations/liens_regles.csv`. Pour en changer un, il faut modifier ce fichier, puis relancer `load_sql.py` et `load_graphe.py`. Attention : `load_graphe.py` ajoute et met à jour, mais n'efface rien. Un lien retiré du fichier doit donc aussi être supprimé à la main dans Neo4j. Le chargement s'arrête si une règle n'a aucun lien ou si une catégorie est inconnue.

### Un exemple

Quelle TVA pour la baie `KL-BAIE-ALU-02`, dans une maison de plus de 2 ans ?

```mermaid
flowchart LR
    P["KL-BAIE-ALU-02<br/>Uw 1,4"] -->|APPARTIENT_A| C["Baies Vitrées"]
    R["RGE-BAIE-02<br/>Uw ≤ 1,4 : TVA 5,5 %"] -->|S_APPLIQUE_A| C
```

On part du produit, on trouve sa catégorie, puis la règle de cette catégorie. La baie a un Uw de 1,4 et le seuil est de 1,4 : elle le respecte, donc le taux est de 5,5 %. La source affichée est `RGE-BAIE-02`.

Cette requête Cypher, à lancer dans Neo4j, montre ce chemin :

```cypher
MATCH (p:Produit {ref: 'KL-BAIE-ALU-02'})-[:APPARTIENT_A]->(c:Categorie)
MATCH (r:Regle)-[:S_APPLIQUE_A]->(c)
RETURN p.nom, p.valeur_thermique, r.code, r.seuil_valeur, r.taux_tva, r.source
```

### Où le graphe est utilisé

| Fonction | Ce qui est lu dans le graphe | Ce qui se passe ensuite |
|---|---|---|
| Pré-devis | Les règles, la performance, le temps de pose et le taux horaire des produits choisis, plus les majorations du chantier | Le code calcule la pose et la TVA. Le modèle n'intervient pas |
| Questions au référentiel | Toutes les règles, tous les produits et tous les accords | Le modèle rédige une réponse et donne les codes utilisés |

Pour les questions, trois protections évitent les réponses inventées :

1. Le modèle a pour consigne de répondre seulement avec les documents reçus, et de dire quand ils ne suffisent pas.
2. Un code de source qui n'existe pas dans le graphe est retiré.
3. Le texte des sources affichées vient du graphe : le modèle ne l'écrit pas.

Ces protections garantissent que les sources existent. Elles ne garantissent pas que la phrase du modèle est juste : il faut la comparer avec la source affichée.

Nous n'utilisons pas de recherche par similarité (embeddings). Le référentiel est assez petit pour être lu en entier.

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
| `POST /pre-devis/progression` | Même chose, en envoyant les étapes au fur et à mesure (SSE) |
| `PATCH /pre-devis/{id}` | Enregistre les corrections d'un brouillon, y compris une ligne `MANUEL-*` |
| `POST /pre-devis/{id}/decision` | Valide ou rejette le pré-devis |
| `POST /pre-devis/lire-photo` | Transforme la photo d'une note en texte |
| `POST /pre-devis/transcrire-audio` | Transforme un enregistrement en texte |
| `POST /referentiel/question` | Répond à une question sur le référentiel, avec ses sources |

### Le format de `/pre-devis/progression`

La réponse est un flux SSE (`text/event-stream`). Chaque message est une ligne `data:` qui contient du JSON, suivie d'une ligne vide :

```
data: {"type": "etape", "etape": "lecture_note"}

data: {"type": "resultat", "pre_devis": {...}}
```

| `type` | Contenu |
|---|---|
| `etape` | L'étape en cours : `tarifs`, `lecture_note`, `modele`, `referentiel`, `pose`, `tva`, puis `enregistrement` |
| `resultat` | Le pré-devis complet, dans `pre_devis` |
| `erreur` | Le texte de l'erreur, dans `message` |

Une fois le flux ouvert, les erreurs arrivent dans un message `erreur`, avec un code HTTP 200. Si rien ne se passe pendant 15 secondes, l'API envoie un commentaire (`: contrôle en cours`) pour garder la connexion ouverte. La route est en `POST` : `EventSource`, l'outil habituel du navigateur pour le SSE, ne peut pas la lire. Le front utilise `fetch`.

## De la note au pré-devis

1. **Lire la note.** Des règles de lecture simples (regex) relèvent ce qui est écrit clairement : année, étage, quantités, dimensions. Le client est cherché dans la base.
2. **Choisir les produits.** Le modèle de langage choisit seulement parmi les produits de Bruno.
3. **Comparer.** Si le modèle et la note ne disent pas la même chose, l'outil pose une question à Bruno. Une quantité écrite une seule fois dans la note, ou rappelée à la fin (« je répète : 3 fenêtres »), passe avant celle du modèle. Un produit que la note ne cite pas est écarté et signalé.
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

Un taux de 5,5 % demande aussi une attestation signée par le client. Le pré-devis le rappelle à Bruno pour les taux réduits (5,5 % et 10 %), mais il ne vérifie pas que l'attestation existe. Pour les anciens devis PDF, l'alerte « TVA à 5,5 % sans attestation » de `alertes.sql` signale ceux où elle n'est pas fournie, avec la TVA que Bruno risque de devoir payer en plus.

## Les modèles utilisés

| Fonction | En local | En ligne (Render) |
|---|---|---|
| Pré-devis | Ollama | Groq |
| Photo d'une note | Ollama | Groq |
| Questions au référentiel | Ollama | Groq |
| Dictée vocale | Whisper sur le PC | Whisper chez Groq |

La version gratuite de Render n'a pas assez de mémoire pour Ollama et Whisper. En ligne, nous utilisons donc l'offre gratuite de Groq.

Avec `LLM_PROVIDER=auto`, l'API choisit seule : Ollama s'il répond avec le bon modèle, sinon Groq si une clé est renseignée.

Si Ollama échoue ou est trop lent, Groq prend le relais, quand une clé Groq est renseignée. Pour que les notes, les photos et les enregistrements restent toujours sur le PC, il faut mettre `LLM_PROVIDER=ollama`. En ligne, ils sont envoyés à Groq.

## Lancer le backend

Pour le démarrage complet sous Windows, suis le
[guide de lancement du README](../README.md#lancer-le-projet-en-local-windows). Les étapes ci-dessous
résument ce dont l'API a besoin.

Il faut Python 3.12 ou plus, [uv](https://docs.astral.sh/uv/) et, dans `.env` à la racine, les accès
aux bases. Ne remplace pas un `.env` déjà configuré et ne le partage jamais.

| Variable | Utilité |
|---|---|
| `DATABASE_URL` | Adresse de la base PostgreSQL |
| `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` | Accès au graphe, sur Neo4j Aura |
| `NEO4J_ACCES` | `https` si le réseau bloque le port 7687, sinon vide |
| `LLM_PROVIDER` | `auto` : Ollama si possible, sinon Groq |
| `OLLAMA_BASE_URL`, `OLLAMA_MODEL` | Adresse d'Ollama, et modèle `qwen2.5vl:7b` |
| `GROQ_API_KEY` | Clé Groq gratuite, pour la version en ligne |
| `WHISPER_MODEL` | Taille du modèle vocal |
| `FRONT_ORIGINS` | Adresses du front autorisées |

Neo4j est hébergé en ligne par Neo4j Aura : il n'y a rien à installer, il suffit de ses identifiants.
Ollama est facultatif. Pour l'utiliser sur le PC, installe-le puis télécharge son modèle avec
`ollama pull qwen2.5vl:7b`.

2. Installer les dépendances :

```
uv sync
```

3. Si la base est vide, préparer puis charger les fichiers en suivant
   [qualite-donnees.md](qualite-donnees.md). L'API ne charge pas automatiquement les données source.

4. Charger le graphe, si Neo4j est vide ou si le référentiel a changé :

```
uv run python src/pipeline/load_graphe.py
```

5. Lancer l'API :

```
uv run uvicorn backend.app.main:app --reload
```

L'API répond sur http://localhost:8000 et sa documentation sur http://localhost:8000/docs.

Pour la mise en ligne, `render.yaml` contient la configuration de Render. Les mots de passe se saisissent dans Render.

## Les tests

```
uv run --with-requirements src/pipeline/requirements.txt python -m pytest
```

Tous les tests doivent passer avant une fusion dans `dev`. Sans les fichiers de Bruno dans `data/`, ceux qui en ont besoin sont ignorés. Les tests couvrent le nettoyage des données, la lecture des notes, la pose, la TVA et les routes. Ils remplacent la base, le graphe et les modèles par de fausses réponses : ils ne prouvent donc pas que ces services répondent, ni que le modèle choisit toujours le bon produit.

## Les limites

- **L'API n'a pas de connexion par mot de passe.** Toute personne qui connaît son adresse peut l'utiliser. Cela suffit pour une démonstration avec des données fictives, pas pour de vraies données.
- **Les produits de Bruno sont reliés à des produits du même type, pas identiques.** Un taux de 5,5 % doit être confirmé avec la fiche technique du produit posé.
- **Le facteur solaire des fenêtres n'est pas vérifié**, car il n'est pas dans le catalogue.
- **Deux produits n'ont pas de temps de pose** : la fenêtre alu 1 vantail et le volet battant bois. Bruno doit donner les heures. S'il valide sans pose, un avertissement indique qu'elle n'est pas comprise dans le total.
- **Les majorations s'additionnent.** C'est notre choix : +15 % et +10 % donnent +25 %.
- **En ligne, les notes passent par Groq, un service extérieur.** C'est acceptable avec des données fictives. Avec de vrais clients, il faudrait leur accord ou un modèle installé sur nos serveurs.
- **L'offre gratuite de Groq est limitée.** Quand la limite est atteinte, un modèle de secours prend le relais, sauf pour les photos. S'il est épuisé aussi, l'outil affiche un message : il faut attendre une minute, ou le lendemain si la limite du jour est atteinte.
- **Tout le référentiel est envoyé à chaque question.** C'est possible avec une trentaine d'éléments. Avec un grand catalogue, il faudra d'abord choisir les éléments utiles.
- **Les paiements reçus ne sont pas calculés**, car les écritures de banque ne sont pas assez fiables.
