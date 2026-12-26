"""Effects per window. Modes starting with `placebo` never touch real runs; the others do."""
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import numpy as np
import pandas as pd

from offball.paths import CONFIG, PROCESSED, match_ids
from offball.run_value import Valuer, danger_surface


def one_match(match_id: int, mode: str, danger: np.ndarray) -> pd.DataFrame:
    v = Valuer(match_id, danger)
    w = v.placebos() if mode.startswith("placebo") else v.runs().assign(kind=mode)
    if mode == "runs_early":
        w["t0"] -= 10
    out = [(v.effect(int(t), int(r), not mode.endswith("all_defenders")) or {}) for t, r in zip(w.t0, w.runner)]
    return pd.concat([w.reset_index(drop=True), pd.DataFrame(out)], axis=1).assign(match_id=match_id)


if __name__ == "__main__":
    mode = sys.argv[1]
    assert mode in ("placebo", "placebo_all_defenders", "runs", "runs_early", "runs_all_defenders")
    f = PROCESSED / "danger.npy"
    if not f.exists():
        np.save(f, danger_surface())
    with ProcessPoolExecutor(CONFIG["tracking"]["n_workers"]) as ex:
        d = pd.concat(ex.map(partial(one_match, mode=mode, danger=np.load(f)), match_ids()), ignore_index=True)
    d.to_parquet(PROCESSED / f"effects_{mode}.parquet", index=False)
    print(mode, len(d), "usable", d.groupby("kind").effect_A.count().to_dict())
