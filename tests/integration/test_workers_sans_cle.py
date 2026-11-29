import pytest

from serveur_mcp_pme.lanceur import ErreurWorker, lancer
from tests.integration.conftest import exiger_venv

pytestmark = pytest.mark.integration


def test_cle_manquante_factures(config_reelle, tmp_path):
    exiger_venv(config_reelle, "factures")
    facture = tmp_path / "f.pdf"
    facture.write_bytes(b"%PDF-1.4")
    with pytest.raises(ErreurWorker, match="Clé ANTHROPIC_API_KEY manquante dans agent-factures/.env"):
        lancer(config_reelle, "factures", "factures",
               {"action": "verifier", "chemin": str(facture), "base_factures": str(tmp_path / "f.db"),
                "date": "2026-10-15"})


def test_cle_manquante_emails(config_reelle, tmp_path):
    exiger_venv(config_reelle, "emails")
    with pytest.raises(ErreurWorker, match="Clé ANTHROPIC_API_KEY manquante dans agent-emails/.env"):
        lancer(config_reelle, "emails", "emails",
               {"action": "trier_boite", "dossier": str(tmp_path), "brouillons": str(tmp_path),
                "pieces_jointes": str(tmp_path), "base_factures": str(tmp_path / "f.db"), "date": "2026-10-15"})


@pytest.mark.parametrize("projet", ["factures", "emails", "relances"])
def test_imports_des_workers(config_reelle, projet):
    exiger_venv(config_reelle, projet)
    resultat, cout, _ = lancer(config_reelle, projet, projet, {"action": "verifier_imports"})
    assert resultat == {"ok": True} and cout == 0
