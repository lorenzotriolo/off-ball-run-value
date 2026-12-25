"""Fit the full and the anonymous model for every metric and store thinned joint draws of the effects."""
import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"  # one BLAS thread per worker process
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from offball.hierarchy import Model, rhat
from offball.paths import CONFIG, PROCESSED, REPORTS
from offball.profiles import METRICS, PHYSICAL, ROLES

P = CONFIG["profiles"]


def fit(job: tuple[str, bool]) -> dict:
    metric, with_player = job
    s = pd.read_parquet(PROCESSED / "season_metrics.parquet")
    v = pd.read_csv(REPORTS / "phase2_match_sd.csv").query("metric == @metric").set_index("role").loc[ROLES]
    y_raw = s[metric].to_numpy(float)
    code = lambda c: pd.factorize(s[c], sort=True)[0]  # noqa: E731
    role = s.position_group.map(ROLES.index).to_numpy()
    by_role = s.groupby("position_group")[metric]
    role_sd = by_role.std().loc[ROLES].to_numpy()  # roles differ up to 20-fold in spread
    y = (y_raw - by_role.transform("mean").to_numpy()) / role_sd[role]
    n = s["n_phys" if metric in PHYSICAL else "n_event"].to_numpy(float)
    m = Model(y, role, code("team_id"), code("player_id"), n,
              np.log(v.sd.to_numpy() / role_sd), 1 / np.sqrt(2 * v.df.to_numpy()), with_player)
    rng = np.random.default_rng([P["seed"], METRICS.index(metric), int(with_player)])
    th = m.sample(rng, P["chains"], P["warmup"], P["draws"])
    worst = max(rhat(th[:, :, i]) for i in range(th.shape[2]))
    flat = th.reshape(-1, th.shape[2])
    pick = np.linspace(0, len(flat) - 1, P["kept_effect_draws"]).astype(int)
    row, team = [], []
    for t in flat[pick]:
        e = m.effects(t, rng)
        own = e["row"] + (e["player"][code("player_id")] if with_player else 0)
        row.append(own)
        team.append(e["team"][code("team_id")])
    kind = "full" if with_player else "anon"
    np.savez_compressed(PROCESSED / f"effects/{kind}_{metric}.npz",
                        own=np.array(row, "float32"), team=np.array(team, "float32"), role_sd=role_sd)
    sd = flat[:, : len(m.names)]
    sw2 = np.exp(2 * flat[:, len(m.names):]).mean(axis=1)
    signal = (sd[:, 1:] ** 2).sum(axis=1)  # player + row
    disc = signal / (signal + sw2 / np.median(n))
    out = dict(metric=metric, model=kind, rhat=worst, median_n=np.median(n), discrimination=np.median(disc),
               disc_lo=np.quantile(disc, 0.025), disc_hi=np.quantile(disc, 0.975))
    return out | {f"sd_{k}": np.median(sd[:, i]) for i, k in enumerate(m.names)}


if __name__ == "__main__":
    (PROCESSED / "effects").mkdir(exist_ok=True)
    validity = pd.read_csv(REPORTS / "phase2_validity.csv")
    assert validity.kept.all(), "drop invalid metrics from METRICS first"
    kinds = {"full": True, "anon": False}
    jobs = [(m, kinds[k]) for k in sys.argv[1:] for m in METRICS]
    with ProcessPoolExecutor(5) as ex:
        t = pd.DataFrame(ex.map(fit, jobs))
    for k, g in t.groupby("model"):
        g.dropna(axis=1).round(3).to_csv(REPORTS / f"phase2_fit_{k}.csv", index=False)
        print(g.dropna(axis=1).round(2).to_string(index=False))
    assert t.rhat.max() < 1.05, "chains have not converged"
