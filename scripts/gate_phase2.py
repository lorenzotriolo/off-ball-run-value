"""Gate 2: find the same player's row in another role, using profiles that never saw player identity."""
import json

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from offball.paths import CONFIG, PROCESSED, REPORTS
from offball.profiles import METRICS

P = CONFIG["profiles"]
MIN_MATCHES_STRICT = 3
N_BIN_EDGES = [2, 4, 8]  # matches behind a row: 1, 2-3, 4-7, 8+


_TABLE: dict[int, np.ndarray] = {}


def distances(z: np.ndarray, norm: int) -> np.ndarray:
    return np.stack([np.linalg.norm(z - r, ord=norm, axis=1) for r in z])


def queries(s: pd.DataFrame, teammates_only: bool, min_n: int) -> list[tuple]:
    """(row, true row, candidate rows): candidates are every row of the true row's role."""
    out = []
    n = s[["n_phys", "n_event"]].min(axis=1).to_numpy()
    role, team, player = (s[c].to_numpy() for c in ("position_group", "team_id", "player_id"))
    for i in range(len(s)):
        for j in np.flatnonzero((player == player[i]) & (role != role[i])):
            ok = (role == role[j]) & (n >= min_n)
            if teammates_only:
                ok &= team == team[i]
            if n[i] >= min_n and ok[j] and ok.sum() >= 2:
                cand = np.flatnonzero(ok)
                out.append((i, j, cand))
    return out


def percentiles(D: np.ndarray, qs: list[tuple], target: np.ndarray | None = None) -> np.ndarray:
    """1 = true row is the closest candidate, 0 = the farthest, 0.5 = chance."""
    key = id(qs)
    if key not in _TABLE:  # percentile of every candidate for every query, computed once per case
        table = np.full((len(qs), len(D)), np.nan)
        for q, (i, _, cand) in enumerate(qs):
            table[q, cand] = 1 - (rankdata(D[i, cand]) - 1) / (len(cand) - 1)
        _TABLE.clear()
        _TABLE[key] = table
    t = np.array([j for _, j, _ in qs]) if target is None else target
    res = _TABLE[key][np.arange(len(qs)), t]
    assert not np.isnan(res).any(), "a permuted match fell outside the candidate set"
    return res


def evaluate(D, qs, players, rng) -> dict:
    _TABLE.clear()
    pc = percentiles(D, qs)
    who = np.array([players[i] for i, _, _ in qs])
    ids, code = np.unique(who, return_inverse=True)
    sums, cnt = np.bincount(code, pc), np.bincount(code)
    pick = rng.integers(0, len(ids), (P["n_bootstrap"], len(ids)))
    boot = sums[pick].sum(1) / cnt[pick].sum(1)
    # permutation: the true rows of one role are shuffled among the players queried for that role pair;
    # the second version also keeps the number of matches similar, because shrinkage depends on it
    pairs = np.array([f"{q[2][0]}-{len(q[2])}-{ROLE[q[0]]}" for q in qs])
    true = np.array([j for _, j, _ in qs])
    n_bin = np.digitize(N_MATCHES[true], N_BIN_EDGES)
    null = {}
    for name, key in (("role", pairs), ("role_n", np.char.add(pairs, n_bin.astype(str)))):
        groups = [g.to_numpy() for _, g in pd.Series(np.arange(len(qs))).groupby(key)]
        null[name] = np.empty(P["n_permutations"])
        for b in range(P["n_permutations"]):
            t = true.copy()
            for g in groups:
                t[g] = true[rng.permutation(g)]
            null[name][b] = percentiles(D, qs, t).mean()
    pval = {k: (1 + (v >= pc.mean()).sum()) / (1 + len(v)) for k, v in null.items()}
    rank = np.array([1 + (D[i, c] < D[i, j]).sum() for i, j, c in qs])
    chance10 = np.mean([min(1, 10 / len(c)) for _, _, c in qs])
    return dict(players=len(ids), queries=len(qs), percentile=pc.mean(), lo=np.quantile(boot, 0.025),
                hi=np.quantile(boot, 0.975), null_mean=null["role"].mean(), perm_p=pval["role"],
                null_n_mean=null["role_n"].mean(), perm_n_p=pval["role_n"],
                top10=(rank <= 10).mean(), chance_top10=chance10, mrr=(1 / rank).mean())


if __name__ == "__main__":
    s = pd.read_parquet(PROCESSED / "season_metrics.parquet")
    ROLE = s.position_group.to_numpy()
    N_MATCHES = s[["n_phys", "n_event"]].min(axis=1).to_numpy()
    eff = {m: np.load(PROCESSED / f"effects/anon_{m}.npz") for m in METRICS}
    own = np.column_stack([eff[m]["own"].mean(0) for m in METRICS])           # role and team removed
    own_team = own + np.column_stack([eff[m]["team"].mean(0) for m in METRICS])  # only role removed
    raw = s[METRICS] - s.groupby("position_group")[METRICS].transform("mean")
    raw = (raw / s.groupby("position_group")[METRICS].transform("std")).to_numpy()
    raw_team = raw - pd.DataFrame(raw).groupby(s.team_id.to_numpy()).transform("mean").to_numpy()
    cases = [
        ("PRIMARY shrunk, role+team removed", own, 1, False, 1),
        ("candidates = team-mates only", own, 1, True, 1),
        ("rows with >= 3 matches", own, 1, False, MIN_MATCHES_STRICT),
        ("shrunk, only role removed", own_team, 1, False, 1),
        ("raw z, role+team removed", raw_team, 1, False, 1),
        ("raw z, only role removed", raw, 1, False, 1),
        ("PRIMARY with Euclidean distance", own, 2, False, 1),
        ("physical metrics only", own[:, :5], 1, False, 1),
        ("movement metrics only", own[:, 5:12], 1, False, 1),
        ("passing metrics only", own[:, 12:], 1, False, 1),
    ]
    rows = []
    for name, z, norm, mates, min_n in cases:
        rng = np.random.default_rng(P["seed"])
        rows.append(dict(case=name) | evaluate(distances(z, norm), queries(s, mates, min_n), s.player_id.to_numpy(), rng))
    t = pd.DataFrame(rows)
    t.round(4).to_csv(REPORTS / "phase2_gate.csv", index=False)
    print(t.round(3).to_string(index=False))
    r = t.iloc[0]
    passed = bool(r.lo > 0.5 and r.perm_p < 0.05)
    (REPORTS / "phase2_gate.json").write_text(json.dumps(dict(percentile=r.percentile, lo=r.lo, perm_p=r.perm_p, passed=passed)))
    assert passed, "GATE 2 FAILED"
    print("GATE 2 PASSED")
