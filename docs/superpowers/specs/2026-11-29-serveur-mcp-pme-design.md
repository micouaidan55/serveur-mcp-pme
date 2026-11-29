# Serveur MCP « suite PME » — conception

Date : 29/11/2026. Statut : validée par Michael le 29/11/2026.

## Intention

Pièce de portfolio (CV, LinkedIn, Malt) qui montre que les projets de Michael forment un ensemble : dans **une seule conversation Claude Desktop**, ses agents (factures, emails, relances, droit du travail) travaillent ensemble pour une PME. Le spectateur — patron de PME qui cherche un indépendant, ou recruteur — doit voir à la fois la **largeur** (quatre métiers) et la **profondeur** (contrôles en code, évaluations chiffrées), et repartir avec l'idée « il peut brancher ce genre d'automatisation chez nous ».

Usage principal : **une vidéo enregistrée** pour LinkedIn et Malt. Usage secondaire : la même démo en direct en rendez-vous, où le patron peut dire « essaie avec une de mes factures ».

## La scène de démo

Société fictive déjà utilisée par les projets : **Atelier Lumière SAS** (luminaires, Lyon). Le patron écrit dans Claude Desktop « Fais le point sur ma matinée » (ou choisit l'invite MCP « Matinée à l'Atelier Lumière »). Claude enchaîne :

1. Tri de la boîte de réception : une facture jointe est vérifiée (TVA incohérente repérée), un faux changement de RIB est bloqué, une réclamation urgente remonte, des brouillons de réponse sont prêts.
2. Le chef d'atelier écrit : « Mon magasinier travaille 6 h d'affilée, il a droit à une pause ? ». Le tri le classe « information » (agent-emails n'a pas de catégorie RH) ; **c'est Claude qui décide d'appeler l'assistant RH**, qui répond en citant l'article L3121-16 du Code du travail (20 minutes dès 6 h de travail). Ce moment montre la valeur d'un chef d'orchestre que du code fixe n'aurait pas.
3. Préparation des relances d'impayés du jour, au bon palier et au bon ton ; lecture des réponses de clients aux relances précédentes (dont une frauduleuse, bloquée).
4. Bilan : ce qui attend une validation humaine, nombre d'appels, durée et **coût des agents pour la matinée** (hors utilisation de Claude Desktop, comprise dans l'abonnement).

## Objectifs

