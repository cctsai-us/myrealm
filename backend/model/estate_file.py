"""我的莊園 data files (owner 12-04): data/estates/maps.json and districts.json (templates/estates/*.json).
MapRepo and DistrictRepo are the only code that reads them."""
import json                                                          # the files' format
from pathlib import Path                                             # backend/data/estates

DIR = Path(__file__).resolve().parents[1] / "data" / "estates"       # same folder as metros.json


class MapRepo:
    """Every read of maps.json."""

    def __init__(self, path: Path | None = None):
        self.path = path or DIR / "maps.json"                        # DIR read at call time: tests point it at tmp_path

    def all(self) -> list[dict]:
        return json.loads(self.path.read_text(encoding="utf-8"))     # read per call: edits show at once


class DistrictRepo:
    """Every read of districts.json."""

    def __init__(self, path: Path | None = None):
        self.path = path or DIR / "districts.json"                   # DIR read at call time: tests point it at tmp_path

    def all(self) -> list[dict]:
        return json.loads(self.path.read_text(encoding="utf-8"))     # read per call: edits show at once
