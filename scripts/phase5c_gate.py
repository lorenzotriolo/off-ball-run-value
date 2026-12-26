"""Phase 5c: do the gain weights pass the positive control and the placebos? Prints no effect of real runs."""
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import numpy as np
import pandas as pd
from phase3b_value import IDS, KEYS, PICK, contrast, load, sums
from phase5_positive_control import DISTANCES, GOAL, away, towards

from offball.paths import CONFIG, PROCESSED, REPORTS, match_ids
from offball.run_value import Valuer, gain_weights, influence

NAMES = ("G1", "G2")


def one_match(match_id: int, danger: np.ndarray, use: pd.DataFrame) -> pd.DataFrame:
    v, out = Valuer(match_id, danger), []
    runs = v.runs().merge(use[use.match_id == match_id], on="event_id", validate="one_to_one")
    for r in runs.itertuples():
        e, side = v.effect(r.t0, r.runner, scene=True), v.s.sign[r.runner]
        real, zero = e["real_end"], np.zeros_like(e["real_end"])
        U = gain_weights(v.w, e["ball"])
        share = lambda q: e["mates"] / (e["others"] + influence(q, zero[:len(q)], e["ball"]).sum(1) + 1e-300)  # noqa: E731, B023
        base = share(real)
        start = v.pos[r.t0, e["swapped"]] * side
        i = int(np.argmin(np.hypot(*(start - v.pos[r.t0, r.runner] * side).T)))
        end = v.pos[r.t0 + CONFIG["run_value"]["horizon_frames"], r.runner] * side
        scenes = {("removed", np.nan): np.delete(real, i, 0)}
        for d in DISTANCES:
            for name, move in (("follow", partial(towards, target=end, d=d)), ("pulled out", partial(away, target=GOAL, d=d))):
                scenes[name, d] = np.vstack([real[:i], move(real[i])[None], real[i + 1:]])
            scenes["follow, all", d] = towards(real, end, d)
        for (name, d), q in scenes.items():
            change = share(q) - base
            out.append(dict(match_id=match_id, event_id=r.event_id, shift=name, metres=d) | {g: 100 * U[g] @ change for g in NAMES})
    return pd.DataFrame(out)


def standard_error(d: pd.Series, m: pd.Series) -> float:
    S, N = sums(d, m)
    return float((S[PICK].sum(1) / N[PICK].sum(1)).std())


if __name__ == "__main__":
    info = pd.read_parquet(PROCESSED / "run_cost.parquet")[[*KEYS, "targeted"]]
    r = load("runs").merge(info, on=KEYS, validate="one_to_one")
    un = r[~r.targeted.astype(bool) & r.effect_B.notna()]
    placebo = load("placebo")
    p3 = placebo[placebo.kind.str.startswith("P3")].dropna(subset=["effect_B"])
    pair = un.merge(p3, on=KEYS, suffixes=("", "_pre"), validate="one_to_one")
    assert len(pair) == 953 and len(IDS) == 20
    f = PROCESSED / "positive_control_gain.parquet"
    with ProcessPoolExecutor(CONFIG["tracking"]["n_workers"]) as ex:
        c = pd.concat(ex.map(partial(one_match, danger=np.load(PROCESSED / "danger.npy"), use=pair[KEYS]), match_ids()), ignore_index=True)
    c.to_parquet(f, index=False)
    rows = []
    for g in NAMES:
        need = 2.8 * standard_error(pair[f"effect_{g}"] - pair[f"effect_{g}_pre"], pair.match_id)
        for (name, d), x in c.groupby(["shift", "metres"], dropna=False):
            k = contrast(x, None, g)
            rows.append(dict(weights=g, test=name, metres=d, value=k["mean"], lo=k["lo"], hi=k["hi"], needed=need, ok=k["mean"] >= need))
        for name, x in placebo.groupby("kind"):
            k = contrast(x, None, f"effect_{g}")
            rows.append(dict(weights=g, test=name, metres=np.nan, value=k["mean"], lo=k["lo"], hi=k["hi"], needed=np.nan, ok=k["lo"] <= 0 <= k["hi"]))
    t = pd.DataFrame(rows)
    t.round(6).to_csv(REPORTS / "phase5c_gate.csv", index=False)
    for g, x in t.groupby("weights"):
        must = x[((x.test == "pulled out") & (x.metres == 2)) | (x.test == "removed") | x.test.str.startswith("P")]
        print(g, "PASSED" if must.ok.all() else "FAILED")
        print(x.drop(columns="weights").round(4).to_string(index=False))
