# L'agent de pré-devis

L'agent transforme une note de chantier en brouillon de devis. Il prépare, Bruno valide : rien n'est envoyé au client.

Le modèle de langage lit la note et choisit des produits. Tout le reste est fait par du code : les prix, la pose, la TVA et les totaux. Quand une information manque, l'agent pose une question à Bruno.

Cette page explique aussi les [questions au référentiel](#les-questions-au-référentiel). Les routes, la base et le graphe sont décrits dans [backend.md](backend.md), et les écrans dans [frontend.md](frontend.md).

## Le rôle du modèle

| Le modèle fait | Le modèle ne fait jamais |
|---|---|
| Choisir des produits dans la liste de Bruno | Donner un prix |
| Proposer une quantité | Calculer la pose ou une majoration |
| Dire si c'est un logement ou un local | Choisir un taux de TVA |
| Signaler un doute par une question | Calculer un total |

L'ordre des étapes est fixé par le code. Le modèle ne décide pas de la suite et n'a accès à aucun outil.

## Les étapes

```mermaid
flowchart TD
    N["Note de Bruno"] --> R["1. Lire la note<br/>regex"]
    N --> M["2. Choisir les produits<br/>modèle de langage"]
    R --> C["3. Comparer"]
    M --> C
    C --> P["4. Calculer la pose"]
    P --> T["5. Choisir la TVA"]
    T --> S["6. Enregistrer le brouillon"]
    G[("Graphe Neo4j<br/>règles, temps de pose")] --> P
    G --> T
    C -.-> Q["Questions pour Bruno"]
    P -.-> Q
    T -.-> Q
    S --> B["Bruno corrige et décide"]
    Q --> B
```

Les fichiers sont dans `src/backend/app/`.

| Étape | Ce qui se passe | Fichier |
|---|---|---|
| 1. Lire la note | Des **regex** (des modèles de texte à repérer) trouvent l'année, l'étage, les quantités, les matériaux et les dimensions. Le client est cherché dans la base | `agent/extraction.py` |
| 2. Choisir les produits | Le modèle reçoit la note et la liste des produits de Bruno | `rag/rag.py`, fonction `demander` |
| 3. Comparer | Le code compare la réponse du modèle avec ce que les regex ont lu | `agent/pre_devis.py` |
| 4. Calculer la pose | Temps de pose × quantité × taux horaire, plus les majorations du chantier | `agent/chiffrage.py` |
| 5. Choisir la TVA | Un ordre de décision fixe, avec les taux et les seuils du graphe | `agent/tva.py` |
| 6. Enregistrer | Le brouillon est gardé dans la base | `routes/pre_devis.py` |

Les prix viennent de la table `tarifs_perso`. Les taux de TVA sont expliqués dans [La TVA](backend.md#la-tva).

### Quand la note et le modèle ne disent pas la même chose

| Situation | Ce que fait le code |
|---|---|
| Quantité écrite une seule fois dans la note | La note gagne, et Bruno est prévenu |
| Récapitulatif dans la note (« je répète : … ») | Il fait foi, et Bruno est prévenu si le modèle comptait autrement |
| Plusieurs quantités différentes dans la note | Celle du modèle est gardée, et Bruno doit confirmer |
| Type d'ouvrage absent de la note | Le produit est écarté, avec une question |
| Mauvais matériau, par exemple une fenêtre alu quand la note dit PVC | Le produit est écarté, avec une question |
| Ouvrage écrit dans la note mais oublié par le modèle | Question : « À ajouter ? » |
| Âge du bâtiment donné par le modèle, mais absent de la note | L'âge reste inconnu, avec une question |
| Usage différent entre la note et le modèle | La note gagne, et Bruno doit confirmer |

## Les prompts

Un **prompt** est la consigne donnée au modèle. Les trois premiers sont écrits dans le code Python, le dernier dans un fichier texte.

| Usage | Où | Ce qui est demandé | Réponse attendue |
|---|---|---|---|
| Pré-devis | `rag/rag.py`, `demander` | N'inventer aucune information, choisir seulement les produits fournis, regrouper les quantités, poser une question en cas de doute, ne donner ni prix ni TVA | JSON : âge, usage, lignes, questions |
| Photo | `rag/rag.py`, `lire_note_image` | Recopier fidèlement la note, écrire `[illisible]` si nécessaire | JSON : `note` |
| Référentiel | `rag/referentiel.py`, `_SYSTEME` | Répondre seulement avec les documents fournis, citer leurs codes, dire quand ils ne suffisent pas | JSON : `reponse`, `codes` |
| Dictée | `rag/transcription_prompt.txt` | Ce n'est pas une consigne : c'est du vocabulaire de menuiserie, complété par les noms des clients, pour aider Whisper à bien écrire les mots | Du texte |

Pour le pré-devis, la réponse du modèle a cette forme :

```json
{
  "age_batiment_annees": 48,
  "usage": "logement",
  "lignes": [{"produit": "BAIE-ALU-240", "quantite": 1}],
  "questions": []
}
```

Le format est envoyé avec la demande, avec la liste des codes autorisés. Le code vérifie quand même la réponse.

### Quand la réponse est mauvaise

| Problème | Ce qui se passe |
|---|---|
| La réponse n'est pas du JSON valide | La demande est refaite une fois, avec une consigne plus stricte. Après un deuxième échec, un message demande de relire la note et de réessayer |
| Produit inconnu | Il est écarté, et Bruno est prévenu |
| Même produit répété | Les lignes sont regroupées, et Bruno est prévenu |
| Quantité, âge ou usage invalide | Le calcul s'arrête avec un message |
| Aucun produit reconnu et aucun ouvrage dans la note | Un message demande de préciser les ouvrages |

Pour la photo, une réponse invalide n'est pas redemandée : Bruno doit réessayer.

## Les questions au référentiel

Bruno peut demander, par exemple, « Quelle majoration pour un 3e étage sans ascenseur ? ». Le code est dans `rag/referentiel.py`.

1. Le code lit tout le référentiel dans le graphe : 9 règles, 14 produits et 5 accords.
2. Chaque élément devient un court texte avec son code, par exemple `RGE-BAIE-02` ou `ACCORD-K-Line`.
3. Le modèle reçoit ces textes et la question. Il renvoie une réponse et les codes utilisés.
4. Le code ajoute le texte des sources, puis l'écran affiche le tout.

Trois protections limitent les sources inventées :

| Protection | Comment |
|---|---|
| Une consigne stricte | Le prompt demande de ne répondre qu'avec les documents reçus |
| Des codes vérifiés | Un code absent du graphe est retiré |
| Des textes exacts | Le texte de chaque source vient du graphe, pas du modèle |

Elles garantissent que les sources existent, mais pas que la phrase du modèle est juste. Le choix du graphe est expliqué dans [Le graphe et le GraphRAG](backend.md#le-graphe-et-le-graphrag).

## Les modèles

| Usage | En local | En ligne | Secours en ligne |
|---|---|---|---|
| Pré-devis et référentiel | Ollama, `qwen2.5vl:7b` | Groq, `openai/gpt-oss-120b` | `openai/gpt-oss-20b` |
| Photo | Ollama, `qwen2.5vl:7b` | Groq, `qwen/qwen3.8-27b` | Aucun |
| Dictée | Whisper `small` sur le PC | Groq, `whisper-large-v3` | `whisper-large-v3-turbo` |

Le modèle de secours est utilisé quand la limite gratuite du premier est atteinte.

La variable `LLM_PROVIDER` décide du modèle :

| Valeur | Effet |
|---|---|
| `auto` (par défaut) | Ollama s'il répond en moins de 2 secondes et que son modèle est installé. Sinon Groq, si une clé est renseignée |
| `ollama` | Toujours Ollama et Whisper sur le PC. Rien n'est envoyé à Groq |
| `groq` | Toujours Groq |

Avec `auto` et une clé Groq, Groq prend aussi le relais si Ollama tombe en panne ou dépasse 60 secondes. La note est alors envoyée à Groq. Ce relais ne concerne pas la dictée déjà commencée sur le PC.

Les raisons de ce choix sont dans [Les modèles utilisés](backend.md#les-modèles-utilisés).

## Un exemple complet

Voici une note de test (données fictives) :

```
visite Gaudin 14/10
salon : baie 240 alu RAL 7016 (anthracite) remplace ancienne bois, dépose ok
cuisine fenetre 2v pvc blanc 115x125 env.
maison 1978 -> tva réduite normalement
3 VR élec, motorisation somfy demandée
attention accès jardin étroit, prévoir 2 pers
```

Pour cet exemple, nous avons lancé le vrai code avec les prix de Bruno et les règles du référentiel, lus dans les fichiers CSV. **La réponse du modèle est simulée** : l'exemple montre le calcul, pas la qualité du modèle.

**1. Ce que les regex lisent**

| Information | Valeur | Texte de la note |
|---|---|---|
| Client | M. et Mme Gaudin | « Gaudin » |
| Âge | 48 ans en 2026 | « maison 1978 » |
| Usage | Logement | « maison » |
| Volets roulants | 3 | « 3 VR » |
| Baie et fenêtre | Citées, sans quantité | « baie 240 alu », « fenetre 2v pvc » |
| Dépose | Citée, sans précision | « dépose ok » |
| Accès difficile | Oui | « accès jardin étroit » |

**2. La réponse simulée du modèle** : 1 `BAIE-ALU-240`, 1 `FEN-PVC-2V` et 3 `VR-ELEC`.

**3. Le pré-devis obtenu**

| Ligne | Fourniture HT | Pose HT | Total HT | TVA | Règle |
|---|---|---|---|---|---|
| 1 baie coulissante alu 240 | 2 380,00 € | 4,5 h × 55 € = 247,50 € | 2 627,50 € | 5,5 % | `RGE-BAIE-02` : Uw 1,4 pour un seuil de 1,4 maximum |
| 1 fenêtre PVC 2 vantaux | 612,00 € | 2 h × 55 € = 110,00 € | 722,00 € | 5,5 % | `RGE-FEN-01` : Uw 1,15 pour un seuil de 1,3 maximum |
| 3 volets roulants électriques | 1 485,00 € | 6 h × 55 € = 330,00 € | 1 815,00 € | 5,5 % | `RGE-VOLET-04` : Delta R 0,25 pour un seuil de plus de 0,22 |

Uw et Delta R mesurent l'isolation du produit.

| Total | Montant |
|---|---|
| Fourniture HT | 4 477,00 € |
| Pose HT | 687,50 € |
| Total HT | 5 164,50 € |
| TVA à 5,5 % | 284,05 € |
| **Total TTC** | **5 448,55 €** |

**4. Ce que Bruno doit vérifier**

- Le prix du volet roulant, qui est approximatif dans ses tarifs.
- Les trois produits, reliés à des produits du même type dans le référentiel.
- La dépose : totale (+25 % de pose) ou pose en rénovation ?
- L'accès étroit : faut-il prévoir du personnel ou du matériel en plus ?
- La pose : l'estimation est de 687,50 €, son forfait habituel de 780 €. Quel montant garder ?
- La TVA à 5,5 %, à justifier avec la fiche technique de chaque produit (une question par règle).
- L'attestation de TVA, à faire signer par le client.

**Un cas avec des inconnues.** La note Pasquier dit « 3e étage SANS ascenseur » et « 4 fenêtres pvc 2v », sans l'âge du bâtiment. Avec une réponse simulée de 4 `FEN-PVC-2V`, la pose passe de 440 € à 506 € grâce à `MAJ-CHNT-ACCES-08` (+15 %). La TVA et le total TTC restent vides, et l'agent demande l'âge du bâtiment.

Pour essayer une note avec le vrai modèle, depuis la racine du projet et avec un `.env` rempli :

```bash
uv run python -m backend.app.agent.pre_devis data/05-Notes-de-chantier/note_01.txt
```

Cette commande affiche le résultat sans l'enregistrer. Le dossier `data/` n'est pas sur GitHub : il faut le demander à l'équipe.

## Les tests

| Fichier, dans `tests/` | Tests | Ce qu'il vérifie |
|---|---|---|
| `test_extraction.py` | 20 | La lecture des notes par les regex |
| `test_pre_devis.py` | 29 | La comparaison entre la note et le modèle, les questions, les totaux |
| `test_chiffrage.py` | 9 | La pose, les majorations, le forfait |
| `test_tva.py` | 8 | Le choix des taux |
| `test_modeles_locaux.py` | 28 | Le choix du modèle, les relais et les messages d'erreur |
| `test_routes_pre_devis.py` | 22 | Les routes du pré-devis et du référentiel |

Tous passent. La commande est dans [Les tests](backend.md#les-tests) du backend.

Dans ces tests, les réponses des modèles, du graphe et de la base sont simulées. Ils prouvent que le code réagit bien à une réponse donnée. Ils ne prouvent pas que :

- le vrai modèle choisit les bons produits ;
- une photo ou une dictée est bien lue ;
- les réponses au référentiel sont justes ;
- Ollama, Groq et Neo4j répondent.

## Nos choix

- **Le modèle choisit, le code calcule.** Un modèle peut se tromper dans un calcul sans le dire. Le code donne toujours le même résultat, et on peut le tester.
- **La note passe avant le modèle** quand elle est claire. Le modèle reçoit la note d'origine, sans les résultats des regex : les deux lectures peuvent donc être comparées.
- **Une question vaut mieux qu'une supposition.** Un total vide se voit, un total faux non.
- **Pas de TVA à 5,5 % sans performance connue.** Pour un logement de plus de 2 ans, le code reste alors à 10 %.
- **Chaque taux donne sa règle**, pour que Bruno puisse la vérifier.

## Les limites

- **Le choix des produits par le vrai modèle n'est pas mesuré.** Il faudrait de vraies notes de Bruno, avec le bon devis pour chacune.
- **Un étage écrit en lettres n'est pas lu.** « 3e étage sans ascenseur » ajoute 15 % de pose, mais « troisième étage sans ascenseur » n'ajoute rien, sans question à Bruno. C'est important pour la dictée.
- **L'usage peut venir du modèle seul.** Si la note dit seulement « immeuble », le choix du modèle entre logement et local est gardé sans question. Or il change la TVA.
- **Une quantité absente de la note n'est pas signalée par le code.** Dans l'exemple, « 1 baie » et « 1 fenêtre » viennent du modèle. Bruno doit les relire.
- **Seuls les produits de ses tarifs peuvent être proposés.** La fenêtre cintrée de la note Pasquier devient une fenêtre normale, avec une question.
- **La TVA à 5,5 % reste à prouver.** La performance est celle d'un produit du même type, pas forcément celle du produit posé.
- **Les regex connaissent les mots de nos notes de test.** De vraies notes auront d'autres abréviations et d'autres fautes.
- **Le référentiel ne connaît pas les clients.** À « Quelle TVA pour la baie des Gaudin ? », le modèle ne peut donner que la règle et ses conditions : il ne connaît pas l'âge de leur maison.
- **En ligne, les notes, les photos et les sons sont envoyés à Groq.** Avec de vrais clients, il faudrait leur accord, ou un modèle sur nos propres serveurs.

Les autres limites, comme les produits sans temps de pose, sont dans [backend.md](backend.md#les-limites).
