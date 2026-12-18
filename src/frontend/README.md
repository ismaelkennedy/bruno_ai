# Front du Copilote de Bruno

Application React + TypeScript construite avec Vite. Elle appelle l'API FastAPI de `src/backend`.

## Lancer

```bash
cp .env.example .env   # VITE_API_URL=http://localhost:8000 et VITE_USE_MOCKS=false
npm install
npm run dev            # http://localhost:5173
```

Avec `VITE_USE_MOCKS=true`, le front affiche des données fictives sans API (utile pour travailler
sur l'interface seule). Les variables `VITE_` sont visibles dans le navigateur : aucun secret ici.

| Commande | Rôle |
|---|---|
| `npm run dev` | Serveur de développement |
| `npm run build` | Vérifie les types (`tsc -b`) puis construit `dist/` |
| `npm run lint` | Contrôle du code (oxlint) |
| `npm run format` | Mise en forme (prettier) |

## Organisation

| Dossier | Contenu |
|---|---|
| `src/pages` | Un fichier par écran : accueil, tableau de bord, alertes, devis, pré-devis, référentiel, état de l'outil |
| `src/components` | `ui` : éléments génériques ; `domain` : éléments propres au métier de Bruno |
| `src/api` | `client.ts` (appels HTTP), `services` (une fonction par route), `mocks` (données fictives) |
| `src/types/api.ts` | Le contrat avec l'API : mêmes noms de champs que les schémas Pydantic du back |
| `src/hooks` | Chargement des données, dictée au micro, titre de page, type d'appareil |
| `src/lib` | Mise en forme à la française (montants, dates), totaux du devis au centime près, liste « À faire » tirée des alertes |

## Déploiement (Vercel)

Dossier racine du projet Vercel : `src/frontend`. Variables : `VITE_API_URL` (adresse de l'API sur
Render) et `VITE_USE_MOCKS=false`. `vercel.json` renvoie toutes les adresses vers `index.html`
pour que les liens directs vers une page fonctionnent.
