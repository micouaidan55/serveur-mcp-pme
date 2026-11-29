"""Outils partagés par les workers. Ce fichier est exécuté par le Python de chaque projet : bibliothèque standard
seulement (python-dotenv est importé à la demande, il est présent dans chaque projet)."""

import json
import os
import sys
from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path


class ErreurAttendue(Exception):
    """Échec prévu : le message est rendu tel quel."""


def json_defaut(o):
    if isinstance(o, Decimal):
        return str(o)
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    if isinstance(o, Path):
        return str(o)
    if hasattr(o, "value"):
        return o.value
    raise TypeError(f"Type non sérialisable : {type(o).__name__}")


def charger_env(dossier: Path) -> None:
    """Charge le .env du projet, sauf en test hors ligne (PME_SANS_ENV=1)."""
    if os.environ.get("PME_SANS_ENV") == "1":
        return
    from dotenv import load_dotenv
    load_dotenv(Path(dossier) / ".env", override=False)


def exiger_cle(nom: str, projet: str) -> None:
    if not os.environ.get(nom, "").strip():
        raise ErreurAttendue(f"Clé {nom} manquante dans {projet}/.env")


def _json(valeur: dict) -> str:
    return json.dumps(valeur, default=json_defaut, ensure_ascii=False)


def executer(actions: dict[str, Callable[[dict], tuple[dict, float]]]) -> None:
    vrai_stdout = sys.stdout
    sys.stdout = sys.stderr  # les print des bibliothèques ne polluent pas la réponse
    try:
        entree = json.load(sys.stdin)
        action = actions.get(entree.get("action"))
        if action is None:
            raise ErreurAttendue(f"Action inconnue : {entree.get('action')!r}")
        resultat, cout = action(entree)
        texte = _json({"ok": True, "resultat": resultat, "cout_usd": cout})
    except ErreurAttendue as exc:
        texte = _json({"ok": False, "erreur": str(exc)})
    except Exception as exc:  # noqa: BLE001 — tout échec devient un message lisible
        texte = _json({"ok": False, "erreur": f"Erreur interne : {type(exc).__name__} : {exc}"})
    finally:
        sys.stdout = vrai_stdout
    vrai_stdout.write(texte + "\n")
    vrai_stdout.flush()
