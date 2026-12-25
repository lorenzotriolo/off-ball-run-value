"""One row per outfield defender and second of opponent possession: features, outcomes, run flags."""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from offball.ghost import FEATURES, MatchState
from offball.paths import CONFIG, PROCESSED, match_ids

G = CONFIG["ghost"]


def build(match_id: int) -> pd.DataFrame:
    s = MatchState(match_id)
    r = pd.concat([x for t0 in np.flatnonzero(s.poss)[:: 1] if t0 % G["stride_frames"] == 0
                   and (x := s.rows(int(t0))) is not None], ignore_index=True)
    f, d = r.frame.to_numpy(), r.defender.to_numpy()
    for h in G["horizons_frames"]:
        r = r.join(s.outcome(r, h))
        window = [np.minimum(f + k, s.n_frames - 1) for k in range(h + 1)]
        r[f"no_run{h}"] = ~np.any([s.any_run[w] for w in window], axis=0)
        r[f"logged{h}"] = np.any([s.logged[w].any(1) for w in window], axis=0)
        # distance at t0 from the defender to the nearest player who runs (logged or fast) in the window
        runs = np.any([s.logged[w] | s.fast[w] for w in window], axis=0)
        dist = np.hypot(s.arr["x"][f] - s.arr["x"][f, d][:, None], s.arr["y"][f] - s.arr["y"][f, d][:, None])
        r[f"runner_dist{h}"] = np.nanmin(np.where(runs, dist, np.inf), axis=1)
    r["match_id"] = match_id
    return r.astype({c: "float32" for c in FEATURES})


if __name__ == "__main__":
    with ProcessPoolExecutor(CONFIG["tracking"]["n_workers"]) as ex:
        d = pd.concat(ex.map(build, match_ids()), ignore_index=True)
    d.to_parquet(PROCESSED / "ghost_rows.parquet", index=False)
    print(f"rows {len(d)}, instants {d.groupby(['match_id', 'frame']).ngroups}")
    for h in G["horizons_frames"]:
        ok = d[f"dx{h}"].notna()
        seen = ok & d.det0 & d[f"det{h}"]
        print(f"h={h / 10:.0f}s usable {ok.mean():.3f}, detected at both ends {seen[ok].mean():.3f}, "
              f"no-run rows {int((ok & d[f'no_run{h}']).sum())} ({d.loc[ok, f'no_run{h}'].mean():.2f}), "
              f"no-run and detected {int((seen & d[f'no_run{h}']).sum())}")
