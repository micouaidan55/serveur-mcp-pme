"""Réglages : où trouver les projets, où écrire l'espace de démo, quelle date, quel délai."""

import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

PROJETS: dict[str, str] = {
    "factures": "agent-factures",
    "emails": "agent-emails",
    "relances": "agent-relances",
    "rh": "assistant-rh-pme",
    "salesforce": "agent-salesforce",
}
ENTREPRISE = "Atelier Lumière SAS"
DOMAINE = "atelier-lumiere.fr"
DOMAINES_CONNUS: tuple[str, ...] = ("hotel-canuts.fr", "bureauplus.fr", "imprimerie-dupont.fr", "transports-martin.fr")
DATE_DEMO = date(2026, 10, 15)
MODES: tuple[str, ...] = ("reel", "rejoue")
DEPOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Config:
    racine: Path
    espace: Path
    date_demo: date | None
    delai_s: float
    depot: Path = DEPOT
    secret_confirmation: str | None = None
    commandes_desktop: bool = False
    mode: str = "reel"

    @classmethod
    def depuis_env(cls) -> "Config":
        date_env = os.environ.get("PME_DATE", "").strip()
        mode = (os.environ.get("PME_MODE") or "reel").strip()
        if mode not in MODES:
            raise ValueError(f"PME_MODE « {mode} » inconnu : valeurs acceptées {', '.join(MODES)}.")
        return cls(
            racine=Path(os.environ.get("PME_RACINE") or DEPOT.parent).expanduser(),
            espace=Path(os.environ.get("PME_ESPACE") or DEPOT / "espace_demo").expanduser(),
            date_demo=None if date_env == "aujourdhui" else (date.fromisoformat(date_env) if date_env else DATE_DEMO),
            delai_s=float(os.environ.get("PME_DELAI_S") or 50),
            secret_confirmation=os.environ.get("PME_SECRET_CONFIRMATION") or None,
            commandes_desktop=os.environ.get("PME_COMMANDES_DESKTOP", "").strip() == "1",
            mode=mode,
        )

    def dossier(self, projet: str) -> Path:
        return self.racine / PROJETS[projet]

    def python(self, projet: str) -> Path:
        return self.dossier(projet) / ".venv" / "bin" / "python"

    @property
    def journal(self) -> Path:
        return self.espace / "journal.jsonl"

    @property
    def date(self) -> date:
        return self.date_demo or date.today()

    @property
    def base_commandes(self) -> Path:
        return self.espace / "commandes.db"

    @property
    def catalogue(self) -> Path:
        return self.depot / "demo" / "catalogue.json"
