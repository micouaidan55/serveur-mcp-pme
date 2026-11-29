"""Lance un worker avec le Python du projet concerné et échange un objet JSON par stdin/stdout."""

import json
import os
import subprocess
import time
from pathlib import Path

from serveur_mcp_pme.config import PROJETS, Config


class ErreurWorker(Exception):
    """Échec d'un worker, avec un message en français lisible par Claude."""


def lancer(config: Config, projet: str, worker: str, entree: dict,
           python: Path | None = None) -> tuple[dict, float, float]:
    """Exécute `workers/<worker>.py` dans le dossier du projet. Renvoie (résultat, coût en $, durée en s)."""
    dossier = config.dossier(projet)
    nom = PROJETS[projet]
    if not dossier.is_dir():
        raise ErreurWorker(f"Projet introuvable : {dossier}. Clone {nom} à côté de serveur-mcp-pme ou règle PME_RACINE.")
    python = python or config.python(projet)
    if not python.exists():
        raise ErreurWorker(f"Environnement Python absent pour {nom} ({python}) : lance `uv sync` dans {dossier}.")
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    debut = time.perf_counter()
    try:
        fini = subprocess.run(
            [str(python), str(config.depot / "workers" / f"{worker}.py")],
            input=json.dumps(entree), capture_output=True, text=True, cwd=dossier, env=env,
            timeout=config.delai_s,
        )
    except subprocess.TimeoutExpired:
        raise ErreurWorker(f"{nom} a dépassé {config.delai_s:g} s sans répondre.") from None
    duree = time.perf_counter() - debut
    reponse = _derniere_ligne_json(fini.stdout)
    if reponse is None:
        fin = "\n".join(fini.stderr.strip().splitlines()[-5:])
        raise ErreurWorker(f"{nom} a échoué (code {fini.returncode}).\n{fin}".strip())
    if not reponse.get("ok"):
        raise ErreurWorker(str(reponse.get("erreur") or f"{nom} a échoué sans message."))
    return reponse.get("resultat") or {}, float(reponse.get("cout_usd") or 0.0), duree


def _derniere_ligne_json(sortie: str) -> dict | None:
    for ligne in reversed(sortie.strip().splitlines()):
        try:
            valeur = json.loads(ligne)
        except json.JSONDecodeError:
            continue
        if isinstance(valeur, dict) and "ok" in valeur:
            return valeur
    return None
