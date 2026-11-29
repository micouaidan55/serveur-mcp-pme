from serveur_mcp_pme.outils import Outils
from serveur_mcp_pme.routine import QUESTION_DEMO, executer_routine
from tests.test_serveur import FauxLanceur, config  # noqa: F401


def test_routine_enchaine_et_continue_apres_erreur(config):  # noqa: F811
    faux = FauxLanceur(erreur="question")
    r = executer_routine(Outils(config, lanceur=faux))
    outils = [e["outil"] for e in r["etapes"]]
    assert outils == ["reinitialiser_demo", "trier_boite", "question_rh", "preparer_relances",
                      "lire_reponses_relances", "bilan"]
    statuts = {e["outil"]: e["statut"] for e in r["etapes"]}
    assert statuts["question_rh"] == "erreur"
    assert all(s == "ok" for o, s in statuts.items() if o != "question_rh")
    assert round(r["cout_usd"], 3) == 0.010  # 0,005 + 0,004 + 0,001
    assert "VOYAGE_API_KEY" in next(e["texte"] for e in r["etapes"] if e["outil"] == "question_rh")
    assert "pause" in QUESTION_DEMO and "6 h" in QUESTION_DEMO
    assert r["bilan"].startswith("Coût des agents")
