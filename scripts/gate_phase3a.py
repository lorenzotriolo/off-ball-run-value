"""Gate 3a: ghost vs constant velocity on unseen matches, then: does it transfer to windows with runs?"""
import json

import numpy as np
import pandas as pd

from offball.paths import CONFIG, PROCESSED, REPORTS

G = CONFIG["ghost"]
MODELS = ["constant position", "constant velocity", "damped velocity", "line velocity + decaying residual", "ridge", "ghost"]
rng = np.random.default_rng(G["seed"])


def ci(values: np.ndarray, code: np.ndarray, pick: np.ndarray):
    """Mean over rows, interval from resampling matches."""
    n = pick.shape[1]
    S, N = np.bincount(code, values, n), np.bincount(code, minlength=n)
    b = S[pick].sum(1) / N[pick].sum(1)
    return values.mean(), *np.quantile(b, [0.025, 0.975]), int(((S / np.maximum(N, 1)) < 0).sum())


rows, passed = [], []
for trained in ("detected", "all"):
    d = pd.read_parquet(PROCESSED / f"ghost_errors_{trained}.parquet")
    ids, d["code"] = np.unique(d.match_id, return_inverse=True)
    pick = rng.integers(0, len(ids), (G["n_bootstrap"], len(ids)))
    for h in G["horizons_frames"]:
        k = d[(d.h == h) & d.no_run & (d.seen if trained == "detected" else True)]
        best = min(MODELS[1:4], key=lambda m: k[f"err_{m}"].mean())
        for m in MODELS:
            diff = (k[f"err_{m}"] - k["err_constant velocity"]).to_numpy(float)
            mean, lo, hi, better = ci(diff, k.code.to_numpy(), pick)
            rows.append(dict(rows_used=trained, h_s=h / 10, model=m, n=len(k), error_m=k[f"err_{m}"].mean(),
                             vs_cv=mean, lo=lo, hi=hi, matches_better=better))
        diff = (k["err_ghost"] - k[f"err_{best}"]).to_numpy(float)
        mean, lo, hi, better = ci(diff, k.code.to_numpy(), pick)
        rows.append(dict(rows_used=trained, h_s=h / 10, model=f"ghost minus best baseline ({best})", n=len(k),
                         vs_cv=mean, lo=lo, hi=hi, matches_better=better))
        if trained == "detected" and h in (10, 20):
            passed.append(next(r for r in rows if r["h_s"] == h / 10 and r["model"] == "ghost")["hi"] < 0)
t = pd.DataFrame(rows)
t.round(4).to_csv(REPORTS / "phase3_ghost_gate.csv", index=False)
print(t[(t.rows_used == "detected")].drop(columns="rows_used").round(3).to_string(index=False))
print(t[(t.rows_used == "all") & t.model.isin(["constant velocity", "ghost"])].round(3).to_string(index=False))

# transfer: windows with runs; the gap is real minus predicted, +x = towards the defender's own goal
d = pd.read_parquet(PROCESSED / "ghost_errors_detected.parquet")
ids, d["code"] = np.unique(d.match_id, return_inverse=True)
pick = rng.integers(0, len(ids), (G["n_bootstrap"], len(ids)))
out = []
for h in G["horizons_frames"]:
    k = d[(d.h == h) & d.seen]
    for name, w in (("no run", k[k.no_run]), ("logged run, defender > 25 m from any runner", k[k.logged & (k.runner_dist > G["far_from_runner_m"])]),
                    ("logged run, 10-25 m", k[k.logged & k.runner_dist.between(10, 25)]),
                    ("logged run, < 10 m", k[k.logged & (k.runner_dist < 10)])):
        c = w.code.to_numpy()
        bx = ci(w.gap_x.to_numpy(float), c, pick)
        out.append(dict(h_s=h / 10, windows=name, n=len(w), ghost_err=w.err_ghost.mean(), cv_err=w["err_constant velocity"].mean(),
                        gap_x=bx[0], lo=bx[1], hi=bx[2], cv_gap_x=w.cv_gap_x.mean(), gap_y=w.gap_y.mean()))
o = pd.DataFrame(out)
o.round(4).to_csv(REPORTS / "phase3_ghost_transfer.csv", index=False)
print(o.round(3).to_string(index=False))
(REPORTS / "phase3_gate_a.json").write_text(json.dumps(dict(passed_1s=bool(passed[0]), passed_2s=bool(passed[1]))))
assert all(passed), "GATE 3a FAILED"
print("GATE 3a PASSED")
