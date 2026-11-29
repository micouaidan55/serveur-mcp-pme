from datetime import date
from pathlib import Path

from serveur_mcp_pme.config import Config

DEPOT = Path(__file__).resolve().parents[1]


def _sans_variables(monkeypatch):
    for nom in ("PME_RACINE", "PME_ESPACE", "PME_DATE", "PME_DELAI_S"):
        monkeypatch.delenv(nom, raising=False)


def test_defauts(monkeypatch):
    _sans_variables(monkeypatch)
    c = Config.depuis_env()
    assert c.depot == DEPOT
    assert c.racine == DEPOT.parent
    assert c.espace == DEPOT / "espace_demo"
    assert c.date_demo == date(2026, 10, 15)
    assert c.delai_s == 50
    assert c.journal == DEPOT / "espace_demo" / "journal.jsonl"


def test_variables(monkeypatch, tmp_path):
    _sans_variables(monkeypatch)
    monkeypatch.setenv("PME_RACINE", str(tmp_path / "r"))
    monkeypatch.setenv("PME_ESPACE", str(tmp_path / "e"))
    monkeypatch.setenv("PME_DELAI_S", "12")
    monkeypatch.setenv("PME_DATE", "aujourdhui")
    c = Config.depuis_env()
    assert c.racine == tmp_path / "r"
    assert c.espace == tmp_path / "e"
    assert c.delai_s == 12
    assert c.date_demo is None


def test_python_du_projet(monkeypatch):
    _sans_variables(monkeypatch)
    c = Config.depuis_env()
    assert c.python("rh") == c.racine / "assistant-rh-pme" / ".venv" / "bin" / "python"
    assert c.dossier("factures") == c.racine / "agent-factures"


def test_tilde_developpe(monkeypatch):
    _sans_variables(monkeypatch)
    monkeypatch.setenv("PME_ESPACE", "~/demo-pme")
    assert Config.depuis_env().espace == Path.home() / "demo-pme"
