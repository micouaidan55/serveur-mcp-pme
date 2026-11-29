import pytest

from serveur_mcp_pme.lanceur import ErreurWorker, lancer
from tests.integration.conftest import exiger_venv

pytestmark = pytest.mark.integration


def test_cle_voyage_manquante(config_reelle, monkeypatch):
    exiger_venv(config_reelle, "rh")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "factice")
    with pytest.raises(ErreurWorker, match="Clé VOYAGE_API_KEY manquante dans assistant-rh-pme/.env"):
        lancer(config_reelle, "rh", "rh", {"action": "question", "question": "Pause après 6 h ?"})


def test_imports_rh(config_reelle):
    exiger_venv(config_reelle, "rh")
    resultat, cout, _ = lancer(config_reelle, "rh", "rh", {"action": "verifier_imports"})
    assert resultat == {"ok": True} and cout == 0
