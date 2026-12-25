"""Between-match variance per metric and role from the 20 matches, with validity and split-half checks."""
import numpy as np
import pandas as pd

from offball.paths import CONFIG, PROCESSED, REPORTS
from offball.profiles import KEY, METRICS, ROLES, match_table, season_table

P = CONFIG["profiles"]


def split_half(d: pd.DataFrame, metric: str, rng: np.random.Generator, reps: int) -> float:
    """Correlation between random halves of a player's matches, role mean removed, stepped up to full length."""
    y = d[metric] - d.groupby("position_group")[metric].transform("mean")
    groups = [y[i].to_numpy() for i in d.groupby(KEY).groups.values() if len(i) >= 4]
    rs = []
    for _ in range(reps):
        halves = []
        for g in groups:
            g = rng.permutation(g)
            halves.append((g[: len(g) // 2].mean(), g[len(g) // 2:].mean()))
        rs.append(np.corrcoef(np.array(halves).T)[0, 1])
    r = float(np.mean(rs))
    return 2 * r / (1 + r)


if __name__ == "__main__":
    m = match_table(P["min_match_minutes"])
    s = season_table()
    m.to_parquet(PROCESSED / "match_metrics.parquet", index=False)
    s.to_parquet(PROCESSED / "season_metrics.parquet", index=False)
    rng = np.random.default_rng(P["seed"])

    # validity: our per-match numbers averaged vs the season aggregate, rows with >= 3 of our matches
    g = m.groupby(KEY)
    ours = g[METRICS].mean()[g.size() >= 3]
    j = ours.join(s.set_index(KEY)[METRICS], rsuffix="_s", how="inner")
    n4 = int((g.size() >= 4).sum())
    rows, var = [], []
    for c in METRICS:
        res = m[c] - g[c].transform("mean")
        for role in ROLES:
            k = m.position_group == role
            df = int(k.sum() - m[k].groupby(KEY).ngroups)
            sd = float(np.sqrt((res[k] ** 2).sum() / df))
            var.append(dict(metric=c, role=role, sd=sd, df=df, cv=sd / m.loc[k, c].mean()))
        rows.append(dict(metric=c, validity_spearman=j[c].corr(j[f"{c}_s"], method="spearman"),
                         ratio=j[c].mean() / j[f"{c}_s"].mean(), split_half=split_half(m, c, rng, 200)))
    v, t = pd.DataFrame(var), pd.DataFrame(rows)
    t["kept"] = t.validity_spearman >= P["min_validity_spearman"]
    v.round(4).to_csv(REPORTS / "phase2_match_sd.csv", index=False)
    t.round(3).to_csv(REPORTS / "phase2_validity.csv", index=False)
    print(f"appearances {len(m)}, rows with >=3 matches {len(j)}, with >=4 {n4}")
    print(t.round(2).to_string(index=False))
    print(v.pivot(index="metric", columns="role", values="cv").loc[["hsr_tip", "hsr_otip", "sprint"], ROLES].round(2).to_string())
    print("df by role:", v[v.metric == "sprint"].set_index("role").df.to_dict())
    # Gregson-style: player CV of whole-match distance, players with >= 3 matches
    tot = m.assign(hsr_all=(m.hsr_tip * m.min_tip + m.hsr_otip * m.min_otip) / 30 / m.minutes * 90)
    big = tot.groupby(KEY).filter(lambda x: len(x) >= 3).groupby(KEY)
    for c, ref in (("hsr_all", 16.2), ("sprint", 30.8)):
        cv = (big[c].std(ddof=1) / big[c].mean()).dropna()
        print(f"mean player CV {c}: {100 * cv.mean():.1f}% (n={len(cv)}); Gregson 2010: {ref}%")
