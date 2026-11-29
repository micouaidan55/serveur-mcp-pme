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


def _entree_emails(tmp_path, dossier):
    return {"action": "trier_boite", "dossier": str(dossier), "brouillons": str(tmp_path / "b"),
            "pieces_jointes": str(tmp_path / "p"), "base_factures": str(tmp_path / "f.db"), "date": "2026-10-15"}


def test_email_illisible_ne_fait_pas_perdre_le_tri(config_reelle, tmp_path, monkeypatch):
    exiger_venv(config_reelle, "emails")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "factice")
    dossier = tmp_path / "boite"
    dossier.mkdir()
    (dossier / "sans_expediteur.eml").write_text("Subject: rien\n\ncorps")
    resultat, _, _ = lancer(config_reelle, "emails", "emails", _entree_emails(tmp_path, dossier))
    (e,) = resultat["emails"]
    assert e["statut"] == "erreur" and e["erreur"] and e["fichier"] == "sans_expediteur.eml"
    assert {"objet", "de"} <= e.keys()


def test_trop_d_emails_refuse_avant_tout_appel(config_reelle, tmp_path, monkeypatch):
    exiger_venv(config_reelle, "emails")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "factice")
    dossier = tmp_path / "boite"
    dossier.mkdir()
    for i in range(21):
        (dossier / f"{i}.eml").write_text("From: a@b.fr\nSubject: x\n\n")
    with pytest.raises(ErreurWorker, match="20 emails"):
        lancer(config_reelle, "emails", "emails", _entree_emails(tmp_path, dossier))
