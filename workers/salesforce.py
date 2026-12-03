"""Worker agent-salesforce : lecture seule du CRM (comptes, impayés, demandes). Exécuté par le Python d'agent-salesforce."""

from pathlib import Path

from commun import ErreurAttendue, charger_env, executer


def _crm():
    from agent_salesforce.config import Config
    from agent_salesforce.crm import ErreurCrm, crm_depuis_env
    try:
        return crm_depuis_env(Config.depuis_env())
    except ErreurCrm as exc:
        raise ErreurAttendue(f"Salesforce n'est pas connecté : {exc}") from None


def _lire(travail):
    from agent_salesforce.crm import ErreurCrm
    from simple_salesforce.exceptions import SalesforceError
    try:
        return travail()
    except ValueError as exc:
        raise ErreurAttendue(str(exc)) from None
    except (ErreurCrm, SalesforceError) as exc:
        raise ErreurAttendue(f"Salesforce n'a pas répondu à la lecture : {exc}") from None


def chercher_compte(entree: dict) -> tuple[dict, float]:
    from agent_salesforce import lecture
    crm = _crm()
    return {"comptes": _lire(lambda: lecture.chercher_comptes(crm.sf, entree.get("texte")))}, 0.0


def impayes_client(entree: dict) -> tuple[dict, float]:
    from agent_salesforce import lecture
    crm = _crm()
    return {"factures": _lire(lambda: lecture.impayes(crm.sf, entree.get("compte")))}, 0.0


def demandes_client(entree: dict) -> tuple[dict, float]:
    from agent_salesforce import lecture
    crm = _crm()
    return _lire(lambda: lecture.demandes(crm.sf, entree.get("compte"))), 0.0


if __name__ == "__main__":
    charger_env(Path.cwd())
    executer({"chercher_compte": chercher_compte, "impayes_client": impayes_client,
              "demandes_client": demandes_client})
