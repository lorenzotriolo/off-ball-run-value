"""Second look at the archetype solutions that passed: multiplicity and uncertainty of the profiles.

20 (role, k) pairs were tried, so the null p-value is compared with 0.05 / 20. The clusters must also
survive when profiles are replaced by posterior draws instead of posterior means.
"""
import os

os.environ["OMP_NUM_THREADS"] = "1"
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

from offball.paths import CONFIG, PROCESSED, REPORTS
from offball.profiles import METRICS, ROLES
from phase2_archetypes import weakest_jaccard

P = CONFIG["profiles"]
N_NULL, CHUNKS = 1000, 8


def profiles(role: str) -> np.ndarray:
    s = pd.read_parquet(PROCESSED / "season_metrics.parquet")
    keep = (s[["n_phys", "n_event"]].min(axis=1) >= P["similarity_min_matches"]) & (s.position_group == role)
    own = np.stack([np.load(PROCESSED / f"effects/full_{m}.npz")["own"] for m in METRICS], axis=2)
    return own[:, keep.to_numpy()]


def null_chunk(job) -> list[float]:
    mean, cov, n, k, seed = job
    rng = np.random.default_rng(seed)
    return [weakest_jaccard(rng.multivariate_normal(mean, cov, n), k, 20, rng) for _ in range(N_NULL // CHUNKS)]


if __name__ == "__main__":
    t = pd.read_csv(REPORTS / "phase2_archetypes.csv")
    limit, rows = 0.05 / len(t), []
    with ProcessPoolExecutor(CHUNKS) as ex:
        for c in t[t.stable].itertuples():
            draws = profiles(c.role)
            z = draws.mean(0)
            jobs = [(z.mean(0), np.cov(z.T), len(z), c.k, [P["seed"], c.Index, i]) for i in range(CHUNKS)]
            null = np.concatenate(list(ex.map(null_chunk, jobs)))
            base = KMeans(c.k, n_init=10, random_state=0).fit_predict(z)
            J = []
            for d in draws[::5]:
                lab = KMeans(c.k, n_init=5, random_state=0).fit_predict(d)
                J.append([max(((base == a) & (lab == b)).sum() / ((base == a) | (lab == b)).sum() for b in range(c.k))
                          for a in range(c.k)])
            p = (1 + (null >= c.weakest_jaccard).sum()) / (1 + len(null))
            under_noise = float(np.mean(J, axis=0).min())
            rows.append(dict(role=c.role, k=c.k, sizes=str(np.bincount(base).tolist()), jaccard=c.weakest_jaccard, p_null=p, p_limit=limit,
                             jaccard_posterior_draws=under_noise,
                             publish=bool(p < limit and under_noise >= P["min_jaccard"])))
    r = pd.DataFrame(rows)
    r.round(4).to_csv(REPORTS / "phase2_archetypes_check.csv", index=False)
    print(r.round(4).to_string(index=False))
