"""Applies the decision rule of PLAN.md, Phase 5a, to the controls of scripts/phase5_placebo_cause.py."""
import numpy as np
import pandas as pd

from offball.paths import CONFIG, PROCESSED, REPORTS, match_ids

R = CONFIG["run_value"]
d = pd.read_parquet(PROCESSED / "placebo_cause.parquet").dropna(subset=["effect_B"])
new = pd.read_parquet(PROCESSED / "placebo_cause_redraw.parquet").dropna(subset=["effect_B"])
d = pd.concat([d, new.assign(kind=new.kind + " redraw"), new[(new.kind == "C1") & ~new.keeps].assign(kind="C1 loses the ball"),
               new[(new.kind == "C1") & new.keeps].assign(kind="C1 keeps the ball")], ignore_index=True)
ids = np.sort(match_ids())
K = {k: (g.groupby("match_id").effect_B.sum().reindex(ids, fill_value=0).to_numpy(), g.groupby("match_id").size().reindex(ids, fill_value=0).to_numpy())
     for k, g in d.groupby("kind")}


def estimate(weights: dict, use) -> dict:
    """Weighted sum of kind means, e.g. {'P3': 1, 'C2': -1}; the same resampled matches enter every term."""
    pick = np.random.default_rng(R["seed"]).integers(0, len(use), (R["n_bootstrap"], len(use)))
    point = sum(w * K[k][0][use].sum() / K[k][1][use].sum() for k, w in weights.items())
    b = sum(w * K[k][0][use][pick].sum(1) / K[k][1][use][pick].sum(1) for k, w in weights.items())
    lo, hi = np.quantile(b, [0.025, 0.975])
    return dict(mean=point, lo=lo, hi=hi)


rows = {"P3": {"P3": 1}, "C1 matched state": {"C1": 1}, "C2 matched state, keeps the ball": {"C2": 1}, "O other player, same moment": {"O": 1},
        "M matched to O, keeps the ball": {"M": 1}, "P3 6 s before": {"P3 6 s before": 1}, "P3 no noise": {"P3 no noise": 1},
        "H1: P3 - C1": {"P3": 1, "C1": -1}, "H2: P3 - C2": {"P3": 1, "C2": -1}, "H3: O - M": {"O": 1, "M": -1},
        "H4: (P3 - C2) - (O - M)": {"P3": 1, "C2": -1, "O": -1, "M": 1}, "H5: no noise - noise": {"P3 no noise": 1, "P3": -1},
        "C1 redraw": {"C1 redraw": 1}, "C2 redraw": {"C2 redraw": 1}, "H1 redraw: P3 - C1": {"P3": 1, "C1 redraw": -1},
        "H2 redraw: P3 - C2": {"P3": 1, "C2 redraw": -1}, "H4 redraw: (P3 - C2) - (O - M)": {"P3": 1, "C2 redraw": -1, "O": -1, "M": 1},
        "C1 redraw, loses the ball": {"C1 loses the ball": 1}, "C1 redraw, keeps the ball": {"C1 keeps the ball": 1}}
every = np.arange(len(ids))
t = pd.DataFrame([dict(row=k, n=int(sum(K[j][1].sum() for j in w if len(w) == 1)) or None) | estimate(w, every)
                  | dict(first_half=estimate(w, every[:10])["mean"], second_half=estimate(w, every[10:])["mean"]) for k, w in rows.items()]).set_index("row")
t.round(5).to_csv(REPORTS / "phase5_placebo_cause.csv")
print(t.round(3).to_string())

p3 = t.loc["P3"]
halves = lambda r: np.sign(r.first_half) == np.sign(r.second_half) == np.sign(r["mean"])  # noqa: E731
for h, control, name in (("H1", "C1 matched state", "H1: P3 - C1"), ("H2", "C2 matched state, keeps the ball", "H2: P3 - C2"),
                         ("H1 redraw", "C1 redraw", "H1 redraw: P3 - C1"), ("H2 redraw", "C2 redraw", "H2 redraw: P3 - C2")):
    c, diff = t.loc[control], t.loc[name]
    print(h, "explains P3:", bool(c.hi < 0 and c["mean"] <= p3["mean"] / 2 and diff.lo <= 0 <= diff.hi and halves(c)))
for h, name in (("H3", "H3: O - M"), ("H4", "H4: (P3 - C2) - (O - M)"), ("H4 redraw", "H4 redraw: (P3 - C2) - (O - M)")):
    r = t.loc[name]
    print(h, "supported:", bool((r.lo > 0 or r.hi < 0) and halves(r)))
g = d[d.kind == "P3"]
q = (g.gap_sq * g.n_swapped).sum() / (g.pool_sq * g.n_swapped).sum()
bias = -(1 - q) * t.loc["H5: no noise - noise", "mean"]
print(f"H5: observed / drawn squared residual {q:.3f}, implied bias {bias:+.4f}, explains P3:", bool(bias <= p3["mean"] / 2))
s = d.groupby("kind")[["x", "ball_x", "n_near", "defenders_ahead", "gap_x", "gap_y", "real_B"]].mean()
print(s.join((d.gap_sq * d.n_swapped).groupby(d.kind).sum().div((d.pool_sq * d.n_swapped).groupby(d.kind).sum()).rename("q")).round(3).to_string())
