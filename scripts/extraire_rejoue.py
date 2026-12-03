"""Régénère demo/rejoue/*.txt à partir des vrais résultats enregistrés (evals/resultats_outils.json).

Usage : uv run python scripts/extraire_rejoue.py
"""

import json
from pathlib import Path

DEPOT = Path(__file__).resolve().parents[1]
OUTILS = ("trier_boite", "preparer_relances", "lire_reponses_relances")


def main() -> None:
    resultats = json.loads((DEPOT / "evals" / "resultats_outils.json").read_text(encoding="utf-8"))
    sortie = DEPOT / "demo" / "rejoue"
    sortie.mkdir(parents=True, exist_ok=True)
    for outil in OUTILS:
        (sortie / f"{outil}.txt").write_text(resultats[outil], encoding="utf-8")
        print(f"demo/rejoue/{outil}.txt")


if __name__ == "__main__":
    main()
