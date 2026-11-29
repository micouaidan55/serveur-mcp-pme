"""Worker agent-emails : trie une boîte (ou un email), vérifie les factures jointes, dépose les brouillons.
Exécuté par le Python d'agent-emails. N'envoie rien et n'enregistre aucune facture."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from commun import ErreurAttendue, charger_env, executer, exiger_cle

ENTREPRISE = "Atelier Lumière SAS"
DOMAINE = "atelier-lumiere.fr"
DOMAINES_CONNUS = ("hotel-canuts.fr", "bureauplus.fr", "imprimerie-dupont.fr", "transports-martin.fr")
PARALLELE = 4
MAX_EMAILS = 20  # au-delà, le tri dépasserait le délai d'un appel d'outil


def _pipeline(client, entree: dict):
    """Un pipeline par email : la connexion SQLite d'agent-factures ne se partage pas entre threads."""
    from agent_emails.pipeline.runner import Pipeline, PipelineConfig
    from agent_factures.agent.loop import InvoiceAgent
    from agent_factures.storage.db import connect
    from agent_factures.storage.repository import InvoiceRepository
    analyzer = InvoiceAgent(client=client, repo=InvoiceRepository(connect(entree["base_factures"])),
                            today=date.fromisoformat(entree["date"]), company=ENTREPRISE)
    config = PipelineConfig(company=ENTREPRISE, attachments_dir=Path(entree["pieces_jointes"]),
                            company_domain=DOMAINE, extra_domains=DOMAINES_CONNUS)
    return Pipeline(client, analyzer, config)


def _trier(fichiers: list[Path], entree: dict) -> tuple[dict, float]:
    exiger_cle("ANTHROPIC_API_KEY", "agent-emails")
    import anthropic
    from agent_emails.parsing import parse_eml
    from agent_emails.pipeline.fraud import KnownSenders
    client = anthropic.Anthropic()
    known = KnownSenders(domains=frozenset({DOMAINE, *DOMAINES_CONNUS}))
    brouillons = Path(entree["brouillons"])
    brouillons.mkdir(parents=True, exist_ok=True)

    def un(fichier: Path) -> tuple[dict, float]:
        try:
            return _un(fichier)
        except Exception as exc:  # noqa: BLE001 — un email illisible ne fait pas perdre les autres
            return {"fichier": fichier.name, "de": "", "objet": "", "statut": "erreur",
                    "erreur": f"{type(exc).__name__} : {exc}", "signaux": [], "factures": []}, 0.0

    def _un(fichier: Path) -> tuple[dict, float]:
        email = parse_eml(fichier.read_bytes())
        r = _pipeline(client, entree).process(email, known=known)
        chemin_brouillon = None
        if r.draft:
            chemin_brouillon = brouillons / f"{fichier.stem}.txt"
            chemin_brouillon.write_text(r.draft, encoding="utf-8")
        t = r.triage
        return {
            "fichier": fichier.name,
            "de": f"{email.sender_name} <{email.sender_address}>",
            "objet": email.subject,
            "statut": r.status.value,
            "categorie": t.category.value if t else None,
            "urgence": t.urgency.value if t else None,
            "resume": t.summary if t else None,
            "risque_fraude": t.fraud_risk.value if t else None,
            "raison_fraude": t.fraud_reason if t else None,
            "signaux": [s.message for s in r.fraud_signals],
            "factures": [{"fichier": c.filename, "statut": c.status, "explication": c.explanation}
                         for c in r.invoice_checks],
            "brouillon": str(chemin_brouillon) if chemin_brouillon else None,
            "apercu_brouillon": r.draft[:200] if r.draft else None,
            "note": r.note,
            "erreur": r.error,
        }, r.usage.cost_usd

    with ThreadPoolExecutor(max_workers=PARALLELE) as pool:
        resultats = list(pool.map(un, fichiers))
    return {"emails": [r for r, _ in resultats]}, sum(c for _, c in resultats)


def trier_boite(entree: dict) -> tuple[dict, float]:
    fichiers = sorted(Path(entree["dossier"]).glob("*.eml"))
    if len(fichiers) > MAX_EMAILS:
        raise ErreurAttendue(f"{len(fichiers)} emails dans {entree['dossier']} : au plus {MAX_EMAILS} emails par "
                             "appel. Trie-les par petits lots ou un par un avec trier_email.")
    return _trier(fichiers, entree)


def trier_email(entree: dict) -> tuple[dict, float]:
    return _trier([Path(entree["chemin"])], entree)


def verifier_imports(entree: dict) -> tuple[dict, float]:
    from agent_emails.parsing import parse_eml  # noqa: F401
    from agent_emails.pipeline.fraud import KnownSenders  # noqa: F401
    from agent_emails.pipeline.runner import Pipeline, PipelineConfig  # noqa: F401
    from agent_factures.agent.loop import InvoiceAgent  # noqa: F401
    return {"ok": True}, 0.0


if __name__ == "__main__":
    charger_env(Path.cwd())
    executer({"trier_boite": trier_boite, "trier_email": trier_email, "verifier_imports": verifier_imports})
