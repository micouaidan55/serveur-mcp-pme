"""Les outils de la suite PME : valident l'entrée, lancent le bon worker, journalisent et rendent un texte court."""

from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from serveur_mcp_pme import espace, rendu
from serveur_mcp_pme.config import Config
from serveur_mcp_pme.journal import Journal
from serveur_mcp_pme.lanceur import ErreurWorker, lancer

EXT_FACTURE = (".pdf", ".png", ".jpg", ".jpeg")
QUESTION_MAX = 1000


def _fichier(chemin: str, extensions: tuple[str, ...]) -> Path:
    p = Path(chemin).expanduser()
    if not p.is_file():
        raise ToolError(f"Fichier introuvable : {p}")
    if p.suffix.lower() not in extensions:
        raise ToolError(f"Format non pris en charge ({p.suffix or 'sans extension'}) : attendu {', '.join(extensions)}.")
    return p.resolve()


class Outils:
    def __init__(self, config: Config, lanceur=lancer):
        self.config = config
        self.lanceur = lanceur
        self.journal = Journal(config.journal)
        self.attente: dict[str, int] = {}

    # --- utilitaires ---

    def _chemins(self) -> espace.Chemins:
        return espace.assurer(self.config, self.journal, lanceur=self.lanceur)

    def _appeler(self, outil: str, projet: str, worker: str, entree: dict) -> dict:
        try:
            resultat, cout, duree = self.lanceur(self.config, projet, worker, entree)
        except ErreurWorker as exc:
            self.journal.ajouter(outil, 0.0, 0.0, "erreur", str(exc)[:300])
            raise ToolError(str(exc)) from None
        self.journal.ajouter(outil, duree, cout, "ok")
        return resultat

    def _entree_emails(self, c: espace.Chemins) -> dict:
        return {"brouillons": str(c.brouillons), "pieces_jointes": str(c.pieces_jointes),
                "base_factures": str(c.base_factures), "date": self.config.date.isoformat()}

    def _compter_emails(self, r: dict) -> None:
        mails = r["emails"]
        self.attente["brouillons de réponse"] = sum(1 for e in mails if e.get("brouillon"))
        self.attente["factures jointes à valider"] = sum(len(e.get("factures") or []) for e in mails)
        self.attente["emails bloqués"] = sum(1 for e in mails if e["statut"] in rendu.ALERTES)

    # --- outils ---

    def verifier_facture(self, chemin: str) -> str:
        p = _fichier(chemin, EXT_FACTURE)
        c = self._chemins()
        r = self._appeler("verifier_facture", "factures", "factures",
                          {"action": "verifier", "chemin": str(p), "base_factures": str(c.base_factures),
                           "date": self.config.date.isoformat()})
        self.attente["factures vérifiées à valider"] = self.attente.get("factures vérifiées à valider", 0) + 1
        return rendu.facture(r)

    def trier_boite(self, dossier: str | None = None) -> str:
        c = self._chemins()
        cible = Path(dossier).expanduser() if dossier else c.boite
        if not cible.is_dir():
            raise ToolError(f"Dossier introuvable : {cible}")
        r = self._appeler("trier_boite", "emails", "emails",
                          {"action": "trier_boite", "dossier": str(cible.resolve()), **self._entree_emails(c)})
        self._compter_emails(r)
        return rendu.emails(r)

    def trier_email(self, chemin: str) -> str:
        p = _fichier(chemin, (".eml",))
        c = self._chemins()
        r = self._appeler("trier_email", "emails", "emails",
                          {"action": "trier_email", "chemin": str(p), **self._entree_emails(c)})
        return rendu.emails(r)

    def preparer_relances(self) -> str:
        c = self._chemins()
        r = self._appeler("preparer_relances", "relances", "relances",
                          {"action": "preparer", **espace.entree_relances(c, self.config)})
        self.attente["relances à valider"] = len(r["relances"])
        return rendu.relances(r)

    def lire_reponses_relances(self) -> str:
        c = self._chemins()
        r = self._appeler("lire_reponses_relances", "relances", "relances",
                          {"action": "reponses", **espace.entree_relances(c, self.config)})
        self.attente["réponses de clients à confirmer"] = sum(1 for x in r["reponses"] if x["statut"] == "a_traiter")
        return rendu.reponses(r)

    def question_rh(self, question: str) -> str:
        question = " ".join(question.split())
        if not question:
            raise ToolError("La question est vide.")
        if len(question) > QUESTION_MAX:
            raise ToolError(f"Question trop longue (plus de {QUESTION_MAX} caractères).")
        return rendu.rh(self._appeler("question_rh", "rh", "rh", {"action": "question", "question": question}))

    def bilan(self) -> str:
        return rendu.bilan(self.journal.lire(), self.attente)

    def reinitialiser_demo(self) -> str:
        try:
            c = espace.reinitialiser(self.config, self.journal, lanceur=self.lanceur)
        except ErreurWorker as exc:
            raise ToolError(str(exc)) from None
        self.attente = {}
        n = len(list(c.boite.glob("*.eml")))
        return (f"Démo remise à zéro : {n} emails dans la boîte, bases de factures et de relances recréées, "
                f"journal vidé. Date de travail : {self.config.date:%d/%m/%Y}.")
