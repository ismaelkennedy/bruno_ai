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