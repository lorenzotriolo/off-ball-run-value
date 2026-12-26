"""Team profiles and their link with points. Plan: PLAN.md, Phase 7."""
import numpy as np
import pandas as pd

from offball.paths import REPORTS
from offball.teams import league_table, match_cv, ratios, role_adjusted, season_totals

if __name__ == "__main__":
    s = season_totals()
    team = s.drop(columns="role").groupby("team_name").sum()
    v, adj, cv = ratios(team), role_adjusted(s), match_cv()
    matches = team.min_all / 900
    rows = []
    for m in v:
        half = 1.96 * cv[m] * v[m].mean() / np.sqrt(matches)
        rank = lambda x, t: 1 + int((v[m].drop(t) > x).sum())  # noqa: E731, B023
        for t in v.index:
            rows.append(dict(team_name=t, metric=m, value=v.loc[t, m], lo=v.loc[t, m] - half[t], hi=v.loc[t, m] + half[t], rank=rank(v.loc[t, m], t),
                             rank_best=rank(v.loc[t, m] + half[t], t), rank_worst=rank(v.loc[t, m] - half[t], t), role_adjusted=adj.loc[t, m], matches=matches[t]))
    d = pd.DataFrame(rows)
    d.round(4).to_csv(REPORTS / "phase7_teams.csv", index=False)

    checks = pd.DataFrame(dict(cv=cv, league_mean=v.mean(), between_cv=v.std() / v.mean(),
                               spearman_role_adjusted=[v[m].corr(adj[m], method="spearman") for m in v]))
    checks.index.name = "metric"
    checks.round(4).to_csv(REPORTS / "phase7_team_checks.csv")

    points = league_table().set_index("team_name").points
    out = []
    for m, study, theirs in (("sprint", "Allen et al. 2026", 0.25), ("behind", "Allen et al. 2026b", 0.364), ("possession", "Allen et al. 2026", 0.74)):
        r = np.corrcoef(v[m], points[v.index])[0, 1]
        lo, hi = np.tanh(np.arctanh(r) + np.array([-1.96, 1.96]) / np.sqrt(len(v) - 3))
        out.append(dict(metric=m, teams=len(v), r=r, lo=lo, hi=hi, study=study, their_r=theirs, contains_theirs=lo <= theirs <= hi, contains_zero=lo <= 0 <= hi))
    pd.DataFrame(out).round(4).to_csv(REPORTS / "phase7_points.csv", index=False)
    print(checks.round(3).to_string()); print(pd.DataFrame(out).round(2).to_string(index=False)); print(matches.round(1).to_dict())
