# Le front

Le front est le site que Bruno utilise, sur ordinateur ou sur téléphone. Il affiche ses chiffres, ses alertes et ses devis, et l'aide à préparer un pré-devis à partir d'une note de chantier.

L'outil prépare, Bruno valide : rien n'est envoyé au client.

Les calculs et les données viennent de l'API, décrite dans [backend.md](backend.md). La préparation du pré-devis est expliquée dans [agent.md](agent.md).

## Les écrans

| Écran | Adresse | Ce que Bruno voit et peut faire |
|---|---|---|
| Ma journée | `/` | Les tâches en retard, celles du jour, les chantiers de la semaine et trois chiffres clés. Il peut commencer un pré-devis |
| Pré-devis | `/pre-devis` | La zone pour saisir une note, et la liste des pré-devis enregistrés |
| Un pré-devis | `/pre-devis/:id` | Les lignes, les questions et les totaux. Il peut corriger, enregistrer, valider ou rejeter |
| Tous les devis | `/devis` | Les pré-devis et les devis du suivi, avec une recherche et des filtres par statut et par date |
| Un devis | `/devis/:numero` | Le détail d'un ancien devis, en lecture seule |
| Mes chiffres | `/chiffres` | Devis en cours, taux de signature, devis signés, ventes facturées, graphique par mois et chantiers de la semaine |
| Référentiel | `/referentiel` | Une question, une réponse, et les sources utilisées |
| Alertes | `/alertes` | Sept listes : TVA sans attestation, accords fournisseurs, devis sans réponse, heures dépassées, équipes prévues deux fois, prix d'achat en hausse, comptabilité à vérifier |
| État de l'outil | `/monitoring` | Les services qui répondent ou non, et le modèle utilisé |

Sur toutes les pages, une cloche montre ce qu'il y a à faire, du plus urgent au moins urgent. Un clic mène à l'alerte ou à la page concernée.

Dans « Ma journée », une tâche disparaît quand les données changent, par exemple quand un pré-devis est validé. Bruno n'a rien à cocher.

## Les dossiers

Le front est écrit en React et TypeScript, et construit avec Vite. Tout est dans `src/frontend/src/`.

| Dossier | Contenu |
|---|---|
| `app/` | `router.tsx` : les adresses des pages. `Layout.tsx` : le menu et la barre du haut |
| `pages/` | Un fichier par écran |
| `components/domain/` | Les éléments propres au métier de Bruno |
| `components/ui/` | Les éléments simples : bouton, carte, badge, message d'erreur, icônes |
| `api/client.ts` | L'envoi des requêtes et la lecture des étapes du pré-devis |
| `api/services/index.ts` | Une fonction par appel à l'API |
| `api/mocks/` | Les données fictives du mode démonstration |
| `types/api.ts` | Le format des données échangées avec l'API |
| `hooks/` | Le chargement des données, la dictée, la détection du téléphone ou de la caméra |
| `lib/` | Le format des montants et des dates, les totaux du devis, la liste « À faire » |

Les composants les plus importants :

| Composant | Rôle |
|---|---|
| `ZoneNote` | La zone de saisie : texte, photo ou voix |
| `PriseDeVue` | La photo avec la caméra de l'ordinateur |
| `Tampon` | Le statut du pré-devis : brouillon, validé par Bruno, rejeté |
| `ClocheAFaire` | La liste « À faire » |
| `BandeauAVerifier` | Le message qui signale les anciens devis à vérifier |

## Les routes appelées

