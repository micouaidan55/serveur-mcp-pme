"""Routine du matin, en déroulé fixe hors MCP : mesure la durée et le coût de la scène de démo.

Usage : uv run routine-du-matin [--sans-reinitialiser] [--json evals/resultats/routine.json]
                                [--enregistrer evals/resultats_outils.json]
"""

import argparse
import json
import time
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from serveur_mcp_pme.config import Config
from serveur_mcp_pme.outils import Outils

QUESTION_DEMO = "Mon magasinier travaille 6 h d'affilée le matin sans s'arrêter : a-t-il droit à une pause ?"


def executer_routine(outils: Outils, reinitialiser: bool = True) -> dict:
    etapes_prevues = [("trier_boite", ()), ("question_rh", (QUESTION_DEMO,)), ("preparer_relances", ()),
                      ("lire_reponses_relances", ()), ("bilan", ())]
    if reinitialiser:
        etapes_prevues.insert(0, ("reinitialiser_demo", ()))
    etapes = []
    for nom, args in etapes_prevues:
        avant = len(outils.journal.lire())
        debut = time.perf_counter()
        try:
            texte, statut = getattr(outils, nom)(*args), "ok"
        except ToolError as exc:
            texte, statut = str(exc), "erreur"
        nouvelles = outils.journal.lire()[avant:] if nom != "reinitialiser_demo" else []
        etapes.append({"outil": nom, "args": list(args), "statut": statut,
                       "duree_s": round(time.perf_counter() - debut, 2),
                       "cout_usd": round(sum(l["cout_usd"] for l in nouvelles), 6), "texte": texte})
    return {"etapes": etapes, "duree_s": round(sum(e["duree_s"] for e in etapes), 2),
            "cout_usd": round(sum(e["cout_usd"] for e in etapes), 6), "bilan": etapes[-1]["texte"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sans-reinitialiser", action="store_true", help="Garde l'espace de démo actuel.")
    parser.add_argument("--json", type=Path, help="Écrit les mesures (sans les textes) dans ce fichier.")
    parser.add_argument("--enregistrer", type=Path, help="Écrit le texte rendu par chaque outil (pour evals/routage).")
    args = parser.parse_args()
    r = executer_routine(Outils(Config.depuis_env()), reinitialiser=not args.sans_reinitialiser)
    print(f"{'Étape':<26}{'Statut':<9}{'Durée':>9}{'Coût':>11}")
    for e in r["etapes"]:
        print(f"{e['outil']:<26}{e['statut']:<9}{e['duree_s']:>8.1f}s{e['cout_usd']:>10.4f}$")
    print(f"{'Total':<35}{r['duree_s']:>8.1f}s{r['cout_usd']:>10.4f}$\n")
    print(r["bilan"])
    for e in r["etapes"]:
        if e["statut"] != "ok":
            print(f"\n[{e['outil']}] {e['texte']}")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        mesures = {k: v for k, v in r.items() if k != "etapes"}
        mesures["etapes"] = [{k: v for k, v in e.items() if k != "texte"} for e in r["etapes"]]
        args.json.write_text(json.dumps(mesures, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.enregistrer:
        args.enregistrer.parent.mkdir(parents=True, exist_ok=True)
        textes = {e["outil"]: e["texte"] for e in r["etapes"] if e["outil"] != "reinitialiser_demo"}
        args.enregistrer.write_text(json.dumps(textes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
