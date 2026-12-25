"""H3b and gate: leave-match-out ghost defender against simple forecasts. Saves one model per held-out match."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from offball.ghost import FEATURES
from offball.paths import CONFIG, PROCESSED, REPORTS, match_ids

G = CONFIG["ghost"]
MODELS = PROCESSED / "ghost_models"
TAUS_S = (0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 5.0)  # decay times tried for the residual, chosen on training data


def simple_forecasts(tr, te, h):
    """Baselines. One-parameter ones are fitted on training rows."""
    s = h / 10
    vt, ve = tr[["vx", "vy"]].to_numpy(float), te[["vx", "vy"]].to_numpy(float)
    lt, le = tr[["line_vx", "line_vy"]].to_numpy(float), te[["line_vx", "line_vy"]].to_numpy(float)
    y = tr[[f"dx{h}", f"dy{h}"]].to_numpy()
    k = (vt * y).sum(0) / (vt * vt).sum(0)  # least-squares seconds of travel at current velocity, per axis
    decayed = lambda v, l, tau: l * s + (v - l) * tau * (1 - np.exp(-s / tau))  # noqa: E731, E741
    tau = min(TAUS_S, key=lambda q: np.hypot(*(decayed(vt, lt, q) - y).T).mean())
    return {"constant position": 0 * ve, "constant velocity": ve * s, "damped velocity": ve * k,
            "line velocity + decaying residual": decayed(ve, le, tau)}


def fold(job):
    held_out, h, subset = job
    need = [*FEATURES, "match_id", "frame", "defender", "det0", f"dx{h}", f"dy{h}", f"det{h}", f"no_run{h}", f"logged{h}", f"runner_dist{h}"]
    d = pd.read_parquet(PROCESSED / "ghost_rows.parquet", columns=need).dropna(subset=[f"dx{h}"])
    seen = d.det0 & d[f"det{h}"]
    train = d[(d.match_id != held_out) & d[f"no_run{h}"] & (seen if subset == "detected" else True)]
    test = d[d.match_id == held_out]
    pred = simple_forecasts(train, test, h)
    v, ve = train[["vx", "vy"]].to_numpy(float) * h / 10, test[["vx", "vy"]].to_numpy(float) * h / 10
    X, Xe = train[FEATURES].to_numpy(), test[FEATURES].to_numpy()
    models, out_h, out_r = [], np.empty_like(ve), np.empty_like(ve)
    with threadpool_limits(3):
        for a, axis in enumerate(("dx", "dy")):
            y = train[f"{axis}{h}"].to_numpy() - v[:, a]
            m = HistGradientBoostingRegressor(random_state=G["seed"], early_stopping=False, categorical_features=[FEATURES.index("role")], **G["hgb"]).fit(X, y)
            out_h[:, a] = m.predict(Xe)
            out_r[:, a] = make_pipeline(StandardScaler(), Ridge(G["ridge_alpha"])).fit(X, y).predict(Xe)
            models.append(m)
    pred |= {"ridge": ve + out_r, "ghost": ve + out_h}
    if subset == "detected":
        joblib.dump(models, MODELS / f"{held_out}_{h}.joblib")
    truth = test[[f"dx{h}", f"dy{h}"]].to_numpy()
    r = pd.DataFrame({f"err_{k}": np.hypot(*(p - truth).T) for k, p in pred.items()})
    r["gap_x"], r["gap_y"] = (truth - pred["ghost"]).T
    r["cv_gap_x"] = truth[:, 0] - pred["constant velocity"][:, 0]
    for c in ("match_id", "frame", "defender"):
        r[c] = test[c].to_numpy()
    r["seen"], r["no_run"], r["logged"] = seen[test.index].to_numpy(), test[f"no_run{h}"].to_numpy(), test[f"logged{h}"].to_numpy()
    r["runner_dist"], r["h"], r["trained_on"] = test[f"runner_dist{h}"].to_numpy(), h, subset
    return r


if __name__ == "__main__":
    MODELS.mkdir(exist_ok=True)
    subset = sys.argv[1]
    jobs = [(m, h, subset) for h in G["horizons_frames"] for m in match_ids()]
    with ProcessPoolExecutor(4) as ex:
        pd.concat(ex.map(fold, jobs), ignore_index=True).to_parquet(PROCESSED / f"ghost_errors_{subset}.parquet", index=False)
    print("done", subset)
