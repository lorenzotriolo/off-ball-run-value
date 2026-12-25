"""Second ghost: defenders far from every runner, with flags for a run elsewhere. Leave-match-out."""
from concurrent.futures import ProcessPoolExecutor

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from offball.ghost import FEATURES
from offball.paths import CONFIG, PROCESSED, match_ids

G, R = CONFIG["ghost"], CONFIG["run_value"]
H = R["horizon_frames"]
MODELS = PROCESSED / "ghost_far_models"


def fold(held_out: int) -> pd.DataFrame:
    cols = [*FEATURES, "match_id", "det0", f"dx{H}", f"dy{H}", f"det{H}", f"no_run{H}", f"logged{H}", f"runner_dist{H}"]
    d = pd.read_parquet(PROCESSED / "ghost_rows.parquet", columns=cols)
    d = d[d[f"dx{H}"].notna() & d.det0 & d[f"det{H}"] & (d[f"runner_dist{H}"] > R["train_far_m"])]
    X = np.column_stack([d[FEATURES].to_numpy(float), ~d[f"no_run{H}"], d[f"logged{H}"]])
    base = d[["vx", "vy"]].to_numpy(float) * H / CONFIG["tracking"]["fps"]
    truth = d[[f"dx{H}", f"dy{H}"]].to_numpy()
    te = (d.match_id == held_out).to_numpy()
    pred, models = base[te].copy(), []
    with threadpool_limits(3):
        for a in range(2):
            m = HistGradientBoostingRegressor(random_state=G["seed"], early_stopping=False,
                                              categorical_features=[FEATURES.index("role")], **G["hgb"])
            m.fit(X[~te], (truth - base)[~te, a])
            pred[:, a] += m.predict(X[te])
            models.append(m)
    joblib.dump(models, MODELS / f"{held_out}.joblib")
    r = truth[te] - pred
    return pd.DataFrame(dict(match_id=held_out, length=np.hypot(*pred.T), rx=r[:, 0], ry=r[:, 1],
                             logged=d[f"logged{H}"].to_numpy()[te], no_run=d[f"no_run{H}"].to_numpy()[te]))


if __name__ == "__main__":
    MODELS.mkdir(exist_ok=True)
    with ProcessPoolExecutor(CONFIG["tracking"]["n_workers"]) as ex:
        r = pd.concat(ex.map(fold, match_ids()), ignore_index=True)
    r.to_parquet(PROCESSED / "ghost_far_residuals.parquet", index=False)
    print(f"rows {len(r)}, mean error {np.hypot(r.rx, r.ry).mean():.3f} m")
    print(r.groupby(["logged", "no_run"])[["rx", "ry"]].mean().round(3).to_string())
