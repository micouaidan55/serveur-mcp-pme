"""Worker assistant-rh-pme : une question de droit du travail, réponse sourcée ou refus motivé.
Exécuté par le Python d'assistant-rh-pme. Compatible avec la version 1 (`charger_assistant()`) et la version 2
(`charger_assistant(charger_secteur(nom))`) de l'assistant."""

import inspect
from pathlib import Path

from commun import ErreurAttendue, charger_env, executer, exiger_cle

SECTEUR = "cabinet_dentaire"


def _assistant(secteur: str):
    from assistant_rh.pipeline import charger_assistant
    if inspect.signature(charger_assistant).parameters:
        from assistant_rh.secteur import charger_secteur
        return charger_assistant(charger_secteur(secteur))
    return charger_assistant()


def question(entree: dict) -> tuple[dict, float]:
    exiger_cle("ANTHROPIC_API_KEY", "assistant-rh-pme")
    exiger_cle("VOYAGE_API_KEY", "assistant-rh-pme")
    from assistant_rh.pipeline import ServiceIndisponible
    try:
        r = _assistant(entree.get("secteur") or SECTEUR).repondre(entree["question"])
    except ServiceIndisponible as exc:
        raise ErreurAttendue(f"Assistant RH indisponible : {exc}") from exc
    return {"texte": r.texte, "refus": r.refus, "raison_refus": r.raison_refus,
            "citations": [{"source": c.passage_id, "extrait": c.texte_cite} for c in r.citations],
            "modele": r.modele}, float(r.cout_usd or 0)


def verifier_imports(entree: dict) -> tuple[dict, float]:
    from assistant_rh.pipeline import ServiceIndisponible, charger_assistant  # noqa: F401
    if inspect.signature(charger_assistant).parameters:
        from assistant_rh.secteur import charger_secteur
        charger_secteur(SECTEUR)
    return {"ok": True}, 0.0


if __name__ == "__main__":
    charger_env(Path.cwd())
    executer({"question": question, "verifier_imports": verifier_imports})
