"""Player similarity with uncertainty: P(B is among the k most similar to A), same role, team removed."""
import numpy as np
import pandas as pd

from offball.paths import CONFIG, PROCESSED, REPORTS
from offball.profiles import METRICS, ROLES

P = CONFIG["profiles"]

if __name__ == "__main__":
    s = pd.read_parquet(PROCESSED / "season_metrics.parquet")
    own = np.stack([np.load(PROCESSED / f"effects/full_{m}.npz")["own"] for m in METRICS], axis=2)  # draw, row, metric
    enough = (s[["n_phys", "n_event"]].min(axis=1) >= P["similarity_min_matches"]).to_numpy()
    pairs, summary = [], []
    for role in ROLES:
        idx = np.flatnonzero(enough & (s.position_group == role).to_numpy())
        z, n, k = own[:, idx], len(idx), P["top_k"]
        prob = np.zeros((n, n))
        for draw in z:
            D = np.abs(draw[:, None] - draw[None]).sum(2)
            np.fill_diagonal(D, np.inf)
            top = np.argpartition(D, k, axis=1)[:, :k]
            np.add.at(prob, (np.arange(n)[:, None], top), 1 / len(z))
        assert np.allclose(prob.sum(1), k)
        best = np.sort(prob, axis=1)[:, ::-1]
        summary.append(dict(role=role, players=n, chance=k / (n - 1), median_best_match=np.median(best[:, 0]),
                            share_with_one_above_80=(best[:, 0] > 0.8).mean(),
                            mean_partners_above_80=(prob > 0.8).sum(1).mean()))
        for a in range(n):
            for b in np.argsort(-prob[a])[:k]:
                pairs.append((role, s.player_short_name[idx[a]], s.team_name[idx[a]], s.player_short_name[idx[b]],
                              s.team_name[idx[b]], round(prob[a, b], 3)))
    pd.DataFrame(pairs, columns=["role", "player", "team", "similar_player", "similar_team", "p_top10"]).to_csv(
        REPORTS / "phase2_similarity.csv", index=False)
    t = pd.DataFrame(summary)
    t.round(3).to_csv(REPORTS / "phase2_similarity_summary.csv", index=False)
    print(t.round(2).to_string(index=False))
