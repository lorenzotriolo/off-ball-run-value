"""Are there stable archetypes inside a role? Cluster-wise bootstrap Jaccard against a one-Gaussian null."""
import os

os.environ["OMP_NUM_THREADS"] = "1"
from concurrent.futures import ProcessPoolExecutor
from itertools import product

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

from offball.paths import CONFIG, PROCESSED, REPORTS
from offball.profiles import METRICS, ROLES

P = CONFIG["profiles"]


def weakest_jaccard(z: np.ndarray, k: int, reps: int, rng: np.random.Generator) -> float:
    """Mean over bootstraps of the best Jaccard match of each cluster; returns the weakest cluster."""
    seed = lambda: int(rng.integers(2**31))  # noqa: E731
    base = KMeans(k, n_init=10, random_state=seed()).fit_predict(z)
    J = np.zeros((reps, k))
    for b in range(reps):
        pick = np.unique(rng.integers(0, len(z), len(z)), return_counts=True)
        lab = KMeans(k, n_init=5, random_state=seed()).fit_predict(z[pick[0]], sample_weight=pick[1])
        ref = base[pick[0]]
        for c in range(k):
            inter = np.array([((ref == c) & (lab == q)).sum() for q in range(k)])
            union = np.array([((ref == c) | (lab == q)).sum() for q in range(k)])
            J[b, c] = (inter / union).max()
    return float(J.mean(0).min())


def one(job: tuple[int, int]) -> dict:
    r, k = job
    s = pd.read_parquet(PROCESSED / "season_metrics.parquet")
    own = np.column_stack([np.load(PROCESSED / f"effects/full_{m}.npz")["own"].mean(0) for m in METRICS])
    keep = (s[["n_phys", "n_event"]].min(axis=1) >= P["similarity_min_matches"]) & (s.position_group == ROLES[r])
    z = own[keep.to_numpy()]
    rng = np.random.default_rng([P["seed"], r, k])
    obs = weakest_jaccard(z, k, P["archetype_bootstrap"], rng)
    cov = np.cov(z.T)
    null = [weakest_jaccard(rng.multivariate_normal(z.mean(0), cov, len(z)), k, 20, rng)
            for _ in range(P["archetype_null"])]
    q = float(np.quantile(null, 0.95))
    return dict(role=ROLES[r], k=k, players=len(z), weakest_jaccard=obs, null_median=np.median(null), null_q95=q,
                stable=obs >= P["min_jaccard"] and obs > q)


if __name__ == "__main__":
    jobs = list(product(range(len(ROLES)), P["archetype_k"]))
    with ProcessPoolExecutor(6) as ex:
        t = pd.DataFrame(ex.map(one, jobs))
    t.round(3).to_csv(REPORTS / "phase2_archetypes.csv", index=False)
    print(t.round(2).to_string(index=False))
    print("stable solutions:", int(t.stable.sum()), "of", len(t))
