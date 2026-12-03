"""Les outils de la suite PME : valident l'entrée, lancent le bon worker, journalisent et rendent un texte court."""

import functools
import re
import sqlite3
import time
import threading
from datetime import date, datetime
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from serveur_mcp_pme import commandes, espace, rendu, taches
from serveur_mcp_pme.config import Config
from serveur_mcp_pme.journal import Journal
from serveur_mcp_pme.lanceur import ErreurWorker, lancer

EXT_FACTURE = (".pdf", ".png", ".jpg", ".jpeg")
QUESTION_MAX = 1000
TEXTE_MAX = 300
ENTETE_REJOUE = "(rejoué : résultat enregistré d'une vraie exécution)"
INDISPONIBLE = "Indisponible dans la démo en ligne : cet outil a besoin des vrais agents."


def _fichier(chemin: str, extensions: tuple[str, ...]) -> Path:
    p = Path(chemin).expanduser()
    if not p.is_file():
        raise ToolError(f"Fichier introuvable : {p}")
    if p.suffix.lower() not in extensions:
        raise ToolError(f"Format non pris en charge ({p.suffix or 'sans extension'}) : attendu {', '.join(extensions)}.")
    return p.resolve()


def _lignes(lignes) -> list[commandes.Ligne]:
    """Valide ce que le modèle envoie : liste de {ref: str, quantite: int}, sans doublon de référence."""
    if not isinstance(lignes, list) or not lignes:
        raise ToolError("Indique au moins une ligne {ref, quantite}.")
    demandees, vues = [], set()
    for ligne in lignes:
        if not isinstance(ligne, dict) or not isinstance(ligne.get("ref"), str):
            raise ToolError("Chaque ligne doit contenir une référence (ref) et une quantité (quantite).")
        q = ligne.get("quantite")
        if isinstance(q, bool) or not isinstance(q, int):
            raise ToolError(f"La quantité de {ligne['ref']} doit être un nombre entier.")
        if ligne["ref"] in vues:
            raise ToolError(f"La référence {ligne['ref']} figure plusieurs fois : regroupe les quantités.")
        vues.add(ligne["ref"])
        demandees.append(commandes.Ligne(ligne["ref"], q))
    return demandees


def _compte(valeur) -> str:
    """L'identifiant d'un compte vient de chercher_compte : on refuse tout ce qui n'y ressemble pas."""
    if not isinstance(valeur, str) or not re.fullmatch(r"[^\x00-\x1f\x7f]{1,120}", valeur):
        raise ToolError("Indique l'identifiant du compte rendu par chercher_compte.")
    return valeur


def _echeance(valeur, obligatoire: bool = False) -> date | None:
    if valeur is None and not obligatoire:
        return None
    try:
        return date.fromisoformat(valeur)
    except (TypeError, ValueError):
        raise ToolError("L'échéance doit être une date au format AAAA-MM-JJ.") from None


def _appel(methode):
    """Compte l'appel comme « en cours » : reinitialiser_demo refuse d'effacer l'espace sous un worker."""
    @functools.wraps(methode)
    def enveloppe(self, *args, **kwargs):
        with self._verrou:
            self._en_cours += 1
        try:
            return methode(self, *args, **kwargs)
        finally:
            with self._verrou:
                self._en_cours -= 1
    return enveloppe


