# Passation — transcription et génération de pré-devis

## Contexte

Le parcours visé est : note du commercial (écrite ou dictée) → extraction des faits → rapprochement avec les produits du référentiel → brouillon de pré-devis. Le problème prioritaire était l’échec intermittent d’Ollama, qui ne renvoyait pas toujours le JSON structuré nécessaire au pré-devis.

Le modèle local configuré au moment des essais est `qwen3-vl:4b`. Le fournisseur doit rester local (`LLM_PROVIDER=ollama`) : ne pas envoyer de notes client à Anthropic ou à un autre service externe sans accord explicite.

## Modifications effectuées

### Transcription audio

- Ajout de `av<19` dans `pyproject.toml` et mise à jour de `uv.lock`. Cela contourne l’incompatibilité observée entre `faster-whisper` et les versions récentes de PyAV lors du décodage audio.
- Ajout de `src/backend/app/rag/transcription_prompt.txt`, avec du vocabulaire courant de chantier/menuiserie, sans inventer de références de produits ou de caractéristiques.
- `src/backend/app/rag/transcription.py` charge ce vocabulaire et le transmet à Whisper comme `initial_prompt`.
- Une absence de parole doit rester une erreur explicite et contrôlée, pas une transcription vide présentée comme une réussite.

### Extraction et génération du pré-devis

- `src/backend/app/agent/extraction.py` ignore le récapitulatif qui suit « je répète », afin de ne pas recompter les quantités. Test ajouté : 4 fenêtres et 3 volets restent 4 et 3 malgré la répétition corrective.
- `src/backend/app/agent/pre_devis.py` envoie au modèle la note originale, au lieu de lui ajouter une reformulation des faits extraits.
- Les produits dont le type n’est pas mentionné dans la note sont écartés du brouillon et signalés dans les questions de confirmation.
- Si aucun âge de bâtiment n’est lu dans la note, l’âge renvoyé par le modèle n’est pas considéré comme fiable : il reste inconnu et doit être demandé.
- Si l’extraction déterministe identifie un usage (par exemple « appartement » → `logement`) différent de celui donné par le modèle, le brouillon retient l’usage lu dans la note et demande une confirmation avant validation.

### Réponse structurée Ollama

- `src/backend/app/rag/rag.py` demande à Ollama de désactiver son mode réflexion (`think: false`), utilise `num_ctx: 8192`, et demande explicitement une réponse JSON conforme au schéma.
- Si la réponse n’est pas un objet JSON exploitable, le backend fait une seule relance avec une instruction JSON renforcée. Si cette relance échoue, il affiche une erreur claire plutôt que de fabriquer un devis.
- Le prompt rappelle de ne pas additionner des quantités qui semblent répétées pour corriger, de renvoyer `null` si l’âge n’est pas précisé, et de ne pas inventer prix ni TVA.

## Vérifications faites

- `tests/test_pre_devis.py -q` : **22 tests réussis** après la correction qui fait prévaloir l’usage extrait de la note.
- Le parcours local complet a été exécuté avec une note UTF-8 contenant quatre fenêtres, une baie vitrée et trois volets roulants. Ollama a produit un brouillon avec les lignes `FEN-PVC-2V × 4`, `BAIE-ALU-240 × 1` et `VR-ELEC × 3`.
- Cette exécution n’a pas validé un clic dans l’interface du navigateur. Si l’interface affiche encore l’erreur JSON, redémarrer le backend pour être certain qu’il charge le code courant, puis récupérer le message du terminal si l’erreur persiste.
- Le brouillon de cet essai demandait encore plusieurs confirmations : âge du bâtiment, éléments de référentiel à confirmer, prix/temps de pose ou règles TVA manquants. Le JSON valide ne signifie donc pas que le devis est prêt à envoyer.

## État Git au moment de la passation

- Branche courante : `feature/tests-et-finitions`, au même commit que `dev` (`6291eac`). Elle n’a pas encore de branche distante associée.
- Aucun commit ni push n’a été effectué pour ces modifications.
- Fichiers modifiés pour ce travail : `src/backend/app/agent/extraction.py`, `src/backend/app/agent/pre_devis.py`, `src/backend/app/rag/rag.py`, `src/backend/app/rag/transcription.py`, `pyproject.toml`, `uv.lock`, `tests/test_extraction.py`, `tests/test_modeles_locaux.py`, `tests/test_pre_devis.py`, et le nouveau `src/backend/app/rag/transcription_prompt.txt`.
- Ne pas faire `git add .` : plusieurs fichiers non suivis sont présents dans `docs/` ainsi que `tests/neo4j_test.py`. Ils ne font pas partie de cette modification. Ce document de passation peut être ajouté séparément si souhaité.

## Prompt pour la prochaine conversation

```text
Tu reprends le projet Bruno AI dans le dépôt bruno_ai. Lis d’abord docs/passation-correctifs-ollama-et-transcription.md et vérifie l’état Git avant toute modification.

Contexte : l’objectif est de transformer des notes de chantier (écrites ou dictées) en brouillon de pré-devis, sans demander aux commerciaux de reformuler leurs notes. Les changements récents visent la stabilité d’Ollama local, l’extraction des quantités, le vocabulaire Whisper et le contrôle des produits/usage. Le modèle utilisé pendant les essais était qwen3-vl:4b.

Ne fais aucun commit ni push sans demande explicite. Ne fais pas `git add .` : le worktree contient des fichiers non suivis sans rapport avec ces correctifs. Ne révèle pas le contenu du `.env` et n’envoie pas de notes clients à une API externe sans accord explicite.

Commence par vérifier les changements réellement présents et les tests. Si l’utilisateur signale encore l’erreur JSON dans l’interface, identifie d’abord si le backend utilise le code courant et récupère l’erreur réelle côté terminal; ne réécris pas les notes et n’ajoute pas de nouvelles règles métier au hasard. Vérifie le parcours complet avec une note encodée en UTF-8 et les quantités attendues : 4 fenêtres, 1 baie et 3 volets. Distingue clairement une réponse JSON valide d’un devis réellement complet : l’âge, la TVA et le temps de pose peuvent encore exiger des confirmations si le référentiel ne les fournit pas.

Réponds en français simple, brièvement et avec des étapes concrètes. N’annonce pas qu’un problème est résolu sans avoir exécuté le test correspondant.
```
