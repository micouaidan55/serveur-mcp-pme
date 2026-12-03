"""Outils Salesforce : lecture seule, identifiant validé, message clair si l'organisation n'est pas connectée."""

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from serveur_mcp_pme.lanceur import ErreurWorker
from serveur_mcp_pme.outils import Outils
from tests.test_serveur import config  # noqa: F401  (fixture partagée)

COMPTES = {"comptes": [{"Name": "Hôtel des Canuts", "Id_Agent__c": "C-CANUTS", "impayes": 2}]}


class LanceurSf:
    def __init__(self, resultat=None, erreur=None):
        self.appels, self.resultat, self.erreur = [], resultat or {}, erreur

    def __call__(self, config, projet, worker, entree, python=None):
        self.appels.append((projet, worker, entree))
        if self.erreur:
            raise ErreurWorker(self.erreur)
        return self.resultat, 0.0, 0.1


def test_chercher_compte_rend_un_texte(config):  # noqa: F811
    faux = LanceurSf(COMPTES)
    texte = Outils(config, lanceur=faux).chercher_compte("Canuts")
    assert "Hôtel des Canuts" in texte and "C-CANUTS" in texte and "2 facture(s) impayée(s)" in texte
    assert faux.appels[-1][:2] == ("salesforce", "salesforce") and faux.appels[-1][2]["texte"] == "Canuts"


def test_impayes_et_demandes_rendus(config):  # noqa: F811
    o = Outils(config, lanceur=LanceurSf({"factures": [
        {"Name": "F-1", "Montant_TTC__c": 120.5, "Echeance__c": "2026-09-30", "Anomalies__c": None}]}))
    assert "F-1 : 120,50 € TTC, échéance 30/09/2026" in o.impayes_client("C-CANUTS")
    o = Outils(config, lanceur=LanceurSf({"cases": [{"Subject": "Litige", "Status": "New"}], "relances": [],
                                          "reponses": [{"Name": "RC-1", "Intention__c": "report",
                                                        "Action_Proposee__c": "report"}]}))
    texte = o.demandes_client("C-CANUTS")
    assert "Litige (New)" in texte and "RC-1" in texte


@pytest.mark.parametrize("compte", ["", "C1\n2", None, 12, "x" * 121])
def test_impayes_client_sans_compte_refuse(config, compte):  # noqa: F811
    faux = LanceurSf()
    with pytest.raises(ToolError, match="identifiant du compte"):
        Outils(config, lanceur=faux).impayes_client(compte)
    assert not [a for a in faux.appels if a[0] == "salesforce"]


def test_chercher_compte_texte_trop_court(config):  # noqa: F811
    with pytest.raises(ToolError, match="2 à 80"):
        Outils(config, lanceur=LanceurSf()).chercher_compte("a")


def test_salesforce_non_connecte_message_clair(config):  # noqa: F811
    o = Outils(config, lanceur=LanceurSf(erreur="Salesforce n'est pas connecté : lancez sf org login web"))
    with pytest.raises(ToolError, match="pas connecté"):
        o.chercher_compte("Canuts")
