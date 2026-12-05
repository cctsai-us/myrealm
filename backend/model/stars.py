"""Real stars (owner 12-04 "B"): backend/data/estates/stars.json (templates/estates/stars.json), imported from the Yale
Bright Star Catalogue through the admin API. StarRepo is the only code that reads or writes the file."""
import json                                                          # the file's format
from pathlib import Path                                             # backend/data/estates

FILE = Path(__file__).resolve().parents[1] / "data" / "estates" / "stars.json"   # path approved by the owner 12-04


class StarRepo:
    """Every read and write of stars.json."""

    def __init__(self, path: Path | None = None):
        self.path = path or FILE                                     # FILE read at call time: tests point it at tmp_path

    def all(self) -> list[dict]:
        if not self.path.exists():                                   # not imported yet
            return []                                                # empty list, not an error
        return json.loads(self.path.read_text(encoding="utf-8"))     # read per call: a new import shows at once

    def put_all(self, rows: list[dict]) -> int:
        """Replace the whole list; write; read back; returns how many the file holds."""
        tmp = self.path.with_suffix(".tmp")                          # write aside first
        tmp.write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")   # compact: ~9,000 rows
        tmp.replace(self.path)                                       # swap in one step: never a half-written file
        return len(self.all())                                       # what the file holds now
