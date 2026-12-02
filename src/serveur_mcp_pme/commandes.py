"""Catalogue fournisseurs et commandes : brouillon, jeton de confirmation, expiration. Aucun appel à une IA."""

import hashlib
import hmac
import json
import secrets
import sqlite3
import unicodedata
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

TVA = 0.20
EXPIRATION = timedelta(minutes=10)
QUANTITE_MAX = 1000


class ErreurCommande(Exception):
    pass


@dataclass
class Ligne:
    ref: str
    quantite: int


@dataclass
class Brouillon:
    id: str
    fournisseur: str
    lignes: list[dict]
    total_ht: float
    total_ttc: float
    delai_jours: int
    expire: datetime


def _normaliser(texte: str) -> str:
    sans_accents = unicodedata.normalize("NFD", texte)
    return "".join(c for c in sans_accents if not unicodedata.combining(c)).casefold()


def _connexion(chemin: Path) -> sqlite3.Connection:
    connexion = sqlite3.connect(chemin)
    connexion.row_factory = sqlite3.Row
    return connexion


def creer_base(chemin: Path, catalogue: Path) -> None:
    donnees = json.loads(Path(catalogue).read_text(encoding="utf-8"))
    with closing(_connexion(chemin)) as c, c:
        c.executescript(
            """
            DROP TABLE IF EXISTS articles; DROP TABLE IF EXISTS fournisseurs;
            DROP TABLE IF EXISTS brouillons; DROP TABLE IF EXISTS commandes;
            CREATE TABLE fournisseurs (nom TEXT PRIMARY KEY, email TEXT, franco_ht REAL, habituel INTEGER, famille TEXT);
            CREATE TABLE articles (ref TEXT PRIMARY KEY, libelle TEXT, libelle_norm TEXT, fournisseur TEXT,
                prix_ht REAL, unite TEXT, delai_jours INTEGER, stock_atelier INTEGER);
            CREATE TABLE brouillons (id TEXT PRIMARY KEY, fournisseur TEXT, lignes TEXT, total_ht REAL,
                total_ttc REAL, delai_jours INTEGER, expire TEXT, statut TEXT);
            CREATE TABLE commandes (numero TEXT PRIMARY KEY, id_brouillon TEXT, fournisseur TEXT, lignes TEXT,
                total_ht REAL, total_ttc REAL, delai_jours INTEGER, statut TEXT, confirmee_le TEXT);
            """
        )
        for f in donnees["fournisseurs"]:
            c.execute("INSERT INTO fournisseurs VALUES (?,?,?,?,?)",
                      (f["nom"], f["email"], f["franco_ht"], int(f["habituel"]), f.get("famille", "")))
        for a in donnees["articles"]:
            c.execute("INSERT INTO articles VALUES (?,?,?,?,?,?,?,?)",
                      (a["ref"], a["libelle"], _normaliser(a["libelle"]), a["fournisseur"], a["prix_ht"],
                       a["unite"], a["delai_jours"], a["stock_atelier"]))


def chercher(chemin: Path, texte: str, limite: int = 5) -> list[dict]:
    mot = _normaliser(texte.strip())
    with closing(_connexion(chemin)) as c:
        lignes = c.execute("SELECT * FROM articles ORDER BY ref").fetchall()
    trouves = [dict(r) for r in lignes if mot in r["libelle_norm"] or mot in _normaliser(r["ref"])]
    for t in trouves:
        del t["libelle_norm"]
    return trouves[:limite]


