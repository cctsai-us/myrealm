"""The planning team's generator script/personas/gen_personas.py, imported as is (never forked): roll_set for a
player's four candidate maids and roll_mansion for the player's mansion. PERSONAS_DIR overrides the folder."""
from __future__ import annotations

import importlib.util
import os
import random
from functools import lru_cache
from pathlib import Path
from types import ModuleType

DEFAULT_DIR = Path(__file__).resolve().parents[2] / "script" / "personas"


@lru_cache(maxsize=1)
def gen() -> ModuleType:
    """gen_personas as a module (it only imports the standard library at load time)."""
    path = Path(os.getenv("PERSONAS_DIR") or DEFAULT_DIR) / "gen_personas.py"
    spec = importlib.util.spec_from_file_location("gen_personas", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def new_seed() -> int:
    """Same range as gen_personas' own random seeds."""
    return random.SystemRandom().randint(1, 10**9)


def roll_set(seed: int) -> dict:
    """Four candidate maids (the data files are read fresh, so edits apply to the next roll)."""
    g = gen()
    return g.roll_set(seed, g.load("traits.json"), g.load("personas.json"))


def interviews() -> dict[str, dict]:
    """archetype -> interview lines (personas.json; roll_set does not copy them)."""
    return {p["archetype"]: p.get("interview", {}) for p in gen().load("personas.json")["personas"]}


def roll_mansion(seed: int) -> dict:
    return gen().roll_mansion(seed)


def mansion_traits_version() -> int:
    return int(gen().load("mansion_traits.json")["version"])
