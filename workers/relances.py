"""Worker agent-relances : base de démo, relances du jour, réponses des clients. Exécuté par le Python d'agent-relances."""

import os
import sys
from datetime import date
from pathlib import Path

from commun import charger_env, executer

ENTREPRISE = "Atelier Lumière SAS"
DOMAINE = "atelier-lumiere.fr"


def _api():
    import anthropic
    return anthropic.Anthropic() if os.environ.get("ANTHROPIC_API_KEY", "").strip() else None


def _bases(entree: dict):
    from agent_relances.sources import InvoiceSource
    from agent_relances.storage.db import connect
    from agent_relances.storage.recovery import RecoveryStore
    from agent_relances.storage.repository import ReminderStore
    conn = connect(entree["base_relances"])
    return InvoiceSource.open_readonly(entree["base_factures"]), ReminderStore(conn), RecoveryStore(conn)


def seed(entree: dict) -> tuple[dict, float]:
    sys.path.insert(0, str(Path.cwd()))  # le paquet demo/ d'agent-relances n'est pas installé
    from demo.seed import seed as remplir
    remplir(Path(entree["base_factures"]), Path(entree["base_relances"]), today=date.fromisoformat(entree["date"]),
            inbox_path=Path(entree["boite"]))
    return {}, 0.0


def preparer(entree: dict) -> tuple[dict, float]:
    from agent_relances.models import STAGE_LABELS
    from agent_relances.prepare import prepare_today
    source, store, recovery = _bases(entree)
    resultat = prepare_today(source, store, _api(), ENTREPRISE, date.fromisoformat(entree["date"]), recovery=recovery)
    relances = [{
        "client": p.due.client.name,
        "palier": STAGE_LABELS[p.due.stage],
        "ton": p.due.tone.value,
        "factures": [{"numero": f.number, "montant": f.amount, "jours_retard": f.days_late} for f in p.due.invoices],
        "objet": p.draft.subject,
        "apercu": p.draft.body[:300],
        "source": p.source.value,
        "problemes": p.problems,
    } for p in resultat.prepared]
    return {
        "relances": relances,
        "fiches_manquantes": resultat.missing_clients,
        "a_un_humain": [{"numero": f.number, "client": f.customer, "montant": f.amount} for f in resultat.escalated],
    }, sum(p.usage.cost_usd for p in resultat.prepared)


def reponses(entree: dict) -> tuple[dict, float]:
    from agent_relances.models import ReplyStatus
    from agent_relances.replies.process import process_replies
    source, store, recovery = _bases(entree)
    ids = set(process_replies(Path(entree["boite"]), store, recovery, source, _api(), ENTREPRISE, DOMAINE,
                              date.fromisoformat(entree["date"])))
    lues = [r for r in recovery.list_replies() if r["id"] in ids]
    lues.sort(key=lambda r: r["id"])
    return {"reponses": [{
        "de": r["sender"], "objet": r["subject"], "intention": r["intent"].value,
        "action_proposee": r["proposed_action"].value, "resume": r["summary"], "suspecte": r["suspicious"],
        "statut": r["status"].value,
    } for r in lues], "a_traiter_total": len(recovery.list_replies([ReplyStatus.TO_REVIEW]))
    }, sum(float(r.get("cost_usd") or 0) for r in lues)


def verifier_imports(entree: dict) -> tuple[dict, float]:
    from agent_relances.prepare import prepare_today  # noqa: F401
    from agent_relances.replies.process import process_replies  # noqa: F401
    _bases  # noqa: B018
    return {"ok": True}, 0.0


if __name__ == "__main__":
    charger_env(Path.cwd())
    executer({"seed": seed, "preparer": preparer, "reponses": reponses, "verifier_imports": verifier_imports})
