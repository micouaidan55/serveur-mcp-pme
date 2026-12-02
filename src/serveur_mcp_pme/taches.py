"""Liste de tâches de l'atelier (même base SQLite que les commandes). Aucun appel à une IA."""

import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

TEXTE_MAX = 300


class ErreurTache(Exception):
    pass


def _connexion(chemin: Path) -> sqlite3.Connection:
    connexion = sqlite3.connect(chemin)
    connexion.row_factory = sqlite3.Row
    return connexion


def _tache(ligne: sqlite3.Row) -> dict:
    return {"id": ligne["id"], "texte": ligne["texte"], "echeance": ligne["echeance"], "faite": bool(ligne["faite"])}


def _verifier_id(id: int) -> None:
    if isinstance(id, bool) or not isinstance(id, int):
        raise ErreurTache("Identifiant de tâche invalide.")


def _lire(c: sqlite3.Connection, id: int) -> sqlite3.Row:
    _verifier_id(id)
    ligne = c.execute("SELECT * FROM taches WHERE id = ?", (id,)).fetchone()
    if ligne is None:
        raise ErreurTache(f"Tâche {id} inconnue.")
    return ligne


def creer_table(chemin: Path) -> None:
    with closing(_connexion(chemin)) as c, c:
        c.executescript(
            """
            DROP TABLE IF EXISTS taches;
            CREATE TABLE taches (id INTEGER PRIMARY KEY AUTOINCREMENT, texte TEXT NOT NULL,
                echeance TEXT, faite INTEGER NOT NULL DEFAULT 0);
            """
        )


def ajouter(chemin: Path, texte: str, echeance: date | None) -> dict:
    texte = (texte or "").strip()
    if not texte:
        raise ErreurTache("Le texte de la tâche est vide.")
    if len(texte) > TEXTE_MAX:
        raise ErreurTache(f"Le texte dépasse {TEXTE_MAX} caractères.")
    with closing(_connexion(chemin)) as c, c:
        curseur = c.execute(
            "INSERT INTO taches (texte, echeance) VALUES (?, ?)",
            (texte, echeance.isoformat() if echeance else None),
        )
        return _tache(_lire(c, curseur.lastrowid))


def lister(chemin: Path, toutes: bool = False) -> list[dict]:
    requete = "SELECT * FROM taches" + ("" if toutes else " WHERE faite = 0")
    requete += " ORDER BY echeance IS NULL, echeance, id"
    with closing(_connexion(chemin)) as c:
        return [_tache(r) for r in c.execute(requete)]


def terminer(chemin: Path, id: int) -> dict:
    with closing(_connexion(chemin)) as c, c:
        _lire(c, id)
        c.execute("UPDATE taches SET faite = 1 WHERE id = ?", (id,))
        return _tache(_lire(c, id))


def reporter(chemin: Path, id: int, echeance: date) -> dict:
    with closing(_connexion(chemin)) as c, c:
        _lire(c, id)
        c.execute("UPDATE taches SET echeance = ? WHERE id = ?", (echeance.isoformat(), id))
        return _tache(_lire(c, id))
