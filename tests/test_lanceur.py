import pytest

from serveur_mcp_pme.lanceur import ErreurWorker, lancer
from tests.conftest import PYTHON

ECHO = """
    import json, sys
    entree = json.load(sys.stdin)
    print(json.dumps({"ok": True, "resultat": {"recu": entree}, "cout_usd": 0.012}))
"""


def test_resultat_ok(depot_factice):
    config, ecrire = depot_factice
    ecrire("echo", ECHO)
    resultat, cout, duree = lancer(config, "factures", "echo", {"action": "x"}, python=PYTHON)
    assert resultat == {"recu": {"action": "x"}}
    assert cout == 0.012
    assert duree >= 0


def test_sortie_parasite_ignoree(depot_factice):
    config, ecrire = depot_factice
    ecrire("bruit", 'print("bruit")\n' + ECHO.replace("\n    ", "\n"))
    resultat, _, _ = lancer(config, "factures", "bruit", {"a": 1}, python=PYTHON)
    assert resultat == {"recu": {"a": 1}}


def test_erreur_du_worker(depot_factice):
    config, ecrire = depot_factice
    ecrire("ko", 'import json; print(json.dumps({"ok": False, "erreur": "Clé X manquante"}))')
    with pytest.raises(ErreurWorker, match="Clé X manquante"):
        lancer(config, "factures", "ko", {}, python=PYTHON)


def test_crash_sans_json(depot_factice):
    config, ecrire = depot_factice
    ecrire("crash", 'import sys; sys.stderr.write("trace ici\\n"); sys.exit(3)')
    with pytest.raises(ErreurWorker, match="a échoué") as erreur:
        lancer(config, "factures", "crash", {}, python=PYTHON)
    assert "trace ici" in str(erreur.value)


def test_delai_depasse(depot_factice):
    config, ecrire = depot_factice
    ecrire("lent", "import time; time.sleep(5)")
    from dataclasses import replace
    with pytest.raises(ErreurWorker, match="dépassé"):
        lancer(replace(config, delai_s=0.5), "factures", "lent", {}, python=PYTHON)


def test_projet_introuvable(depot_factice):
    config, ecrire = depot_factice
    ecrire("echo", ECHO)
    with pytest.raises(ErreurWorker, match="PME_RACINE") as erreur:
        lancer(config, "rh", "echo", {})
    assert str(config.racine / "assistant-rh-pme") in str(erreur.value)


def test_venv_absent(depot_factice):
    config, ecrire = depot_factice
    ecrire("echo", ECHO)
    with pytest.raises(ErreurWorker, match="uv sync"):
        lancer(config, "factures", "echo", {})


def test_commun_exception_interne(depot_factice):
    config, ecrire = depot_factice
    ecrire("interne", """
        from commun import ErreurAttendue, executer

        def casse(entree):
            raise ValueError("boum")

        def attendue(entree):
            raise ErreurAttendue("Clé Y manquante dans agent-factures/.env")

        def bavard(entree):
            print("bruit de la bibliothèque")
            return {"v": 1}, 0.5

        executer({"casse": casse, "attendue": attendue, "bavard": bavard})
    """)
    with pytest.raises(ErreurWorker, match="Erreur interne : ValueError : boum"):
        lancer(config, "factures", "interne", {"action": "casse"}, python=PYTHON)
    with pytest.raises(ErreurWorker, match="^Clé Y manquante dans agent-factures/.env$"):
        lancer(config, "factures", "interne", {"action": "attendue"}, python=PYTHON)
    assert lancer(config, "factures", "interne", {"action": "bavard"}, python=PYTHON)[:2] == ({"v": 1}, 0.5)
    with pytest.raises(ErreurWorker, match="Action inconnue"):
        lancer(config, "factures", "interne", {"action": "rien"}, python=PYTHON)


def test_resultat_non_serialisable(depot_factice):
    config, ecrire = depot_factice
    ecrire("objet", """
        from commun import executer
        executer({"x": lambda entree: ({"o": object()}, 0.0)})
    """)
    with pytest.raises(ErreurWorker, match="Erreur interne : TypeError"):
        lancer(config, "factures", "objet", {"action": "x"}, python=PYTHON)