class Outils:
    def __init__(self, config: Config, lanceur=lancer, horloge=datetime.now):
        self.config = config
        self.horloge = horloge
        self.lanceur = lanceur
        self.journal = Journal(config.journal)
        self.attente: dict[str, int] = {}
        self._verrou = threading.Lock()  # compteur d'appels en cours
        self._verrou_espace = threading.Lock()  # création et remise à zéro de l'espace, un seul à la fois
        self._en_cours = 0

    # --- utilitaires ---

    def _chemins(self) -> espace.Chemins:
        with self._verrou_espace:
            try:
                return espace.assurer(self.config, self.journal, lanceur=self.lanceur)
            except (ErreurWorker, espace.EspaceRefuse, OSError) as exc:
                raise ToolError(f"Espace de démo impossible à préparer : {exc}") from None

    def _appeler(self, outil: str, projet: str, worker: str, entree: dict) -> dict:
        try:
            resultat, cout, duree = self.lanceur(self.config, projet, worker, entree)
        except ErreurWorker as exc:
            self.journal.ajouter(outil, 0.0, 0.0, "erreur", str(exc)[:300])
            raise ToolError(str(exc)) from None
        self.journal.ajouter(outil, duree, cout, "ok")
        return resultat

    def _rejoue(self, outil: str) -> str:
        """Démo en ligne : rend le résultat enregistré d'une vraie exécution, sans worker, coût 0."""
        self._chemins()  # l'espace d'abord : le journal vit dedans et ne doit pas créer le dossier seul
        t0 = time.monotonic()
        try:
            texte = (self.config.depot / "demo" / "rejoue" / f"{outil}.txt").read_text(encoding="utf-8")
        except OSError:
            self.journal.ajouter(outil, 0.0, 0.0, "erreur", "résultat enregistré introuvable")
            raise ToolError("Résultat enregistré introuvable pour la démo en ligne.") from None
        self.journal.ajouter(outil, time.monotonic() - t0, 0.0, "rejoue")
        return f"{ENTETE_REJOUE}\n{texte}"

    def _entree_emails(self, c: espace.Chemins) -> dict:
        return {"brouillons": str(c.brouillons), "pieces_jointes": str(c.pieces_jointes),
                "base_factures": str(c.base_factures), "date": self.config.date.isoformat()}

    def _compter_emails(self, r: dict, ajouter: bool = False) -> None:
        """trier_boite remplace les compteurs ; trier_email (un seul email) les augmente."""
        mails = r["emails"]
        comptes = {"brouillons de réponse": sum(1 for e in mails if e.get("brouillon")),
                   "factures jointes à valider": sum(len(e.get("factures") or []) for e in mails),
                   "emails bloqués": sum(1 for e in mails if e["statut"] in rendu.ALERTES)}
        for cle, n in comptes.items():
            self.attente[cle] = (self.attente.get(cle, 0) if ajouter else 0) + n

    # --- outils ---

    @_appel
    def verifier_facture(self, chemin: str) -> str:
        if self.config.mode == "rejoue":
            raise ToolError(INDISPONIBLE)
        p = _fichier(chemin, EXT_FACTURE)
        c = self._chemins()
        r = self._appeler("verifier_facture", "factures", "factures",
                          {"action": "verifier", "chemin": str(p), "base_factures": str(c.base_factures),
                           "date": self.config.date.isoformat()})
        self.attente["factures vérifiées à valider"] = self.attente.get("factures vérifiées à valider", 0) + 1
        return rendu.facture(r)

    @_appel
    def trier_boite(self, dossier: str | None = None) -> str:
        if self.config.mode == "rejoue":
            return self._rejoue("trier_boite")
        c = self._chemins()
        cible = Path(dossier).expanduser() if dossier else c.boite
        if not cible.is_dir():
            raise ToolError(f"Dossier introuvable : {cible}")
        r = self._appeler("trier_boite", "emails", "emails",
                          {"action": "trier_boite", "dossier": str(cible.resolve()), **self._entree_emails(c)})
        self._compter_emails(r)
        return rendu.emails(r)

    @_appel
    def trier_email(self, chemin: str) -> str:
        if self.config.mode == "rejoue":
            raise ToolError(INDISPONIBLE)
        p = _fichier(chemin, (".eml",))
        c = self._chemins()
        r = self._appeler("trier_email", "emails", "emails",
                          {"action": "trier_email", "chemin": str(p), **self._entree_emails(c)})
        self._compter_emails(r, ajouter=True)
        return rendu.emails(r)

    @_appel
    def preparer_relances(self) -> str:
        if self.config.mode == "rejoue":
            return self._rejoue("preparer_relances")
        c = self._chemins()
        r = self._appeler("preparer_relances", "relances", "relances",
                          {"action": "preparer", **espace.entree_relances(c, self.config)})
        self.attente["relances à valider"] = len(r["relances"])
        return rendu.relances(r)

    @_appel
    def lire_reponses_relances(self) -> str:
        if self.config.mode == "rejoue":
            return self._rejoue("lire_reponses_relances")
        c = self._chemins()
        r = self._appeler("lire_reponses_relances", "relances", "relances",
                          {"action": "reponses", **espace.entree_relances(c, self.config)})
        self.attente["réponses de clients à confirmer"] = r.get(
            "a_traiter_total", sum(1 for x in r["reponses"] if x["statut"] == "a_traiter"))
        return rendu.reponses(r)

    @_appel
    def question_rh(self, question: str) -> str:
        self._chemins()  # l'espace d'abord : le journal de l'appel ne doit pas créer le dossier à moitié
        question = " ".join(question.split())
        if not question:
            raise ToolError("La question est vide.")
        if len(question) > QUESTION_MAX:
            raise ToolError(f"Question trop longue (plus de {QUESTION_MAX} caractères).")
        return rendu.rh(self._appeler("question_rh", "rh", "rh", {"action": "question", "question": question}))

    # --- commandes et tâches : pas d'IA, coût 0, mais journalisées comme les autres ---

    def _local(self, outil: str, travail):
        """Exécute un travail local ; les erreurs métier deviennent des ToolError, journalisées."""
        self._chemins()  # l'espace d'abord : même un refus est journalisé, et le journal ne doit pas créer le dossier seul
        t0 = time.monotonic()
        try:
            resultat = travail()
        except (commandes.ErreurCommande, taches.ErreurTache, ToolError) as exc:
            self.journal.ajouter(outil, time.monotonic() - t0, 0.0, "erreur", str(exc)[:300])
            raise ToolError(str(exc)) from None
        except sqlite3.Error as exc:
            self.journal.ajouter(outil, time.monotonic() - t0, 0.0, "erreur", str(exc)[:300])
            raise ToolError("La base des commandes est inaccessible.") from None
        self.journal.ajouter(outil, time.monotonic() - t0, 0.0, "ok")
        return resultat

    @_appel
    def chercher_article(self, texte: str) -> str:
        def travail():
            if not isinstance(texte, str) or not texte.strip():
                raise ToolError("Indique un mot à chercher dans le catalogue.")
            return rendu.articles(commandes.chercher(self._chemins().base_commandes, texte[:100]))
        return self._local("chercher_article", travail)

    @_appel
    def preparer_commande(self, lignes: list[dict]) -> str:
        def travail():
            demandees = _lignes(lignes)
            b = commandes.preparer(self._chemins().base_commandes, demandees, self.horloge())
            self.attente["commandes en brouillon"] = 1
            return rendu.brouillon(b)
        return self._local("preparer_commande", travail)

    @_appel
    def confirmer_commande(self, id_brouillon: str, jeton: str | None = None) -> str:
        def travail():
            secret = self.config.secret_confirmation
            if secret is None and not self.config.commandes_desktop:
                raise ToolError("La confirmation de commande n'est pas activée sur ce serveur.")
            if not isinstance(id_brouillon, str):
                raise ToolError("Brouillon inconnu.")
            if secret is not None and (not isinstance(jeton, str) or not jeton.isascii()):
                raise ToolError("Jeton de confirmation invalide.")
            base = self._chemins().base_commandes
            c = commandes.confirmer(base, id_brouillon, jeton, secret, self.horloge())
            self.attente["commandes en brouillon"] = 0
            self.attente["commandes à transmettre"] = sum(
                1 for x in commandes.lister(base) if x["statut"] == "a_transmettre")
            return rendu.commande(c)
        return self._local("confirmer_commande", travail)

    @_appel
    def lister_commandes(self) -> str:
        return self._local("lister_commandes",
                           lambda: rendu.commandes_liste(commandes.lister(self._chemins().base_commandes)))

    @_appel
    def ajouter_tache(self, texte: str, echeance: str | None = None) -> str:
        def travail():
            if not isinstance(texte, str):
                raise ToolError("Le texte de la tâche doit être du texte.")
            t = taches.ajouter(self._chemins().base_commandes, texte, _echeance(echeance))
            return "Tâche ajoutée. " + rendu.tache(t)
        return self._local("ajouter_tache", travail)

    @_appel
    def lister_taches(self) -> str:
        return self._local("lister_taches", lambda: rendu.taches_liste(taches.lister(self._chemins().base_commandes)))

    @_appel
    def terminer_tache(self, id: int) -> str:
        return self._local("terminer_tache", lambda: "Tâche terminée. " + rendu.tache(
            taches.terminer(self._chemins().base_commandes, id)))

    @_appel
    def reporter_tache(self, id: int, echeance: str) -> str:
        def travail():
            jour = _echeance(echeance, obligatoire=True)
            return "Tâche reportée. " + rendu.tache(taches.reporter(self._chemins().base_commandes, id, jour))
        return self._local("reporter_tache", travail)

    # --- Salesforce : lecture seule, pas d'IA, coût 0 ---

    def _salesforce(self, outil: str, entree: dict) -> dict:
        if self.config.mode == "rejoue":
            raise ToolError(INDISPONIBLE)
        self._chemins()
        return self._appeler(outil, "salesforce", "salesforce", {"action": outil, "outil": outil, **entree})

    @_appel
    def chercher_compte(self, texte: str) -> str:
        if not isinstance(texte, str) or not 2 <= len(" ".join(texte.split())) <= 80:
            raise ToolError("Indique 2 à 80 caractères du nom du compte à chercher.")
        return rendu.comptes(self._salesforce("chercher_compte", {"texte": texte}))

    @_appel
    def impayes_client(self, compte: str) -> str:
        return rendu.impayes_crm(self._salesforce("impayes_client", {"compte": _compte(compte)}))

    @_appel
    def demandes_client(self, compte: str) -> str:
        return rendu.demandes_crm(self._salesforce("demandes_client", {"compte": _compte(compte)}))

    def bilan(self) -> str:
        return rendu.bilan(self.journal.lire(), self.attente)

    def reinitialiser_demo(self) -> str:
        with self._verrou_espace:
            with self._verrou:
                if self._en_cours:
                    raise ToolError("Un outil est en cours : réessaie la remise à zéro quand il aura fini.")
            try:
                c = espace.reinitialiser(self.config, self.journal, lanceur=self.lanceur)
            except (ErreurWorker, espace.EspaceRefuse, OSError) as exc:
                raise ToolError(str(exc)) from None
        self.attente = {}
        n = len(list(c.boite.glob("*.eml")))
        return (f"Démo remise à zéro : {n} emails dans la boîte, bases de factures, de relances, de commandes et de tâches recréées, "
                f"journal vidé. Date de travail : {self.config.date:%d/%m/%Y}.")
