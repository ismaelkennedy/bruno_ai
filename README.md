# bruno_ai

## Liens entre les règles et leurs cibles

Les catégories et les liens règle-cible sont des données de référence, pas des
correspondances codées dans Python. Ils sont maintenus dans
`data/relations/categories.csv` et `data/relations/liens_regles.csv`.
Les catégories ont un code stable (`FENETRES_ALU`, par exemple) ; les liens
utilisent ces codes plutôt que le libellé affiché. Les codes de contexte TVA et
de contrainte de chantier sont définis dans `liens_regles.csv`.

Après modification de ces fichiers, relancer le chargement SQL pour mettre à
jour les tables `categories` et `liens_regles`. Le chargeur Neo4j lit ensuite
ces tables et vérifie que les règles et catégories référencées existent. Le
chargeur Neo4j accepte `DATABASE_URL` ou `NEON_DATABASE_URL` dans `.env`.

## Pré-devis avec des modèles locaux

Installer Ollama sous Windows, puis télécharger le modèle texte/image :

```powershell
winget install --id Ollama.Ollama --exact
```

Ouvrir un nouveau terminal, puis télécharger le modèle :

```powershell
ollama pull qwen3-vl:4b
```

Dans `.env`, régler `LLM_PROVIDER=ollama`, `OLLAMA_BASE_URL=http://localhost:11434`
et `OLLAMA_MODEL=qwen3-vl:4b`. Ce modèle traite les notes écrites et les photos
sur le PC, sans appel Anthropic. La première transcription audio télécharge
`WHISPER_MODEL` (par défaut `small`) puis l'exécute localement. Ces téléchargements
ne sont pas facturés à l'appel ; le premier téléchargement audio nécessite Internet.

Les prix restent lus dans PostgreSQL et les règles dans Neo4j. Le pré-devis
reste à relire et valider par Bruno. La dictée directe enregistre depuis le
navigateur puis envoie l'audio à l'API locale pour transcription par Whisper ;
aucun service de reconnaissance vocale tiers n'est utilisé.