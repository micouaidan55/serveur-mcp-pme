"""Journal JSONL de chaque appel d'outil : outil, durée, coût, statut."""

import json
from datetime import datetime
from pathlib import Path


class Journal:
    def __init__(self, chemin: Path):
        self.chemin = Path(chemin)

    def ajouter(self, outil: str, duree_s: float, cout_usd: float, statut: str, detail: str = "") -> None:
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        ligne = {"horodatage": datetime.now().isoformat(timespec="seconds"), "outil": outil,
                 "duree_s": round(duree_s, 2), "cout_usd": round(cout_usd, 6), "statut": statut, "detail": detail}
        with self.chemin.open("a", encoding="utf-8") as f:
            f.write(json.dumps(ligne, ensure_ascii=False) + "\n")

    def lire(self) -> list[dict]:
        if not self.chemin.exists():
            return []
        return [json.loads(l) for l in self.chemin.read_text(encoding="utf-8").splitlines() if l.strip()]

    def vider(self) -> None:
        self.chemin.unlink(missing_ok=True)
