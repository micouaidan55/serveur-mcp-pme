import json
from datetime import date

import pytest
from mcp.client import Client

from serveur_mcp_pme.config import Config
from serveur_mcp_pme.journal import Journal
from serveur_mcp_pme.lanceur import ErreurWorker
from serveur_mcp_pme.outils import Outils
from serveur_mcp_pme.serveur import creer_serveur
from tests.exemples import resultats as ex

NOMS = {"verifier_facture", "trier_boite", "trier_email", "preparer_relances", "lire_reponses_relances",
        "question_rh", "bilan", "reinitialiser_demo", "chercher_article", "preparer_commande", "lister_commandes",
        "ajouter_tache", "lister_taches", "terminer_tache", "reporter_tache", "chercher_compte", "impayes_client",
        "demandes_client"}
REPONSES = {("factures", "verifier"): (ex.FACTURE, 0.010), ("emails", "trier_boite"): (ex.EMAILS, 0.005),
            ("emails", "trier_email"): (ex.EMAILS, 0.005), ("relances", "preparer"): (ex.RELANCES, 0.004),
            ("relances", "reponses"): (ex.REPONSES, 0.001), ("rh", "question"): (ex.RH, 0.018),
            ("relances", "seed"): ({}, 0.0)}


class FauxLanceur:
    def __init__(self, erreur: str | None = None):
        self.appels = []
        self.erreur = erreur

    def __call__(self, config, projet, worker, entree, python=None):
        self.appels.append((projet, entree["action"]))
        if entree["action"] == self.erreur:
            raise ErreurWorker("Clé VOYAGE_API_KEY manquante dans assistant-rh-pme/.env")
        resultat, cout = REPONSES[(projet, entree["action"])]
        return resultat, cout, 0.5


@pytest.fixture
def config(tmp_path):
    inbox = tmp_path / "racine" / "agent-emails" / "inbox"
    inbox.mkdir(parents=True)
    from serveur_mcp_pme.espace import EMAILS_DEMO
    for nom in EMAILS_DEMO:
        (inbox / nom).write_text("Subject: x\n\n")
    return Config(racine=tmp_path / "racine", espace=tmp_path / "espace", date_demo=date(2026, 10, 15), delai_s=5)


def _client(config, faux):
    return Client(creer_serveur(config, Outils(config, lanceur=faux)))


def _texte(r) -> str:
    return r.content[0].text


async def test_liste_des_outils(config):
    async with _client(config, FauxLanceur()) as c:
        outils = (await c.list_tools()).tools
    assert {o.name for o in outils} == NOMS
    rh = next(o for o in outils if o.name == "question_rh")
    assert "Code du travail" in rh.description and "cabinet dentaire" in rh.description


async def test_invite_presente(config):
    async with _client(config, FauxLanceur()) as c:
        invites = (await c.list_prompts()).prompts
        assert [i.name for i in invites] == ["matinee_atelier_lumiere"]
        texte = (await c.get_prompt("matinee_atelier_lumiere")).messages[0].content.text
    for mot in ("trier_boite", "question_rh", "preparer_relances", "lire_reponses_relances", "bilan"):
        assert mot in texte


async def test_verifier_facture_chemin_invalide(config, tmp_path):
    faux = FauxLanceur()
    texte_fichier = tmp_path / "notes.txt"
    texte_fichier.write_text("x")
    async with _client(config, faux) as c:
        absent = await c.call_tool("verifier_facture", {"chemin": str(tmp_path / "absente.pdf")})
        mauvais = await c.call_tool("verifier_facture", {"chemin": str(texte_fichier)})
    assert absent.is_error and "introuvable" in _texte(absent)
    assert mauvais.is_error and ".pdf" in _texte(mauvais)
    assert ("factures", "verifier") not in faux.appels


async def test_verifier_facture_ok(config, tmp_path):
    pdf = tmp_path / "f.pdf"
    pdf.write_bytes(b"%PDF")
    async with _client(config, FauxLanceur()) as c:
        r = await c.call_tool("verifier_facture", {"chemin": str(pdf)})
    assert not r.is_error and "TVA 18,00 €" in _texte(r)


async def test_espace_cree_au_premier_appel(config):
    faux = FauxLanceur()
    async with _client(config, faux) as c:
        await c.call_tool("preparer_relances", {})
        await c.call_tool("preparer_relances", {})
    assert faux.appels.count(("relances", "seed")) == 1
    assert (config.espace / "boite").is_dir()


