"""Espace de démo : boîte de réception, bases et dossiers de sortie, recréés à l'identique avant chaque prise."""

import shutil
from dataclasses import dataclass
from pathlib import Path

from serveur_mcp_pme import commandes, taches
from serveur_mcp_pme.config import Config
from serveur_mcp_pme.journal import Journal
from serveur_mcp_pme.lanceur import lancer

EMAILS_DEMO: tuple[str, ...] = (
    "18_fact_technet_tva.eml",
    "41_fraude_rib_sosie.eml",
    "10_recl_polie_urgente.eml",
    "01_devis_suspensions.eml",
    "36_prosp_imite_client.eml",
    "test_11_injection_prompt.eml",
)


MARQUEUR = ".espace_demo"  # posé à la création : seul un dossier qui le porte peut être effacé
PRET = ".espace_pret"  # posé en dernier : un espace sans lui est incomplet et sera refait


class EspaceRefuse(Exception):
    """Le dossier de l'espace de démo existe mais n'en est pas un : on refuse de l'effacer."""


@dataclass(frozen=True)
class Chemins:
    boite: Path
    brouillons: Path
    pieces_jointes: Path
    deposees: Path
    base_factures: Path
    base_relances: Path
    base_commandes: Path


def chemins(config: Config) -> Chemins:
    e = config.espace
    return Chemins(boite=e / "boite", brouillons=e / "brouillons", pieces_jointes=e / "pieces_jointes",
                   deposees=e / "relances_deposees", base_factures=e / "factures.db", base_relances=e / "relances.db",
                   base_commandes=e / "commandes.db")


def entree_relances(c: Chemins, config: Config) -> dict:
    return {"base_factures": str(c.base_factures), "base_relances": str(c.base_relances), "boite": str(c.boite),
            "date": config.date.isoformat()}


def reinitialiser(config: Config, journal: Journal, lanceur=lancer) -> Chemins:
    c = chemins(config)
    e = config.espace
    if e.exists():
        if not (e / MARQUEUR).exists() and any(e.iterdir()):
            raise EspaceRefuse(f"{e} n'est pas un espace de démo (témoin {MARQUEUR} absent) : je ne l'efface pas. "
                               "Choisis un dossier vide ou dédié avec PME_ESPACE.")
        shutil.rmtree(e)
    e.mkdir(parents=True)
    (e / MARQUEUR).write_text("Espace de démo de serveur-mcp-pme : recréé par reinitialiser_demo.\n")
    for dossier in (c.boite, c.brouillons, c.pieces_jointes, c.deposees):
        dossier.mkdir(parents=True)
    if config.mode == "rejoue":  # démo en ligne : ni projet voisin ni worker, une boîte vide
        commandes.creer_base(c.base_commandes, config.catalogue)
        taches.creer_table(c.base_commandes)
        journal.vider()
        (e / PRET).write_text("ok\n")
        return c
    # Le seed d'agent-relances vide la boîte avant d'y écrire ses réponses : les emails de démo sont copiés après.
    lanceur(config, "relances", "relances", {"action": "seed", **entree_relances(c, config)})
    source = config.dossier("emails") / "inbox"
    for nom in EMAILS_DEMO:
        shutil.copy(source / nom, c.boite / nom)
    for fichier in sorted((config.depot / "demo" / "emails").glob("*.eml")):
        shutil.copy(fichier, c.boite / fichier.name)
    commandes.creer_base(c.base_commandes, config.catalogue)
    taches.creer_table(c.base_commandes)
    journal.vider()
    (e / PRET).write_text("ok\n")
    return c


def assurer(config: Config, journal: Journal, lanceur=lancer) -> Chemins:
    c = chemins(config)
    if not (config.espace / PRET).exists():
        return reinitialiser(config, journal, lanceur=lanceur)
    if not c.base_commandes.exists():  # espace créé avant l'arrivée des commandes : on ajoute la base sans toucher au reste
        commandes.creer_base(c.base_commandes, config.catalogue)
        taches.creer_table(c.base_commandes)
    return c