Le rôle de chaque route est expliqué dans [les routes de l'API](backend.md#les-routes-de-lapi).

| Écran | Routes appelées |
|---|---|
| Toutes les pages | `GET /alertes` et `GET /dashboard`, pour le menu et la cloche |
| Ma journée | `GET /dashboard`, `GET /alertes`, `GET /pre-devis?statut=brouillon`, et les routes de la saisie |
| Saisie d'une note | `POST /pre-devis/progression`, `POST /pre-devis/lire-photo`, `POST /pre-devis/transcrire-audio` |
| Pré-devis (liste) | `GET /pre-devis` |
| Un pré-devis | `GET /pre-devis/{id}`, `PATCH /pre-devis/{id}`, `POST /pre-devis/{id}/decision` |
| Tous les devis | `GET /pre-devis`, `GET /devis` |
| Un devis | `GET /devis/{numero}` |
| Mes chiffres | `GET /dashboard` |
| Référentiel | `POST /referentiel/question` |
| Alertes | `GET /alertes` |
| État de l'outil | `GET /monitoring` |

## Le parcours d'un pré-devis

```mermaid
flowchart TD
    E["Note écrite"] --> N["Texte de la note"]
    P["Photo"] -->|lue par le modèle| N
    V["Dictée ou fichier audio"] -->|transcrit par Whisper| N
    N --> R["Bruno relit le texte"]
    R --> G["Générer : les étapes s'affichent"]
    G --> F["Brouillon : lignes, questions, totaux"]
    F --> C["Bruno corrige"]
    C --> D{"Sa décision"}
    D -->|Valider| OK["Validé et enregistré"]
    D -->|Rejeter| KO["Rejeté"]
```

1. **Saisir.** Bruno écrit, dicte ou photographie sa note. Il peut aussi choisir un fichier : une image de 10 Mo maximum, ou un son de 25 Mo maximum.
2. **Relire.** La photo et la dictée deviennent du texte dans la même zone. Bruno le corrige avant de lancer le calcul.
3. **Attendre.** L'écran affiche l'étape en cours, parmi sept :

   | Étape envoyée par l'API | Texte affiché |
   |---|---|
   | `tarifs` | Lecture des tarifs personnels |
   | `lecture_note` | Repérage des informations dans la note |
   | `modele` | Analyse et choix des produits par le modèle d'IA |
   | `referentiel` | Recherche des références et règles dans Neo4j |
   | `pose` | Calcul de la pose et des majorations |
   | `tva` | Application des règles de TVA et calcul des totaux |
   | `enregistrement` | Enregistrement du brouillon |

4. **Lire les questions.** Elles sont dans le cadre « À vérifier avant de valider ».
5. **Corriger.** Bruno peut changer la quantité, le prix et la TVA, supprimer une ligne ou ajouter une ligne manuelle. Il peut aussi ouvrir « Modifier la note » pour corriger la transcription et créer un nouveau brouillon. Les totaux se mettent à jour. Si la quantité change, la pose change en proportion. « Enregistrer le brouillon » garde les corrections de lignes.
6. **Décider.** « Valider le devis » demande une confirmation. « Rejeter » n'en demande pas. Dans les deux cas, l'écran rappelle que rien n'a été envoyé au client.

## Ce qui est inconnu

Une information inconnue est affichée comme telle. Elle n'est jamais remplacée par zéro.

| Information | Ce que l'écran affiche |
|---|---|
| TVA | Une liste en orange, sur « à confirmer ». Le bouton « Valider le devis » reste bloqué tant qu'un taux manque |
| Pose | « Pose non chiffrée (hors total) ». Un message rappelle que le total HT est partiel |
| Total TTC | « À confirmer », si une TVA ou une pose manque |
| Prix incertain | Un badge « prix à vérifier » |
| Client | « sans client », ou « Client à confirmer » dans la liste |
| Âge du bâtiment | « âge inconnu » |
| TVA d'un ancien devis | « Inconnue » |

## Les messages d'erreur

| Situation | Message affiché |
|---|---|
| L'API ne répond pas | « Le serveur ne répond pas. Vérifiez votre connexion. » |
| Erreur pendant le calcul du pré-devis | Le message précis de l'API |
| Limite de Groq atteinte pendant ce calcul | « Limite gratuite de Groq atteinte sur les deux modèles : réessayez dans une minute (ou demain si le quota du jour est épuisé). » |
| Erreur sur une autre route | « Erreur du serveur (code HTTP). » |
| Fichier trop lourd | « Fichier trop lourd (10 Mo maximum). », ou 25 Mo pour un son |
| Micro refusé | « Accès au micro refusé : autorisez-le dans les réglages du navigateur. » |

## Lancer le front

### En local

Il faut Node.js 20.19 ou plus (ou 22.12 ou plus) et l'API lancée. Pour démarrer les deux services,
voir le [guide de lancement à la racine](../README.md#lancer-le-projet-en-local-windows).

```bash
cd src/frontend
npm ci
npm run dev
```

Avant `npm run dev`, il faut remplir le fichier `.env` du dossier `src/frontend` :

| Variable | Valeur en local | Utilité |
|---|---|---|
| `VITE_API_URL` | `http://localhost:8000` | L'adresse de l'API |
| `VITE_USE_MOCKS` | `false` | `false` : la vraie API. Toute autre valeur : des données fictives |

Attention : dans `.env.example`, l'adresse est vide et `VITE_USE_MOCKS` vaut `true`. Sans changement, le site montre des données fictives. En bas du menu, il indique « Démo : données fictives » ou « Données réelles ».

Le site est sur http://localhost:5173.

### En ligne

Le front est prévu pour Vercel :

| Réglage | Valeur |
|---|---|
| Dossier racine du projet | `src/frontend` |
| `VITE_API_URL` | L'adresse de l'API sur Render |
| `VITE_USE_MOCKS` | `false` |

- Ces variables sont lues pendant la construction du site : après un changement, il faut le redéployer.
- Elles sont visibles dans le navigateur : il ne faut y mettre aucun mot de passe.
- L'adresse du site doit être dans `FRONT_ORIGINS`, côté API. Sinon, le navigateur bloque les appels.
- `vercel.json` renvoie toutes les adresses vers l'application, pour qu'un lien direct vers une page fonctionne.

### Vérifier le code

| Commande | Ce qu'elle vérifie |
|---|---|
| `npm run lint` | Les erreurs courantes dans le code |
| `npm run build` | Les types, puis la construction du site |

## Nos choix

- **Bruno relit la note avant le calcul.** Une erreur de lecture se corrige plus facilement dans le texte que dans le devis.
- **L'écran montre les vraies étapes, sans pourcentage.** Nous ne savons pas combien de temps le modèle va prendre : un pourcentage serait inventé.
- **Les totaux se mettent à jour tout de suite.** Le front les calcule pendant les corrections. À la validation, l'API refait le calcul, et c'est son résultat qui est gardé.
- **Tous les appels passent par `client.ts`.** Les erreurs de connexion sont donc traitées à un seul endroit.
- **Il existe un mode démonstration.** Il permet de travailler sur les écrans sans lancer l'API.

## Les limites

- **Il n'y a pas de tests automatiques du front.** Seuls `npm run lint` et `npm run build` le vérifient. Ils ne prouvent pas qu'un écran fonctionne.
- **Bruno ne peut pas répondre aux questions dans l'écran.** Il corrige les lignes, ajoute une ligne manuelle ou recalcule depuis une note plus complète. Il ne peut pas modifier le client, l'âge du bâtiment ou la pose.
- **Un pré-devis peut être validé sans toute la pose.** La fenêtre de confirmation indique « TTC à confirmer ». L'API renvoie un avertissement, mais l'écran ne l'affiche pas, et le total gardé ne compte pas la pose manquante.
- **Un pré-devis validé puis rouvert peut montrer d'anciennes lignes.** Les corrections validées sont bien dans la base, mais la page relit le dernier brouillon enregistré. Pour éviter cet écart, il faut enregistrer le brouillon avant de valider.
- **Certaines erreurs sont peu claires.** Pour la photo, la dictée et le référentiel, l'écran montre seulement un code, même quand la limite de Groq est atteinte.
- **Le texte affiché pendant la dictée est faux en ligne.** Il dit que la transcription se fait « sur ce PC », alors que le son est envoyé à Groq.
- **Les photos doivent être en JPEG, PNG ou WebP.** L'API refuse les autres formats, comme le HEIC de certains téléphones.
- **Le mode démonstration n'est pas complet.** Le détail d'un devis, un pré-devis rouvert et l'état de l'outil ont toujours besoin de l'API.
- **Il n'y a pas de connexion par mot de passe.** Avec de vraies données, il faudrait protéger le site et l'API.
