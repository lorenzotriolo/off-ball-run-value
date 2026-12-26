"""Controls that isolate why P3 (same player 4 s before the run) misses zero. Placebo windows only. Plan: PLAN.md, Phase 5a."""
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from offball.paths import CONFIG, PROCESSED, match_ids
from offball.run_value import H, Valuer

R, C = CONFIG["run_value"], CONFIG["placebo_cause"]
STATE = ["x", "y", "bx", "by"]


def idle(v: Valuer, frames) -> pd.DataFrame:
    """Every attacker who does not run in [t0, t0 + h], with nobody running within the placebo distance (as in P1)."""
    s, out = v.s, []
    for t in frames:
        if s.poss[t] == 0 or t + H >= s.n_frames:
            continue
        quiet = (s.sign == s.poss[t]) & ~s.keeper & ~v.running[t] & (np.arange(len(s.ids)) != s.carrier[t]) & ~np.isnan(v.pos[t, :, 0])
        out += [(t, q, *v._state(t, q)) for q in np.flatnonzero(quiet) if v.runner_distance(t, v.pos[t, q]) > R["placebo_far_m"]]
    d = pd.DataFrame(out, columns=["t0", "runner", *STATE]).dropna().reset_index(drop=True)
    later = d.t0 + R["pre_trend_frames"]
    d["keeps"] = [t1 < s.n_frames and s.poss[t1] == s.poss[t] and s.period[t1] == s.period[t] for t, t1 in zip(d.t0, later)]
    return d


def matched(target: pd.DataFrame, pool: pd.DataFrame, rng) -> pd.DataFrame:
    """C['per_window'] different controls per target, drawn among its nearest neighbours in state."""
    _, i = cKDTree(pool[STATE]).query(target[STATE], k=R["match_neighbours"])
    pick = np.concatenate([rng.choice(row, C["per_window"], replace=False) for row in i])
    return pool.iloc[pick][["t0", "runner"]].assign(event_id=np.repeat(target.event_id.to_numpy(), C["per_window"]))


def redraw(match_id: int, danger: np.ndarray) -> pd.DataFrame:
    """C1 and C2 again with new seeds: is the first verdict an accident of the draw?"""
    v = Valuer(match_id, danger)
    d = pd.read_parquet(PROCESSED / "placebo_cause.parquet").query("match_id == @match_id and kind == 'P3'")
    p3 = d[["t0", "runner", "event_id"]].reset_index(drop=True)
    p3[STATE] = [v._state(t, r) for t, r in zip(p3.t0, p3.runner)]
    pool = idle(v, np.arange(0, v.s.n_frames - H, CONFIG["ghost"]["stride_frames"]))
    out = []
    for seed in C["redraw_seeds"]:
        rng = np.random.default_rng([seed, match_id])
        out += [matched(p3, pool, rng).assign(kind="C1"), matched(p3, pool[pool.keeps], rng).assign(kind="C2")]
    w = pd.concat(out, ignore_index=True).merge(pool[["t0", "runner", "keeps"]], on=["t0", "runner"], validate="many_to_one")
    one = w.drop_duplicates(["t0", "runner"]).reset_index(drop=True)  # a window drawn twice is computed once
    e = pd.concat([one[["t0", "runner"]], pd.DataFrame([v.effect(int(t), int(r)) or {} for t, r in zip(one.t0, one.runner)])], axis=1)
    return w.merge(e, on=["t0", "runner"], validate="many_to_one").assign(match_id=match_id)


def one_match(match_id: int, danger: np.ndarray) -> pd.DataFrame:
    v = Valuer(match_id, danger)
    s, rng = v.s, np.random.default_rng([C["seed"], match_id])
    d = pd.read_parquet(PROCESSED / "effects_placebo.parquet").query("match_id == @match_id and kind.str.startswith('P3') and effect_B.notna()")
    p3 = d[["t0", "runner", "event_id"]].reset_index(drop=True)
    p3[STATE] = [v._state(t, r) for t, r in zip(p3.t0, p3.runner)]
    frames = np.arange(0, s.n_frames - H, CONFIG["ghost"]["stride_frames"])
    pool = idle(v, frames)
    keeps = pool[pool.keeps]
    same = idle(v, np.unique(p3.t0)).merge(p3[["t0", "event_id", "runner"]].rename(columns={"runner": "will_run"}), on="t0")
    same = same[same.runner != same.will_run].groupby("event_id").sample(1, random_state=C["seed"]).reset_index(drop=True)
    runs = v.runs()
    lead = runs.assign(t0=runs.t0 - C["long_lead_frames"])
    lead = lead[[t >= 0 and s.poss[t] == s.sign[r] and not v.running[t, r] and v.runner_distance(t, v.pos[t, r]) > R["placebo_far_m"]
                 for t, r in zip(lead.t0, lead.runner)]]
    w = pd.concat([p3.assign(kind="P3"), matched(p3, pool, rng).assign(kind="C1"), matched(p3, keeps, rng).assign(kind="C2"),
                   same.assign(kind="O"), matched(same, keeps, rng).assign(kind="M"), lead.assign(kind="P3 6 s before")], ignore_index=True)[["t0", "runner", "event_id", "kind"]]
    out = [v.effect(int(t), int(r)) or {} for t, r in zip(w.t0, w.runner)]
    v.pool = [np.zeros_like(p) for p in v.pool]
    quiet = p3[["t0", "runner", "event_id"]].assign(kind="P3 no noise")
    out += [v.effect(int(t), int(r)) or {} for t, r in zip(quiet.t0, quiet.runner)]
    return pd.concat([pd.concat([w, quiet], ignore_index=True), pd.DataFrame(out)], axis=1).assign(match_id=match_id)


if __name__ == "__main__":
    mode = sys.argv[1]
    f, name = {"controls": (one_match, "placebo_cause"), "redraw": (redraw, "placebo_cause_redraw")}[mode]
    with ProcessPoolExecutor(CONFIG["tracking"]["n_workers"]) as ex:
        d = pd.concat(ex.map(partial(f, danger=np.load(PROCESSED / "danger.npy")), match_ids()), ignore_index=True)
    d.to_parquet(PROCESSED / f"{name}.parquet", index=False)
    print("windows", d.kind.value_counts().to_dict(), "| usable", d.groupby("kind").effect_B.count().to_dict())