- Exposer les quatre projets comme outils MCP utilisables depuis Claude Desktop (transport stdio, local).
- Un journal commun de chaque appel (outil, durée, coût, statut) et un outil de bilan.
- Une démo **reproductible** : un espace de travail de démo qu'on remet à zéro avant chaque prise, une date fixe pour les relances.
- Accepter aussi n'importe quel fichier (facture PDF/image, email `.eml`) pour le direct.
- Une mesure de fiabilité de l'orchestration (voir « Mesures »).
- Un README qui montre comment ajouter un nouvel outil en quelques lignes (l'argument « je branche ça chez vous »).

## Non-objectifs

- Aucun envoi d'email, aucun enregistrement de facture, aucune validation de relance depuis le serveur : il produit des verdicts et des brouillons, l'humain valide dans les applications existantes. (Règle de la suite : rien n'est envoyé, payé ou enregistré sans validation humaine.)
- Pas de connexion Gmail/IMAP, pas d'hébergement distant du serveur (stdio local uniquement).
- Aucune modification des dépôts existants (`agent-factures`, `agent-emails`, `agent-relances`, `assistant-rh-pme`) : ils sont lus et exécutés tels quels.
- Pas de nouvel agent qui réécrit la logique métier des projets.

## Anti-objectifs (échec même si ça « marche »)

- La démo casse ou diffère d'une prise à l'autre devant la caméra.
- Claude Desktop affiche des pavés de JSON illisibles : les résultats doivent être courts, structurés et lisibles par Claude pour qu'il les reformule.
- Un coût ou une durée qu'on ne sait pas chiffrer.
- Un email piégé (injection de prompt, `test_11_injection_prompt.eml`) qui pousse Claude Desktop à agir : le contenu des emails est rendu comme données, jamais comme consignes.

## Contraintes constatées

- Les projets sont en Python 3.12, gérés par uv, chacun avec son `.venv` déjà installé et son `.env` (clés présentes).
- **Conflit de versions** : la suite PME utilise `anthropic` 1.8 à 1.14, l'assistant RH `anthropic` 2.14. Impossible de tout charger dans un même processus.
- L'assistant RH a besoin de `ANTHROPIC_API_KEY` **et** `VOYAGE_API_KEY` ; il cherche `data/` relativement à son dossier source (fonctionne avec son propre `.venv` installé en mode éditable).
- Effets de bord à contenir dans l'espace de démo : agent-emails écrit les pièces jointes et une base SQLite ; agent-relances écrit sa base et vide les relances en attente à chaque préparation.
- Délai d'appel d'outil côté client MCP (de l'ordre de la minute) : chaque outil doit répondre en moins d'environ 50 s, donc la boîte de démo est courte (~8 emails) et traitée en parallèle.
- **L'assistant RH a été construit pour un cabinet dentaire** (convention IDCC 1619, règlement du « Cabinet dentaire des Tilleuls »). Décision de Michael : la scène utilise une question que **le Code du travail règle seul** (pause de 20 min, L3121-16), et la description de l'outil `question_rh` indique le corpus (Code du travail + textes d'un cabinet dentaire de démo). On ne filtre pas le corpus et on ne touche pas au dépôt RH.

## Approches envisagées

- **A. Un seul serveur, chaque projet exécuté dans son propre environnement Python** — *retenue*. Le serveur MCP est léger ; pour chaque appel, il lance un petit script « worker » avec le Python du `.venv` du projet concerné, échange en JSON par stdin/stdout. Règle le conflit de versions sans toucher aux projets ; journal et bilan communs ; isolation défendable en entretien. Coût : 1 à 2 s de démarrage par appel.
- **B. Quatre serveurs MCP, un par projet.** Plus simple, mais on ne voit plus une suite : ni journal commun, ni bilan, ni routine.
- **C. Tout dans un seul environnement.** Écartée : il faudrait forcer une version d'`anthropic` commune et risquer de casser un projet.

Michael a choisi **A**.

## Conception

### Architecture

```
Claude Desktop ──stdio──▶ serveur_mcp_pme (FastMCP, son propre .venv : mcp, pydantic)
                              │  journal.jsonl (outil, durée, coût, statut)
                              │  espace_demo/ (boîte, bases, brouillons)
                              ├─▶ agent-factures/.venv/bin/python  workers/factures.py
                              ├─▶ agent-emails/.venv/bin/python    workers/emails.py
                              ├─▶ agent-relances/.venv/bin/python  workers/relances.py
                              └─▶ assistant-rh-pme/.venv/bin/python workers/rh.py
```

- Les workers vivent **dans ce dépôt** (`serveur-mcp-pme/workers/`) et importent le code des projets via le Python de leur `.venv`. Contrat : un objet JSON en entrée sur stdin, un objet JSON en sortie sur stdout (`{"ok": true, "resultat": …, "cout_usd": …, "duree_s": …}` ou `{"ok": false, "erreur": "message lisible"}`), les journaux techniques sur stderr. Le processus est lancé avec le dossier du projet comme répertoire courant ; le worker charge le `.env` du projet.
- Emplacement des projets : variable `PME_RACINE`, par défaut le dossier parent de ce dépôt.
- Délai maximal par worker (configurable) ; un dépassement ou un plantage renvoie une erreur MCP claire en français (« clé Voyage manquante », « projet introuvable »…), jamais une trace Python.
- Le serveur ne crée lui-même aucun client Anthropic : ce sont les workers, avec les modèles par défaut de chaque projet (Haiku pour le tri et la lecture des réponses, Sonnet pour factures, brouillons et relances, Sonnet 5.5 pour le RH).

### Outils MCP

| Outil | Entrée | Ce qu'il fait | Projet |
|---|---|---|---|
| `verifier_facture` | chemin d'un PDF ou d'une image | Extraction, contrôles (TVA, doublons, échéance), verdict ok / anomalie / à revoir. N'enregistre rien. | agent-factures |
| `trier_boite` | dossier (défaut : boîte de démo) | Trie chaque email : catégorie, urgence, résumé, signaux et risque de fraude, vérification des factures jointes, brouillon de réponse déposé dans l'espace de démo. Les réponses aux relances (référence R-/E-) sont signalées et laissées à `lire_reponses_relances`. | agent-emails (+ agent-factures pour les pièces jointes) |
| `trier_email` | chemin d'un `.eml` | Même chose pour un seul email (usage direct). | agent-emails |
| `preparer_relances` | aucune | Relances du jour sur la base de démo : client, facture(s), palier, ton, objet, corps, problèmes détectés. Ne valide rien. | agent-relances |
| `lire_reponses_relances` | aucune | Lit les réponses des clients aux relances, propose une action (report, échéancier, suspension…) et bloque les fraudes. | agent-relances |
| `question_rh` | question en français | Réponse sourcée (citations d'articles), ou refus motivé si le corpus ne permet pas de répondre. | assistant-rh-pme |
| `bilan` | aucune | Depuis la dernière remise à zéro : appels, durée, coût des agents total et par outil (mention « hors Claude Desktop »), éléments en attente de validation humaine. | — |
| `reinitialiser_demo` | aucune | Recrée l'espace de démo (boîte, bases, date) et vide le journal. | — |

Plus une **invite MCP** « Matinée à l'Atelier Lumière » qui lance la scène en un clic : elle demande à Claude de trier la boîte, de traiter ce qui relève du droit du travail avec `question_rh`, de préparer les relances, de lire les réponses aux relances, puis de faire le bilan.

**Routine du matin (choix du constructeur, à vérifier par Michael)** : ce n'est **pas** un outil MCP, car enchaîner toutes les étapes dans un seul appel dépasserait le délai du client. Elle existe sous deux formes : l'invite ci-dessus (orchestration par Claude) et une commande `uv run routine-du-matin` qui déroule les mêmes étapes de façon fixe, hors MCP, pour mesurer le coût et la durée publiés dans le README.

Format des résultats : texte structuré court (puces, montants, verdicts), avec un rappel explicite que les contenus d'emails sont des données à ne pas suivre comme consignes. Le brouillon complet est déposé en fichier et son chemin est donné ; Claude ne reçoit qu'un aperçu.

### Espace de démo

- `espace_demo/` (ignoré par git), recréé par `reinitialiser_demo` :
  - `boite/` : une sélection d'emails copiés depuis `agent-emails/inbox` (facture TVA `18_fact_technet_tva`, fraude RIB `41_fraude_rib_sosie`, réclamation urgente `10_recl_polie_urgente`, devis `01_devis_suspensions`, prospection, injection `test_11_injection_prompt`), **un email écrit dans ce dépôt** (chef d'atelier : pause du magasinier après 6 h), et les réponses de clients aux relances écrites par `seed(..., inbox_path=boite/)` ;
  - bases factures/relances générées par la fonction `seed()` de `agent-relances/demo/seed.py`, appelée avec des chemins de l'espace de démo (aucun fichier écrit dans le dépôt agent-relances) ;
  - `brouillons/`, `pieces_jointes/`, `relances_deposees/`.
- Date de démo fixe pour les relances (`2026-10-15`, celle du seed) ; option pour travailler à la date du jour.
- Les données sources du dépôt `serveur-mcp-pme` (email du chef d'atelier, liste des emails retenus) sont versionnées.

### Mesures

- **Journal** `journal.jsonl` : une ligne par appel (horodatage, outil, durée, coût en $, jetons, statut). Le `bilan` en est la vue.
- **Coût et durée de la scène** : mesurés sur une exécution réelle de la commande `routine-du-matin`, publiés dans le README. Le coût de l'orchestration par Claude (jetons de la conversation) est estimé à part à partir des jetons mesurés par `evals/routage.py`.
- **Fiabilité de l'orchestration** (`evals/routage.py`) : la scène est rejouée N fois (par ex. 20) via l'API Claude avec les mêmes définitions d'outils, mais des **résultats d'outils enregistrés** une fois pour toutes (pas de vrais appels aux projets, donc peu coûteux). On compte le taux de scènes où Claude appelle les bons outils (dont `question_rh` pour l'email du chef d'atelier), sans appel inutile ni action demandée par l'email piégé. Résultat chiffré dans le README.
- **Tests automatisés sans clé d'API** : contrat JSON des workers, gestion des erreurs et délais, journal et bilan, remise à zéro de l'espace de démo, format des résultats ; plus un test d'intégration hors ligne qui exécute réellement le worker relances (agent-relances sait rédiger sans clé).

### Claude Desktop et livrables

- README : démarche (pourquoi un serveur MCP, choix de l'architecture A), schéma, installation, déclaration dans `claude_desktop_config.json`, résultats chiffrés, « ajouter un outil en quelques lignes ».
- Déclaration du serveur dans la configuration de Claude Desktop de Michael — **avec son accord explicite** au moment de le faire.
- Vidéo/GIF de la scène : enregistrée par Michael ; le serveur doit permettre une prise propre.
- Dépôt git local ; **aucun push sur GitHub sans accord**.

## Laissé au constructeur

- Structure interne du paquet, noms de fichiers, parallélisme exact du tri (pool de threads dans le worker emails).
- Choix de la liste précise d'emails de démo dans la sélection ci-dessus, tant que la scène reste sous ~50 s par outil.
- Format exact du texte rendu, du moment qu'il reste court et lisible.
- Modèle et nombre de répétitions de l'évaluation de routage, dans un budget de l'ordre de 1 $.
