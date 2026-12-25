import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/opendata/data"
PROCESSED = ROOT / "data/processed"
REPORTS = ROOT / "reports"
CONFIG = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf8"))


def match_ids() -> list[int]:
    ids = sorted(int(p.name) for p in (RAW / "matches").iterdir() if p.is_dir())
    assert len(ids) == 20, f"expected 20 matches, found {len(ids)}"
    return ids
