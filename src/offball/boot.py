"""Mean over rows with an interval from resampling whole matches."""
import numpy as np


def match_mean(values, match_id, n_bootstrap: int, seed: int) -> dict:
    values, match_id = np.asarray(values, float), np.asarray(match_id)
    ok = ~np.isnan(values)
    ids, code = np.unique(match_id[ok], return_inverse=True)
    S, N = np.bincount(code, values[ok]), np.bincount(code)
    pick = np.random.default_rng(seed).integers(0, len(ids), (n_bootstrap, len(ids)))
    b = S[pick].sum(1) / N[pick].sum(1)
    lo, hi = np.quantile(b, [0.025, 0.975])
    return dict(n=int(N.sum()), mean=S.sum() / N.sum(), lo=lo, hi=hi, matches_positive=int((S > 0).sum()), matches=len(ids))
