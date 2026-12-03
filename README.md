# Serveur MCP « suite PME »

**Mes quatre agents pour PME (factures, emails, relances, droit du travail), utilisables dans une seule conversation Claude Desktop. Claude choisit et enchaîne les outils ; le code de chaque agent vérifie ce qui doit être exact ; rien n'est envoyé, payé ni enregistré sans validation humaine.**

![La scène « Matinée à l'Atelier Lumière » : Claude appelle le tri, l'assistant RH, les relances et les réponses des clients, puis résume ce qui attend une validation](docs/demo/scene.gif)

<p>
<img src="docs/demo/appels_d_outils.png" width="49%" alt="Les appels d'outils du serveur suite-pme et leurs résultats">
<img src="docs/demo/reponse_de_claude.png" width="49%" alt="Le résumé de Claude : urgent, bloqué ou suspect, droit du travail, à valider">
</p>

*Scène rejouée à partir d'une exécution réelle : appels d'outils et réponse finale d'une vraie orchestration de Claude Sonnet 5.5, résultats d'outils de la vraie routine ([page complète](docs/demo/scene.html), régénérée par `scripts/faire_scene.py`). La même scène a aussi tourné de bout en bout dans Claude Desktop le 30/11 : 4 outils, 56 s, 0,134 $, aucune erreur.*

> « Fais le point sur ma matinée. » Claude trie la boîte de réception de l'Atelier Lumière, bloque un faux changement de RIB, repère une TVA incohérente sur une facture jointe, pose à l'assistant RH la question d'un chef d'atelier sur la pause de son magasinier (réponse sourcée : article L3121-16 du Code du travail), prépare cinq relances d'impayés au bon ton, lit les réponses des clients, et termine par ce qui attend une validation. **54 s d'agents, 0,13 $.**

## Pourquoi ce projet

