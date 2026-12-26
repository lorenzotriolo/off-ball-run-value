"""Does the method see a displacement we put in ourselves? Plan and criterion: PLAN.md, Phase 5b."""
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import numpy as np
import pandas as pd
from phase3b_value import KEYS, contrast, load, paired

from offball.paths import CONFIG, PROCESSED, REPORTS, match_ids
from offball.run_value import GRID, Valuer, influence

DISTANCES = CONFIG["positive_control"]["distances_m"]
GOAL = np.array([52.5, 0.0])  # the goal under attack, attack towards +x


def towards(p, target, d):
    """p moved d metres towards target, never past it."""
    v = target - p
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return p + v * np.minimum(d / np.maximum(n, 1e-9), 1)


def away(p, target, d):
    v = p - target
    return p + v * d / np.linalg.norm(v, axis=-1, keepdims=True)


def one_match(match_id: int, danger: np.ndarray, use: pd.DataFrame) -> pd.DataFrame:
    v, out = Valuer(match_id, danger), []
    runs = v.runs().merge(use[use.match_id == match_id], on="event_id", validate="one_to_one")
    for r in runs.itertuples():
        e = v.effect(r.t0, r.runner, scene=True)
        side = v.s.sign[r.runner]
        real, zero = e["real_end"], np.zeros_like(e["real_end"])

        def value(q, keep=slice(None)):
            return 100 * v.w @ (e["mates"] / (e["others"] + influence(q[keep], zero[keep], e["ball"]).sum(1) + 1e-300))  # noqa: B023

        base = value(real)
        assert abs(base - e["real_B"]) < 1e-9
        start = v.pos[r.t0, e["swapped"]] * side
        i = int(np.argmin(np.hypot(*(start - v.pos[r.t0, r.runner] * side).T)))  # nearest to the runner at the start
        end = v.pos[r.t0 + CONFIG["run_value"]["horizon_frames"], r.runner] * side
        rec = dict(match_id=match_id, event_id=r.event_id, removed=value(real, np.arange(len(real)) != i) - base)
        for d in DISTANCES:
            for name, move in (("follow", partial(towards, target=end, d=d)), ("pulled out", partial(away, target=GOAL, d=d))):
                q = real.copy()
                q[i] = move(real[i])
                rec[f"{name} {d}"] = value(q) - base
            rec[f"follow, all {d}"] = value(towards(real, end, d)) - base
        out.append(rec)
    return pd.DataFrame(out)


def danger_profile() -> pd.DataFrame:
    """Share of the danger weights by zone: how much does control far from goal count?"""
    w, x = np.load(PROCESSED / "danger.npy"), GRID[:, 0]
    zones = {"own half": x < 0, "halfway line to 36 m": (x >= 0) & (x < 36), "last 16 m": x >= 36}
    return pd.DataFrame([dict(zone=k, share_of_weight=w[m].sum() / w.sum(), share_of_area=m.mean()) for k, m in zones.items()])


if __name__ == "__main__":
    danger_profile().round(4).to_csv(REPORTS / "phase5_danger_profile.csv", index=False)
    info = pd.read_parquet(PROCESSED / "run_cost.parquet")[[*KEYS, "event_subtype", "targeted"]]
    r = load("runs").merge(info, on=KEYS, validate="one_to_one")
    un = r[~r.targeted.astype(bool) & r.effect_B.notna()]
    p3 = load("placebo").query("kind.str.startswith('P3')", engine="python")
    with ProcessPoolExecutor(CONFIG["tracking"]["n_workers"]) as ex:
        s = pd.concat(ex.map(partial(one_match, danger=np.load(PROCESSED / "danger.npy"), use=un[KEYS]), match_ids()), ignore_index=True)
    s.to_parquet(PROCESSED / "positive_control.parquet", index=False)
    j = un.merge(s, on=KEYS, validate="one_to_one")
    assert len(j) == len(un)
    pair = paired(j, p3).dropna(subset=["effect_B"])

    v = pd.read_csv(REPORTS / "phase3b_value.csv").query("case == 'not targeted (main)' and measure == 'effect_B'").set_index("contrast")
    designs = {"paired": (pair, v.loc["paired"]), "all runs - P3": (j, v.loc["all runs - P3"])}
    rows = []
    for design, (d, pub) in designs.items():
        need = 2.8 * (pub.hi - pub.lo) / 3.92
        for name in ("follow", "follow, all", "pulled out"):
            x = [0, *DISTANCES]
            m = [0, *(d[f"{name} {k}"].mean() for k in DISTANCES)]
            reach = lambda y: np.interp(y, m, x, right=np.nan) if np.all(np.diff(m) > 0) else np.nan  # noqa: E731, B023
            for k in DISTANCES:
                c = contrast(d, None, f"{name} {k}")
                rows.append(dict(design=design, shift=name, metres=k, response=c["mean"], lo=c["lo"], hi=c["hi"], needed=need, detectable=c["mean"] >= need,
                                 metres_at_80_power=reach(need), metres_at_upper_bound=reach(pub.hi)))
        c = contrast(d, None, "removed")
        rows.append(dict(design=design, shift="removed", metres=np.nan, response=c["mean"], lo=c["lo"], hi=c["hi"], needed=need, detectable=c["mean"] >= need))
    t = pd.DataFrame(rows)
    t.round(6).to_csv(REPORTS / "phase5_positive_control.csv", index=False)
    print(t.round(3).to_string(index=False))
    out = []
    for name in ("follow 2", "pulled out 2"):
        for design in designs:
            a = (pair if design == "paired" else j).copy()
            a["effect_B"] += a[name]
            out.append(dict(injected=name + " m", design=design) | contrast(a, None if design == "paired" else p3, "effect_B"))
    e = pd.DataFrame(out)
    e.round(4).to_csv(REPORTS / "phase5_positive_control_end_to_end.csv", index=False)
    print(e.round(3).to_string(index=False))
    by = j.groupby("event_subtype")[["follow 2", "pulled out 2", "removed"]].mean()
    by.round(4).to_csv(REPORTS / "phase5_positive_control_by_type.csv")
    print(by.round(3).to_string())
