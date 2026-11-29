from serveur_mcp_pme.journal import Journal


def test_journal_ajouter_lire_vider(tmp_path):
    j = Journal(tmp_path / "sous" / "journal.jsonl")
    assert j.lire() == []
    j.ajouter("trier_boite", 12.5, 0.08, "ok")
    j.ajouter("question_rh", 1.0, 0.0, "erreur", "Clé manquante")
    lignes = j.lire()
    assert [l["outil"] for l in lignes] == ["trier_boite", "question_rh"]
    assert lignes[0]["cout_usd"] == 0.08 and lignes[0]["statut"] == "ok" and "horodatage" in lignes[0]
    assert lignes[1]["detail"] == "Clé manquante"
    j.vider()
    assert j.lire() == []
