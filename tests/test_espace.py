from datetime import date

from serveur_mcp_pme import espace
from serveur_mcp_pme.config import Config
from serveur_mcp_pme.journal import Journal


def _config(tmp_path):
    inbox = tmp_path / "racine" / "agent-emails" / "inbox"
    inbox.mkdir(parents=True)
    for nom in espace.EMAILS_DEMO:
        (inbox / nom).write_text("Subject: x\n\ncorps")
    (inbox / "autre.eml").write_text("Subject: non retenu\n\n")
    return Config(racine=tmp_path / "racine", espace=tmp_path / "espace", date_demo=date(2026, 10, 15), delai_s=5)


class FauxLanceur:
    def __init__(self):
        self.appels = []

    def __call__(self, config, projet, worker, entree, python=None):
        self.appels.append((projet, worker, entree))
        return {}, 0.0, 0.1


def test_reinitialiser_copie_la_boite(tmp_path):
    config = _config(tmp_path)
    journal = Journal(config.journal)
    journal.ajouter("x", 1, 0.1, "ok")
    (config.espace / espace.MARQUEUR).write_text("")  # un ancien espace de démo
    (config.espace / "vieux.txt").write_text("à effacer")
    faux = FauxLanceur()
    chemins = espace.reinitialiser(config, journal, lanceur=faux)
    noms = sorted(p.name for p in chemins.boite.iterdir())
    assert noms == sorted([*espace.EMAILS_DEMO, "chef_atelier_pause.eml"])
    assert not (config.espace / "vieux.txt").exists()
    assert journal.lire() == []
    assert faux.appels == [("relances", "relances", {
        "action": "seed", "base_factures": str(chemins.base_factures), "base_relances": str(chemins.base_relances),
        "boite": str(chemins.boite), "date": "2026-10-15"})]
    for dossier in (chemins.brouillons, chemins.pieces_jointes, chemins.deposees):
        assert dossier.is_dir()


def test_espace_cree_au_premier_appel(tmp_path):
    config = _config(tmp_path)
    journal = Journal(config.journal)
    faux = FauxLanceur()
    espace.assurer(config, journal, lanceur=faux)
    espace.assurer(config, journal, lanceur=faux)
    assert len(faux.appels) == 1


class SeedQuiVideLaBoite(FauxLanceur):
    """Comme le vrai seed d'agent-relances : il efface les .eml de la boîte avant d'y écrire ses réponses."""

    def __call__(self, config, projet, worker, entree, python=None):
        from pathlib import Path
        for vieux in Path(entree["boite"]).glob("*.eml"):
            vieux.unlink()
        (Path(entree["boite"]) / "reponse_1.eml").write_text("Subject: Re [Réf. R-00001]\n\n")
        return super().__call__(config, projet, worker, entree, python)


def test_le_seed_n_efface_pas_les_emails_de_demo(tmp_path):
    config = _config(tmp_path)
    chemins = espace.reinitialiser(config, Journal(config.journal), lanceur=SeedQuiVideLaBoite())
    noms = {p.name for p in chemins.boite.iterdir()}
    assert noms == {*espace.EMAILS_DEMO, "chef_atelier_pause.eml", "reponse_1.eml"}


class SeedQuiEchoueUneFois(FauxLanceur):
    def __init__(self):
        super().__init__()
        self.echecs = 1

    def __call__(self, config, projet, worker, entree, python=None):
        if self.echecs:
            self.echecs -= 1
            from serveur_mcp_pme.lanceur import ErreurWorker
            raise ErreurWorker("Projet introuvable : agent-relances")
        return super().__call__(config, projet, worker, entree, python)


def test_espace_incomplet_est_refait(tmp_path):
    import pytest
    from serveur_mcp_pme.lanceur import ErreurWorker
    config = _config(tmp_path)
    journal = Journal(config.journal)
    faux = SeedQuiEchoueUneFois()
    with pytest.raises(ErreurWorker):
        espace.assurer(config, journal, lanceur=faux)
    espace.assurer(config, journal, lanceur=faux)
    assert len(faux.appels) == 1  # le second appel a bien refait l'espace


def test_reinitialiser_refuse_un_dossier_qui_n_est_pas_un_espace_de_demo(tmp_path):
    import pytest
    config = _config(tmp_path)
    config.espace.mkdir()
    (config.espace / "mes_documents.txt").write_text("précieux")
    with pytest.raises(espace.EspaceRefuse):
        espace.reinitialiser(config, Journal(config.journal), lanceur=FauxLanceur())
    assert (config.espace / "mes_documents.txt").exists()


def test_premiers_appels_simultanes(tmp_path):
    import threading
    import time
    from serveur_mcp_pme.outils import Outils

    class SeedLent(FauxLanceur):
        def __call__(self, *a, **k):
            time.sleep(0.2)
            return super().__call__(*a, **k)

    config = _config(tmp_path)
    faux = SeedLent()
    outils = Outils(config, lanceur=faux)
    erreurs = []

    def appeler():
        try:
            outils._chemins()
        except Exception as exc:  # noqa: BLE001
            erreurs.append(exc)

    fils = [threading.Thread(target=appeler) for _ in range(3)]
    for f in fils:
        f.start()
    for f in fils:
        f.join()
    assert erreurs == [] and len(faux.appels) == 1
