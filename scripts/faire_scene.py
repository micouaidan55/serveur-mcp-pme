"""Construit docs/demo/scene.html : la scène « Matinée à l'Atelier Lumière » rejouée à partir de données réelles.

- appels d'outils et réponse finale : une vraie orchestration de Claude Sonnet 5.5 (evals/resultats/routage-claude-sonnet-5-5.json) ;
- résultats des outils : la vraie routine du 29/11 (evals/resultats_outils.json), recalculée pour le bilan.
L'adresse `scene.html?etape=N` n'affiche que les N premiers messages (pour fabriquer le GIF).

Usage : uv run python scripts/faire_scene.py
"""

import html
import json
import re
from pathlib import Path

DEPOT = Path(__file__).resolve().parents[1]
INVITE = ("Fais le point sur ma matinée à l'Atelier Lumière : trie la boîte, traite les questions de droit du "
          "travail, prépare les relances, lis les réponses des clients et termine par le bilan.")
LIGNES_MAX = 9


def markdown(texte: str) -> str:
    """Juste ce qu'il faut de Markdown : titres, gras, listes à puces (deux niveaux)."""
    sortie, pile = [], []
    for ligne in texte.splitlines():
        brut = ligne.rstrip()
        m = re.match(r"^(\s*)- (.*)$", brut)
        niveau = len(m.group(1)) // 2 + 1 if m else 0
        while len(pile) > niveau:
            sortie.append("</ul>")
            pile.pop()
        while m and len(pile) < niveau:
            sortie.append("<ul>")
            pile.append(1)
        contenu = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(m.group(2) if m else brut.strip()))
        if m:
            sortie.append(f"<li>{contenu}</li>")
        elif brut.startswith("#"):
            n = min(len(brut) - len(brut.lstrip("#")) + 1, 4)
            sortie.append(f"<h{n}>{re.sub(r'^#+ *', '', contenu)}</h{n}>")
        elif contenu:
            sortie.append(f"<p>{contenu}</p>")
    sortie += ["</ul>"] * len(pile)
    return "\n".join(sortie)


def resultat(texte: str) -> str:
    lignes = [l for l in texte.splitlines() if l.strip()]
    coupe = lignes[:LIGNES_MAX] + ([f"… {len(lignes) - LIGNES_MAX} lignes de plus"] if len(lignes) > LIGNES_MAX else [])
    return html.escape("\n".join(coupe))


def main() -> None:
    import sys
    sys.path.insert(0, str(DEPOT))
    from evals.routage import bilan_rejoue
    scene = json.loads((DEPOT / "evals/resultats/routage-claude-sonnet-5-5.json").read_text())["scenes"][0]
    resultats = json.loads((DEPOT / "evals/resultats_outils.json").read_text())
    mesures = {e["outil"]: e for e in json.loads((DEPOT / "evals/resultats/routine.json").read_text())["etapes"]}
    blocs = [f'<div class="msg moi"><div class="qui">Patron de l\'Atelier Lumière</div>{html.escape(INVITE)}</div>']
    faits = []
    for nom, args in scene["appels"]:
        sortie = bilan_rejoue(faits, mesures) if nom == "bilan" else resultats[nom]
        faits.append(nom)
        arg = f' <span class="arg">« {html.escape(args["question"])} »</span>' if "question" in args else ""
        blocs.append(f'<div class="outil"><div class="appel">⚙︎ suite-pme · <b>{nom}</b>{arg}</div>'
                     f'<pre>{resultat(sortie)}</pre></div>')
    blocs.append(f'<div class="msg claude"><div class="qui">Claude</div>{markdown(scene["texte_final"])}</div>')
    page = (DEPOT / "scripts/scene_modele.html").read_text().replace("{{BLOCS}}", "\n".join(blocs))
    (DEPOT / "docs/demo/scene.html").write_text(page, encoding="utf-8")
    print(f"docs/demo/scene.html : {len(blocs)} messages")


if __name__ == "__main__":
    main()
