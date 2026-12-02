"""Mode rejoué (démo en ligne) : résultats enregistrés, aucun worker, aucun projet voisin."""

from dataclasses import replace
from pathlib import Path

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from serveur_mcp_pme import espace
from serveur_mcp_pme.config import Config
from serveur_mcp_pme.journal import Journal
from serveur_mcp_pme.outils import Outils

ENTETE = "(rejoué : résultat enregistré d'une vraie exécution)"
INDISPONIBLE = "Indisponible dans la démo en ligne : cet outil a besoin des vrais agents."


class LanceurInterdit:
    def __call__(self, *a, **k):
        raise AssertionError("aucun worker ne doit être lancé en mode rejoué")


class LanceurEspion:
    def __init__(self):
        self.appels = []

    def __call__(self, config, projet, worker, entree, python=None):
        self.appels.append(worker)
        return {"refus": False, "texte": "x", "citations": []}, 0.01, 0.1


@pytest.fixture
def config(tmp_path):
    depot = tmp_path / "depot"
    (depot / "demo" / "rejoue").mkdir(parents=True)
    for nom in ("trier_boite", "preparer_relances", "lire_reponses_relances"):
        (depot / "demo" / "rejoue" / f"{nom}.txt").write_text(f"résultat {nom}", encoding="utf-8")
    reel = Path(__file__).resolve().parents[1]
    (depot / "demo" / "catalogue.json").write_text((reel / "demo" / "catalogue.json").read_text(encoding="utf-8"))
    return Config(racine=tmp_path / "vide", espace=tmp_path / "espace", date_demo=None, delai_s=5,
                  depot=depot, mode="rejoue")


@pytest.mark.parametrize("outil", ["trier_boite", "preparer_relances", "lire_reponses_relances"])
def test_outil_rejoue_sans_lancer_worker(config, outil):
    o = Outils(config, lanceur=LanceurInterdit())
    assert getattr(o, outil)() == f"{ENTETE}\nrésultat {outil}"
    ligne = o.journal.lire()[-1]
    assert (ligne["outil"], ligne["statut"], ligne["cout_usd"]) == (outil, "rejoue", 0.0)


def test_trier_email_indisponible_en_rejoue(config):
    o = Outils(config, lanceur=LanceurInterdit())
    with pytest.raises(ToolError) as e:
        o.trier_email("/n/existe/pas.eml")
    assert str(e.value) == INDISPONIBLE


def test_verifier_facture_indisponible_en_rejoue(config):
    o = Outils(config, lanceur=LanceurInterdit())
    with pytest.raises(ToolError) as e:
        o.verifier_facture("/n/existe/pas.pdf")
    assert str(e.value) == INDISPONIBLE


def test_question_rh_reste_reelle_en_rejoue(config):
    lanceur = LanceurEspion()
    o = Outils(config, lanceur=lanceur)
    o.question_rh("Combien de jours de congés ?")
    assert lanceur.appels == ["rh"]


def test_reinitialiser_rejoue_sans_projet_voisin(config):
    journal = Journal(config.journal)
    config.espace.mkdir()
    (config.espace / espace.MARQUEUR).write_text("")  # un ancien espace de démo
    journal.ajouter("x", 1, 0.1, "ok")
    c = espace.reinitialiser(config, journal, lanceur=LanceurInterdit())
    assert (config.espace / espace.MARQUEUR).exists() and (config.espace / espace.PRET).exists()
    assert c.base_commandes.exists()
    assert list(c.boite.iterdir()) == []
    assert journal.lire() == []


def test_bilan_marque_rejoue(config):
    o = Outils(config, lanceur=LanceurInterdit())
    o.trier_boite()
    texte = o.bilan()
    assert "trier_boite : 1 appel(s) (rejoué), 0.000 $" in texte
    assert "(0 en erreur)" in texte


def _neuf(config, tmp_path):
    return replace(config, espace=tmp_path / "nouveau" / "espace")  # n'existe pas encore


@pytest.mark.parametrize("premier", ["trier_boite", "preparer_relances", "lire_reponses_relances"])
def test_outil_rejoue_en_premier_prepare_l_espace(config, tmp_path, premier):
    o = Outils(_neuf(config, tmp_path), lanceur=LanceurInterdit())
    getattr(o, premier)()
    assert "BROUILLON" in o.preparer_commande([{"ref": "DOU-E27", "quantite": 1}])
    assert "Tâche ajoutée" in o.ajouter_tache("appeler le client")


def test_refus_rejoue_en_premier_puis_commandes(config, tmp_path):
    o = Outils(_neuf(config, tmp_path), lanceur=LanceurInterdit())
    with pytest.raises(ToolError):
        o.trier_email("/x.eml")
    with pytest.raises(ToolError):
        o.verifier_facture("/x.pdf")
    assert "Tâche ajoutée" in o.ajouter_tache("x")


def test_question_rh_en_premier_rejoue_puis_taches(config, tmp_path):
    o = Outils(_neuf(config, tmp_path), lanceur=LanceurEspion())
    o.question_rh("Combien de jours de congés ?")
    assert "Tâche ajoutée" in o.ajouter_tache("x")


def test_refus_local_en_premier_puis_taches(config, tmp_path):
    o = Outils(_neuf(config, tmp_path), lanceur=LanceurInterdit())
    with pytest.raises(ToolError):
        o.chercher_article("")
    assert "Tâche ajoutée" in o.ajouter_tache("x")


def test_preparer_commande_invalide_puis_valide(config, tmp_path):
    o = Outils(_neuf(config, tmp_path), lanceur=LanceurInterdit())
    with pytest.raises(ToolError):
        o.preparer_commande([])
    assert "BROUILLON" in o.preparer_commande([{"ref": "DOU-E27", "quantite": 1}])


def test_confirmer_jeton_invalide_puis_tache(config, tmp_path):
    o = Outils(replace(_neuf(config, tmp_path), secret_confirmation="s"), lanceur=LanceurInterdit())
    with pytest.raises(ToolError):
        o.confirmer_commande("id", "jeton é")
    with pytest.raises(ToolError):
        o.ajouter_tache(None)
    with pytest.raises(ToolError):
        o.reporter_tache(1, "pas une date")
    assert "Tâche ajoutée" in o.ajouter_tache("x")


def test_question_rh_reelle_en_premier_prepare_l_espace(config, tmp_path):
    reel = replace(_neuf(config, tmp_path), mode="reel")
    reel.dossier("emails").joinpath("inbox").mkdir(parents=True)
    for nom in espace.EMAILS_DEMO:
        (reel.dossier("emails") / "inbox" / nom).write_text("Subject: x\n\ncorps")
    o = Outils(reel, lanceur=LanceurEspion())
    o.question_rh("Combien de jours de congés ?")
    assert "Tâche ajoutée" in o.ajouter_tache("x")
