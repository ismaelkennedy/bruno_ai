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

Pendant la génération, l'écran Pré-devis affiche les étapes signalées par l'API.
L'analyse du modèle peut prendre le plus de temps ; aucun pourcentage fictif
n'est affiché.

Chaque pré-devis généré est enregistré et peut être retrouvé depuis le tableau
de bord ou la liste Pré-devis. Les corrections doivent être enregistrées avant
de quitter la fiche. Les devis historiques du tableau de bord ouvrent une fiche
reconstituée à partir des données importées ; elle ne remplace pas le PDF original.

## Vérifier l'état de l'outil

Ouvrir **État de l'outil** dans le menu pour contrôler PostgreSQL, Neo4j, les
tarifs, Ollama et le modèle Whisper. Le contrôle est en lecture seule : il ne
génère ni ne sauvegarde de devis et ne télécharge aucun modèle. Il confirme la
présence de l'API Anthropic, mais ne la contacte pas. À noter : les questions
posées dans la page Référentiel utilisent encore cette API externe.

Un statut opérationnel confirme la disponibilité des services, pas la justesse
métier des règles ni la qualité d'un devis. Il faut toujours relire et tester
les calculs avec un cas fictif.

Le tableau de bord distingue les devis signés, les devis envoyés/relancés et les
ventes facturées du journal comptable. Une vente facturée ne prouve pas qu'elle
a été payée : les encaissements bancaires ne sont pas rapprochés. La page
**Tous les devis** sépare les pré-devis des devis du suivi commercial.