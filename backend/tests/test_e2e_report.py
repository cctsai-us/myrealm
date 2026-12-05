"""遊戲 › SIM (owner 12-04): a run's minutes typed on its report page go into its report.json, nothing else changes.
Runs in a throwaway folder (e2e_dir pointed at tmp_path); no DB, no real run touched."""
import json                                                          # report.json

import pytest                                                        # raises

from controller import e2e_report                                    # the code under test
from helper.errors import AppError                                   # 400 / 404


@pytest.fixture
def runs(tmp_path, monkeypatch):
    """e2e_dir = a fresh folder with one sim run (minutes unknown, as the 12-03 runs)."""
    monkeypatch.setattr(e2e_report.setting, "get", lambda db, key, *a: str(tmp_path) if key == "e2e_dir" else None)
    d = tmp_path / "20261203-110646-sim"
    d.mkdir()
    (d / "report.json").write_text(json.dumps({"run": d.name, "flow": "sim", "ok": True, "minutes": None,
                                               "issues": [], "errors": 0, "players": [{"name": "427f87"}], "steps": []}))
    return d


def test_set_minutes_kept_rest_same(runs):
    before = json.loads((runs / "report.json").read_text())
    assert e2e_report.set_minutes(None, runs.name, 60) == {"minutes": 60}
    after = json.loads((runs / "report.json").read_text())           # read back from the file
    assert after["minutes"] == 60 and {**after, "minutes": None} == before   # only minutes changed
    assert e2e_report.view(None, runs.name)["minutes"] == 60          # the page reads it
    assert not (runs / "report.json.tmp").exists()                   # no leftover


def test_set_minutes_bad_run(runs):
    with pytest.raises(AppError) as e:
        e2e_report.set_minutes(None, "../x", 5)                      # never a path
    assert e.value.status == 400
    with pytest.raises(AppError) as e:
        e2e_report.set_minutes(None, "20991231-000000-sim", 5)       # no such run
    assert e.value.status == 404
