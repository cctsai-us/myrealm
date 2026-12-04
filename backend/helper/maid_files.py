"""Each maid's folder backend/data/figures/maids/<maid_id>/ (owner 12-04: maid.json copies and the chat log are removed);
remove() clears it when her row is deleted."""
import shutil                                                        # remove a folder tree
from pathlib import Path                                             # paths

MAIDS_DIR = Path(__file__).resolve().parents[1] / "data" / "figures" / "maids"   # backend/data/figures/maids (git-ignored)


def remove(maid_id: str) -> None:
    """Delete her folder (maid.json, notes, chat log) after her row is gone; missing folder: nothing to do."""
    shutil.rmtree(MAIDS_DIR / str(maid_id), ignore_errors=True)      # only under MAIDS_DIR, by her maid_id
