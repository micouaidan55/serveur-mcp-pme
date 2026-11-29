import os
import subprocess

import pytest

from serveur_mcp_pme.config import DATE_DEMO, Config


@pytest.fixture
def config_reelle(tmp_path, monkeypatch):
    """Les vrais projets voisins, un espace de démo jetable, aucun .env chargé ni clé d'API."""
    monkeypatch.setenv("PME_SANS_ENV", "1")
    for cle in ("ANTHROPIC_API_KEY", "VOYAGE_API_KEY"):
        monkeypatch.delenv(cle, raising=False)
    config = Config(racine=Config.depuis_env().racine, espace=tmp_path / "espace", date_demo=DATE_DEMO, delai_s=60)
    return config


def exiger_venv(config: Config, projet: str) -> None:
    if not config.python(projet).exists():
        pytest.skip(f"{config.dossier(projet)} absent ou sans .venv")


def etat_git(dossier) -> str:
    return subprocess.run(["git", "-C", str(dossier), "status", "--porcelain", "--ignored"],
                          capture_output=True, text=True).stdout
