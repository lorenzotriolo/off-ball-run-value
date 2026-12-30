"""Do defenders near a run move differently from the forecast? A description in metres. Plan: PLAN.md, Phase 8b."""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from phase3b_value import KEYS, contrast, load

from offball.ghost import FEATURES
from offball.paths import CONFIG, PROCESSED, REPORTS, match_ids
from offball.run_value import FPS, H, R, Valuer

WINDOWS = {"runs": "run", "P1": "P1 random window", "P2": "P2 same window, other player", "P3": "P3 same player 4 s before"}


def one_match(match_id: int) -> pd.DataFrame:
    """Mean displacement of the defenders swapped in Phase 3B, one row per usable window."""
    w = pd.concat([load("runs"), load("placebo")]).query("match_id == @match_id").dropna(subset=["effect_B"]).reset_index(drop=True)
    v = Valuer(match_id, np.load(PROCESSED / "danger.npy"))
    s, rows = v.s, []
    for i, t0, runner in zip(w.index, w.t0.astype(int), w.runner.astype(int)):
        near = s.rows(t0)
        near = near[np.hypot(*(v.pos[t0, near.defender] - v.pos[t0, runner]).T) <= R["near_m"]]
        end = s.outcome(near, H)
        keep = end[f"dx{H}"].notna() & near.det0 & end[f"det{H}"]
        rows.append(near[keep].assign(window=i, runner=runner, any_run=v.any_run[t0], any_logged=v.any_logged[t0]))
    d = pd.concat(rows, ignore_index=True)
    X = d[[*FEATURES, "any_run", "any_logged"]].to_numpy(float)
    ahead = d[["vx", "vy"]].to_numpy(float) * H / FPS + np.column_stack([m.predict(X) for m in v.models])
    side = s.poss[d.frame]
    ahead[:, 1] *= d.mirror
    ghost = v.pos[d.frame, d.defender] * side[:, None] + ahead  # attack towards +x
    real, target = (v.pos[d.frame + H, d[c]] * side[:, None] for c in ("defender", "runner"))
    gap, line = real - ghost, target - ghost
    d["towards_goal"], d["towards_runner"] = gap[:, 0], (gap * line).sum(1) / np.hypot(*line.T)
    out = w[[*KEYS, "kind", "gap_x"]].join(d.groupby("window")[["towards_goal", "towards_runner"]].mean())
    assert np.allclose(out.towards_goal, out.gap_x), "not the defenders of Phase 3B"
    return out


if __name__ == "__main__":
    with ProcessPoolExecutor(CONFIG["tracking"]["n_workers"]) as ex:
        d = pd.concat(ex.map(one_match, match_ids()), ignore_index=True)
    info = pd.read_parquet(PROCESSED / "run_cost.parquet")[[*KEYS, "event_subtype", "targeted"]]
    part = {k: d[d.kind == ("runs" if k == "runs" else name)].merge(info, on=KEYS, validate="one_to_one") for k, name in WINDOWS.items()}
    runs, p3 = part["runs"], part["P3"]
    un = runs[~runs.targeted.astype(bool)]
    pair = un.merge(p3[[*KEYS, "towards_goal", "towards_runner"]], on=KEYS, suffixes=("", "_pre"), validate="one_to_one")
    rows = []
    for m in ("towards_goal", "towards_runner"):
        pair[m] -= pair[f"{m}_pre"]
        rows += [dict(measure=m, group=k, contrast="raw") | contrast(part[k], None, m) for k in ("P1", "P2", "P3")]
        rows += [dict(measure=m, group="not targeted", contrast="raw") | contrast(un, None, m),
                 dict(measure=m, group="not targeted", contrast="paired") | contrast(pair, None, m),
                 dict(measure=m, group="not targeted", contrast="all runs - P3") | contrast(un, p3, m)]
        rows += [dict(measure=m, group=k, contrast="all runs - P3, 99.5%") | contrast(g, p3, m, 0.995) for k, g in un.groupby("event_subtype")]
    t = pd.DataFrame(rows)
    t.round(4).to_csv(REPORTS / "phase8_defender_shift.csv", index=False)
    print(t.round(2).to_string(index=False))
