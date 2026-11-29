import pytest

from serveur_mcp_pme import espace
from serveur_mcp_pme.journal import Journal
from serveur_mcp_pme.lanceur import lancer
from tests.integration.conftest import etat_git, exiger_venv

pytestmark = pytest.mark.integration


def test_seed_puis_preparer_hors_ligne(config_reelle):
    exiger_venv(config_reelle, "relances")
    avant = etat_git(config_reelle.dossier("relances"))
    chemins = espace.reinitialiser(config_reelle, Journal(config_reelle.journal))
    assert len(list(chemins.boite.glob("reponse_*.eml"))) == 6
    base = espace.entree_relances(chemins, config_reelle)
    resultat, cout, _ = lancer(config_reelle, "relances", "relances", {"action": "preparer", **base})
    assert cout == 0
    assert resultat["relances"], resultat
    assert all(r["source"] == "secours" for r in resultat["relances"])
    premiere = resultat["relances"][0]
    assert {"client", "palier", "ton", "factures", "objet", "apercu", "problemes"} <= premiere.keys()
    assert resultat["a_un_humain"]  # Boulangerie Faure : trois paliers faits
    reponses, _, _ = lancer(config_reelle, "relances", "relances", {"action": "reponses", **base})
    references = [r for r in reponses["reponses"] if "[Réf. " in r["objet"]]
    assert len(references) == 6  # les six réponses du seed ; les emails de clients connus sont lus aussi
    assert any(r["suspecte"] for r in reponses["reponses"])  # le faux RIB de la Boulangerie Faure
    assert etat_git(config_reelle.dossier("relances")) == avant
