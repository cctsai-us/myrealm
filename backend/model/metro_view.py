"""Metros 3D params (owner 12-04): backend/data/estates/metro_view.json, one row per metro
(templates/estates/metro_view.json). MetroViewRepo is the only code that reads or writes the file."""
import json                                                          # the file's format
from pathlib import Path                                             # backend/data/estates

FILE = Path(__file__).resolve().parents[1] / "data" / "estates" / "metro_view.json"   # path approved by the owner 12-04


class MetroViewRepo:
    """Every read and write of metro_view.json."""

    def __init__(self, path: Path | None = None):
        self.path = path or FILE                                     # FILE read at call time: tests point it at tmp_path

    def all(self) -> list[dict]:
        if not self.path.exists():                                   # no metro saved yet
            return []                                                # empty list, not an error
        return json.loads(self.path.read_text(encoding="utf-8"))     # read per call: edits show at once

    def get(self, metro: str) -> dict | None:
        return next((r for r in self.all() if r["metro"] == metro), None)   # None = this metro has no params yet

    def put(self, row: dict) -> dict:
        """Insert or replace the row of row["metro"]; write; read back."""
        rows = [r for r in self.all() if r["metro"] != row["metro"]] + [row]   # replace that metro only
        tmp = self.path.with_suffix(".tmp")                          # write aside first
        tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")   # same style as metros.json
        tmp.replace(self.path)                                       # swap in one step: never a half-written file
        return self.get(row["metro"])                                # what the file holds now