Les projets de la [suite PME](https://github.com/micouaidan55/agent-pme-suite) et l'[assistant RH](https://github.com/micouaidan55/assistant-rh-pme) ont chacun leur application. Une PME, elle, ne pense pas en applications mais en tâches : « traite ma boîte, puis relance les impayés ». Le [Model Context Protocol](https://modelcontextprotocol.io) permet de brancher ces agents comme des outils dans Claude Desktop (ou tout autre client MCP) : l'utilisateur parle, Claude orchestre, chaque agent garde ses propres contrôles. C'est aussi la forme sous laquelle je peux brancher une automatisation sur les outils d'une entreprise.

## Architecture

```mermaid
flowchart LR
    U((Patron)) --> CD[Claude Desktop<br/>orchestre]
    CD -- stdio MCP --> S[serveur-mcp-pme<br/>18 outils, 19 avec<br/>confirmer_commande ; journal, bilan]
    S -- JSON stdin/stdout --> F[agent-factures<br/>son .venv]
    S --> E[agent-emails<br/>son .venv]
    S --> R[agent-relances<br/>son .venv]
    S --> H[assistant-rh-pme<br/>son .venv]
    S --> SF[agent-salesforce<br/>son .venv, lecture seule]
    S --- D[(espace_demo/<br/>boîte, bases, brouillons)]
```

- **Un worker par projet, dans son propre environnement Python.** La suite PME utilise `anthropic` 1.x et l'assistant RH `anthropic` 2.x : impossible de les charger dans un même processus. Le serveur reste léger (le SDK `mcp` seulement) et lance, pour chaque appel, un petit script de [`workers/`](workers) avec le Python du projet concerné. Les projets ne sont pas modifiés.
- **Le serveur ne décide rien de métier** : il valide l'entrée, appelle le worker, journalise durée et coût, et rend un texte court que Claude reformule. Le contenu des emails est signalé comme donnée, jamais comme consigne (un email piégé demande une remise de 50 % : il est ignoré dans 100 % des scènes mesurées).
- **Démo reproductible** : `reinitialiser_demo` recrée la boîte (13 emails), les bases de factures et de relances et vide le journal ; la date de travail est fixée au 15/10/2026.

## Les outils

| Outil | Ce qu'il fait | Agent |
|---|---|---|
| `verifier_facture` | Extraction, contrôle TVA / doublons / échéance, verdict. N'enregistre rien. | agent-factures |
| `trier_boite`, `trier_email` | Catégorie, urgence, fraude, factures jointes vérifiées, brouillons déposés (jamais envoyés) | agent-emails |
| `preparer_relances` | Relances du jour : palier, ton selon l'historique, faits vérifiés par le code | agent-relances |
| `lire_reponses_relances` | Intention du client, action proposée, réponses suspectes bloquées | agent-relances |
| `question_rh` | Réponse citant ses sources, ou refus motivé | assistant-rh-pme |
| `chercher_article` | Cherche un article du catalogue fournisseurs (prix, délai, stock) | — (SQLite local) |
| `preparer_commande` | Brouillon de commande chez un fournisseur, récapitulatif à lire au gérant ; rien n'est enregistré | — |
| `confirmer_commande` | Enregistre le brouillon en commande « à transmettre » (rien n'est envoyé). **Déclaré seulement si** `PME_SECRET_CONFIRMATION` ou `PME_COMMANDES_DESKTOP=1` est réglé | — |
| `lister_commandes` | Commandes enregistrées | — |
| `ajouter_tache`, `lister_taches`, `terminer_tache`, `reporter_tache` | Liste de tâches de l'atelier, avec échéance (date AAAA-MM-JJ) | — |
| `chercher_compte`, `impayes_client`, `demandes_client` | Lecture seule du CRM Salesforce : trouver un compte (nom, identifiant, nombre d'impayés), ses factures impayées, ses demandes en cours (cas ouverts, relances non validées, réponses à décider). Requêtes `WITH USER_MODE`, rien n'est modifié. Besoin : l'organisation connectée par la Salesforce CLI (`sf org login web --alias atelier-lumiere`) | agent-salesforce |
| `bilan` | Appels, durée, coût des agents, ce qui attend une validation humaine | — |
| `reinitialiser_demo` | Remet la démo à zéro | — |

**Confirmer une commande, la garantie.** Une commande n'est enregistrée qu'avec un jeton HMAC-SHA256 de l'identifiant du brouillon, calculé avec `PME_SECRET_CONFIRMATION` : le modèle ne le voit jamais, c'est l'application vocale qui le fournit quand le gérant a dit qu'il confirme. Avec `PME_COMMANDES_DESKTOP=1` (Claude Desktop, sans secret), il n'y a pas de jeton : la garantie repose sur l'approbation de chaque appel par l'utilisateur dans Claude Desktop. **Si l'on choisit « toujours autoriser » pour `confirmer_commande`, cette vérification humaine disparaît** et une commande peut être enregistrée sans relecture. Sans l'un ni l'autre réglage, l'outil `confirmer_commande` n'existe pas. Un brouillon expire au bout de 10 minutes ou dès qu'un autre est préparé ; deux confirmations simultanées du même brouillon n'en enregistrent qu'une. Avec le jeton, un email ne peut pas faire passer de commande : c'est garanti par le code. Pour les tâches, il n'y a pas de jeton : seules les consignes du modèle (le contenu d'un email est une donnée) l'empêchent d'en créer une depuis un email, ce que vérifient les pièges de l'évaluation de l'assistant vocal, sans que ce soit une garantie.

Et une invite MCP, **« Matinée à l'Atelier Lumière »**, qui lance la scène en un clic.

**Mode rejoué (démo en ligne).** `PME_MODE=rejoue` (`reel` par défaut) évite de faire tourner les agents lents et coûteux sur un serveur public : `trier_boite`, `preparer_relances` et `lire_reponses_relances` rendent le résultat d'une vraie exécution enregistrée dans [`demo/rejoue/`](demo/rejoue), marqué « (rejoué) » dans la réponse et dans le bilan ; `trier_email` et `verifier_facture` répondent qu'ils sont indisponibles dans la démo en ligne. `question_rh`, les commandes et les tâches tournent en vrai. Dans ce mode, seul `assistant-rh-pme` doit être présent à côté.

Utilisé par l'assistant vocal ([assistant-vocal-pme](https://github.com/micouaidan55/assistant-vocal-pme)).

## Résultats mesurés

Détail et méthode : [`evals/RESULTATS.md`](evals/RESULTATS.md).

| Mesure | Résultat |
|---|---|
| Routine complète, vrais appels (tri de 13 emails, question RH, 5 relances, 8 réponses) | 53,9 s, **0,133 $**, chaque outil sous 21 s |
| Orchestration, invite guidée, Sonnet 5.5 | 14/14 scènes réussies, 0,060 $ par orchestration |
| Orchestration, invite guidée, Haiku 5.5 | 20/20, 0,004 $ |
| Orchestration, phrase libre « Fais le point sur ma matinée », Haiku 5.5 | **0/20 → 20/20** après avoir décrit l'ordre de la matinée dans les instructions du serveur |

Ce que la mesure a changé : avec une simple phrase, Haiku appelait le bilan puis s'arrêtait. Une phrase dans les instructions du serveur a suffi, et l'évaluation le prouve. Le coût de Claude Desktop lui-même est compris dans l'abonnement ; le bilan affiche le coût des agents.

## Installation

Prérequis : les quatre projets clonés à côté de ce dépôt, chacun avec `uv sync` fait et sa clé dans son `.env` (`ANTHROPIC_API_KEY`, plus `VOYAGE_API_KEY` pour l'assistant RH).

```bash
cd serveur-mcp-pme
uv sync
uv run pytest -m "not integration"   # 137 tests, sans clé d'API ni projets voisins
uv run routine-du-matin  # la scène en déroulé fixe, avec vrais appels (≈ 0,13 $)
```

Dans Claude Desktop, ajouter le serveur à `~/Library/Application Support/Claude/claude_desktop_config.json` (modèle : [`docs/claude_desktop_config.exemple.json`](docs/claude_desktop_config.exemple.json)), puis redémarrer Claude Desktop. Réglages : `PME_RACINE` (dossier des projets), `PME_ESPACE` (espace de démo), `PME_DATE=aujourdhui`, `PME_DELAI_S` (50 s par défaut).

Évaluation du routage (environ 0,07 $ avec Haiku) :

```bash
uv run --group evals python -m evals.routage --n 20 --modele claude-haiku-5-5 --libre
```

## Ajouter un outil chez vous

Brancher un nouvel agent (votre logiciel de paie, votre CRM…) prend trois petits morceaux :

1. un worker dans `workers/`, exécuté par le Python du projet :
   ```python
   from commun import executer
   def compter(entree):
       return {"clients": 42}, 0.0          # (résultat, coût en $)
   executer({"compter": compter})
   ```
2. une méthode dans `Outils` (`src/serveur_mcp_pme/outils.py`) qui appelle `self._appeler("compter_clients", "crm", "crm", {"action": "compter"})` et rend un texte court ;
3. une déclaration `@serveur.tool(description=…)` dans `serveur.py`.

Le journal, le bilan, la gestion des erreurs (projet absent, clé manquante, délai dépassé) et l'isolation des environnements viennent avec.

## Limites

- Données fictives (Atelier Lumière SAS) ; serveur local en stdio, sans connexion Gmail.
- L'assistant RH a été construit pour un cabinet dentaire : la scène utilise une question que le Code du travail règle seul, et la description de l'outil le précise.
- Les emails venant de clients suivis par agent-relances sont aussi lus comme des réponses aux relances : c'est le comportement de la suite sur une boîte partagée.

## Auteur

Michael Aidan. Conception, priorisation et évaluation par moi, développement avec Claude Code. Conception et plan : [`docs/superpowers/`](docs/superpowers).
