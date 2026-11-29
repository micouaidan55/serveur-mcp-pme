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
}
ENTREPRISE = "Atelier Lumière SAS"
DOMAINE = "atelier-lumiere.fr"
DOMAINES_CONNUS: tuple[str, ...] = ("hotel-canuts.fr", "bureauplus.fr", "imprimerie-dupont.fr", "transports-martin.fr")
DATE_DEMO = date(2026, 10, 15)
DEPOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Config:
    racine: Path
    espace: Path
    date_demo: date | None
    delai_s: float
    depot: Path = DEPOT

    @classmethod
    def depuis_env(cls) -> "Config":
        date_env = os.environ.get("PME_DATE", "").strip()
        return cls(
            racine=Path(os.environ.get("PME_RACINE") or DEPOT.parent).expanduser(),
            espace=Path(os.environ.get("PME_ESPACE") or DEPOT / "espace_demo").expanduser(),
            date_demo=None if date_env == "aujourdhui" else (date.fromisoformat(date_env) if date_env else DATE_DEMO),
            delai_s=float(os.environ.get("PME_DELAI_S") or 50),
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