async def test_erreur_worker_devient_erreur_outil(config):
    async with _client(config, FauxLanceur(erreur="question")) as c:
        r = await c.call_tool("question_rh", {"question": "Pause après 6 h ?"})
        vide = await c.call_tool("question_rh", {"question": "   "})
    assert r.is_error and "VOYAGE_API_KEY" in _texte(r)
    assert vide.is_error
    lignes = Journal(config.journal).lire()
    assert lignes[-1]["outil"] == "question_rh" and lignes[-1]["statut"] == "erreur"


async def test_bilan_additionne(config, tmp_path):
    pdf = tmp_path / "f.pdf"
    pdf.write_bytes(b"%PDF")
    async with _client(config, FauxLanceur()) as c:
        await c.call_tool("verifier_facture", {"chemin": str(pdf)})
        await c.call_tool("trier_boite", {})
        await c.call_tool("lire_reponses_relances", {})
        r = await c.call_tool("bilan", {})
    t = _texte(r)
    assert "0.016 $" in t and "3 appels" in t
    assert "brouillons de réponse : 1" in t and "emails bloqués : 1" in t and "réponses de clients à confirmer : 2" in t


async def test_reinitialiser_vide_le_journal(config):
    async with _client(config, FauxLanceur()) as c:
        await c.call_tool("preparer_relances", {})
        r = await c.call_tool("reinitialiser_demo", {})
        b = await c.call_tool("bilan", {})
    assert not r.is_error and Journal(config.journal).lire() == []
    assert "0 appels" in _texte(b) and "Rien n'attend" in _texte(b)


async def test_instructions_decrivent_la_matinee(config):
    async with _client(config, FauxLanceur()) as c:
        instructions = c.initialize_result.instructions if hasattr(c, "initialize_result") else None
    from serveur_mcp_pme.serveur import INSTRUCTIONS
    texte = instructions or INSTRUCTIONS
    positions = [texte.find(o) for o in ("trier_boite", "question_rh", "preparer_relances", "lire_reponses_relances",
                                         "bilan")]
    assert -1 not in positions and positions == sorted(positions)


async def test_reinitialiser_refuse_pendant_un_appel(config):
    import threading

    import anyio
    bloque, libere = threading.Event(), threading.Event()

    class LanceurLent(FauxLanceur):
        def __call__(self, config, projet, worker, entree, python=None):
            if entree["action"] == "trier_boite":
                bloque.set()
                libere.wait(5)
            return super().__call__(config, projet, worker, entree, python)

    async with _client(config, LanceurLent()) as c:
        await c.call_tool("bilan", {})
        async with anyio.create_task_group() as tg:
            tg.start_soon(c.call_tool, "trier_boite", {})
            await anyio.to_thread.run_sync(bloque.wait, 5)
            r = await c.call_tool("reinitialiser_demo", {})
            libere.set()
    assert r.is_error and "en cours" in _texte(r)


async def test_reponses_a_confirmer_restent_comptees(config):
    async with _client(config, FauxLanceur()) as c:
        await c.call_tool("lire_reponses_relances", {})
        REPONSES[("relances", "reponses")] = ({"reponses": [], "a_traiter_total": 2}, 0.0)
        try:
            await c.call_tool("lire_reponses_relances", {})
        finally:
            REPONSES[("relances", "reponses")] = (ex.REPONSES, 0.001)
        b = await c.call_tool("bilan", {})
    assert "réponses de clients à confirmer : 2" in _texte(b)


async def test_trier_email_compte_dans_le_bilan(config, tmp_path):
    eml = tmp_path / "x.eml"
    eml.write_text("Subject: x\n\n")
    async with _client(config, FauxLanceur()) as c:
        await c.call_tool("trier_email", {"chemin": str(eml)})
        b = await c.call_tool("bilan", {})
    assert "brouillons de réponse : 1" in _texte(b)


async def test_commandes_et_taches_par_le_protocole(config):
    async with _client(config, FauxLanceur()) as c:
        r = await c.call_tool("preparer_commande", {"lignes": [{"ref": "DOU-E27", "quantite": 20}]})
        mauvais = await c.call_tool("preparer_commande", {"lignes": [{"ref": "DOU-E27", "quantite": "20"}]})
        t = await c.call_tool("ajouter_tache", {"texte": "Appeler le verrier", "echeance": "2026-10-20"})
        pas_une_date = await c.call_tool("ajouter_tache", {"texte": "x", "echeance": "demain"})
        b = await c.call_tool("bilan", {})
    assert _texte(r).startswith("BROUILLON ") and not r.is_error
    assert mauvais.is_error and "entier" in _texte(mauvais)
    assert not t.is_error and "20/10/2026" in _texte(t)
    assert pas_une_date.is_error
    assert "commandes en brouillon : 1" in _texte(b)