def preparer(chemin: Path, lignes: list[Ligne], maintenant: datetime) -> Brouillon:
    if not lignes:
        raise ErreurCommande("Aucune ligne à commander.")
    with closing(_connexion(chemin)) as c, c:
        details, fournisseurs, delai = [], set(), 0
        for ligne in lignes:
            article = c.execute("SELECT * FROM articles WHERE ref = ?", (ligne.ref,)).fetchone()
            if article is None:
                raise ErreurCommande(f"Référence inconnue : {ligne.ref}.")
            if not 0 < ligne.quantite <= QUANTITE_MAX:
                raise ErreurCommande(f"Quantité refusée pour {ligne.ref} : entre 1 et {QUANTITE_MAX}.")
            fournisseurs.add(article["fournisseur"])
            delai = max(delai, article["delai_jours"])
            details.append({"ref": article["ref"], "libelle": article["libelle"], "quantite": ligne.quantite,
                            "prix_ht": article["prix_ht"], "total_ht": round(ligne.quantite * article["prix_ht"], 2)})
        if len(fournisseurs) > 1:
            raise ErreurCommande("Une commande ne peut viser qu'un seul fournisseur : " + ", ".join(sorted(fournisseurs)) + ".")
        total_ht = round(sum(d["total_ht"] for d in details), 2)
        brouillon = Brouillon(secrets.token_urlsafe(8), fournisseurs.pop(), details, total_ht,
                              round(total_ht * (1 + TVA), 2), delai, maintenant + EXPIRATION)
        c.execute("UPDATE brouillons SET statut = 'annule' WHERE statut = 'ouvert'")
        c.execute("INSERT INTO brouillons VALUES (?,?,?,?,?,?,?,?)",
                  (brouillon.id, brouillon.fournisseur, json.dumps(details, ensure_ascii=False), total_ht,
                   brouillon.total_ttc, delai, brouillon.expire.isoformat(), "ouvert"))
    return brouillon


def jeton(secret: str, id_brouillon: str) -> str:
    return hmac.new(secret.encode(), id_brouillon.encode(), hashlib.sha256).hexdigest()


def _commande(r: sqlite3.Row) -> dict:
    d = dict(r)
    d["lignes"] = json.loads(d["lignes"])
    return d


def confirmer(chemin: Path, id_brouillon: str, jeton_recu: str | None, secret: str | None,
              maintenant: datetime) -> dict:
    with closing(_connexion(chemin)) as c, c:
        b = c.execute("SELECT * FROM brouillons WHERE id = ?", (id_brouillon,)).fetchone()
        if b is None:
            raise ErreurCommande("Brouillon inconnu.")
        if b["statut"] == "confirme":
            raise ErreurCommande("Brouillon déjà confirmé.")
        if b["statut"] != "ouvert":
            raise ErreurCommande("Brouillon annulé.")
        if maintenant > datetime.fromisoformat(b["expire"]):
            raise ErreurCommande("Brouillon expiré : refaites la préparation.")
        if secret is not None and not (jeton_recu and hmac.compare_digest(jeton_recu, jeton(secret, id_brouillon))):
            raise ErreurCommande("Jeton de confirmation invalide.")
        # Le statut est repris DANS la transaction d'écriture : deux confirmations simultanées
        # (Claude Desktop exécute les outils dans des fils) ont lu « ouvert » toutes les deux,
        # mais une seule peut faire passer le brouillon à « confirme ».
        passe = c.execute("UPDATE brouillons SET statut = 'confirme' WHERE id = ? AND statut = 'ouvert'",
                          (id_brouillon,))
        if passe.rowcount != 1:
            raise ErreurCommande("Brouillon déjà confirmé.")
        total = c.execute("SELECT COUNT(*) FROM commandes").fetchone()[0]
        numero = f"CMD-{maintenant.year}-{total + 1:04d}"
        c.execute("INSERT INTO commandes VALUES (?,?,?,?,?,?,?,?,?)",
                  (numero, id_brouillon, b["fournisseur"], b["lignes"], b["total_ht"], b["total_ttc"],
                   b["delai_jours"], "a_transmettre", maintenant.isoformat()))
        return _commande(c.execute("SELECT * FROM commandes WHERE numero = ?", (numero,)).fetchone())


def lister(chemin: Path) -> list[dict]:
    with closing(_connexion(chemin)) as c:
        return [_commande(r) for r in c.execute("SELECT * FROM commandes ORDER BY rowid DESC")]
