"""Worker agent-factures : vérifie une facture sans l'enregistrer. Exécuté par le Python d'agent-factures."""

from datetime import date
from pathlib import Path

from commun import charger_env, executer, exiger_cle

ENTREPRISE = "Atelier Lumière SAS"


def facture_en_dict(invoice) -> dict | None:
    if invoice is None:
        return None
    return {"fournisseur": invoice.supplier, "client": invoice.customer, "numero": invoice.number,
            "date": invoice.issue_date, "echeance": invoice.due_date, "ht": invoice.amount_excl_tax,
            "tva": invoice.vat_amount, "ttc": invoice.amount_incl_tax, "devise": invoice.currency}


def verifier(entree: dict) -> tuple[dict, float]:
    exiger_cle("ANTHROPIC_API_KEY", "agent-factures")
    import anthropic
    from agent_factures.agent.loop import InvoiceAgent
    from agent_factures.storage.db import connect
    from agent_factures.storage.repository import InvoiceRepository
    agent = InvoiceAgent(anthropic.Anthropic(), InvoiceRepository(connect(entree["base_factures"])),
                         today=date.fromisoformat(entree["date"]), company=ENTREPRISE)
    r = agent.process(Path(entree["chemin"]))
    return {
        "verdict": r.verdict.status.value if hasattr(r.verdict.status, "value") else r.verdict.status,
        "explication": r.verdict.explanation,
        "anomalies": [{"code": i.code, "message": i.message} for i in r.issues],
        "facture": facture_en_dict(r.invoice),
    }, float(r.cost_usd or 0)


def verifier_imports(entree: dict) -> tuple[dict, float]:
    from agent_factures.agent.loop import InvoiceAgent  # noqa: F401
    from agent_factures.storage.db import connect  # noqa: F401
    from agent_factures.storage.repository import InvoiceRepository  # noqa: F401
    return {"ok": True}, 0.0


if __name__ == "__main__":
    charger_env(Path.cwd())
    executer({"verifier": verifier, "verifier_imports": verifier_imports})
