import shutil
import sys
import textwrap
from pathlib import Path

import pytest

from serveur_mcp_pme.config import Config

DEPOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def depot_factice(tmp_path):
    """Un faux dépôt avec son dossier workers/ (commun.py réel) et un faux projet agent-factures."""
    depot = tmp_path / "depot"
    (depot / "workers").mkdir(parents=True)
    shutil.copy(DEPOT / "workers" / "commun.py", depot / "workers" / "commun.py")
    (tmp_path / "racine" / "agent-factures").mkdir(parents=True)
    config = Config(racine=tmp_path / "racine", espace=tmp_path / "espace", date_demo=None, delai_s=10, depot=depot)

    def ecrire(nom: str, code: str) -> None:
        (depot / "workers" / f"{nom}.py").write_text(textwrap.dedent(code))

    return config, ecrire


PYTHON = Path(sys.executable)
