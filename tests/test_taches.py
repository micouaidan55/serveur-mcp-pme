from datetime import date
from pathlib import Path

import pytest

from serveur_mcp_pme.commandes import chercher, creer_base
from serveur_mcp_pme.taches import ErreurTache, ajouter, creer_table, lister, reporter, terminer

CATALOGUE = Path(__file__).resolve().parents[1] / "demo" / "catalogue.json"


@pytest.fixture
def base(tmp_path):
    chemin = tmp_path / "commandes.db"
    creer_base(chemin, CATALOGUE)
    creer_table(chemin)
    return chemin


def test_ajouter_puis_lister_trie_par_echeance(base):
    ajouter(base, "sans date", None)
    ajouter(base, "tard", date(2026, 12, 20))
    t = ajouter(base, "tôt", date(2026, 12, 5))
    assert t == {"id": t["id"], "texte": "tôt", "echeance": "2026-12-05", "faite": False}
    assert [x["texte"] for x in lister(base)] == ["tôt", "tard", "sans date"]


def test_terminer_retire_des_ouvertes(base):
    t = ajouter(base, "appeler le fournisseur", None)
    assert terminer(base, t["id"])["faite"] is True
    assert lister(base) == []
    assert [x["id"] for x in lister(base, toutes=True)] == [t["id"]]


def test_reporter_change_echeance(base):
    t = ajouter(base, "relancer", date(2026, 12, 5))
    assert reporter(base, t["id"], date(2026, 12, 9))["echeance"] == "2026-12-09"


def test_texte_vide_refuse(base):
    for texte in ["", "   ", "x" * 301]:
        with pytest.raises(ErreurTache):
            ajouter(base, texte, None)


def test_id_inconnu_refuse(base):
    for mauvais in [999, True, "1"]:
        with pytest.raises(ErreurTache):
            terminer(base, mauvais)
    with pytest.raises(ErreurTache):
        reporter(base, 999, date(2026, 12, 9))


def test_creer_table_garde_les_commandes(base):
    creer_table(base)
    assert chercher(base, "DOU-E27")
