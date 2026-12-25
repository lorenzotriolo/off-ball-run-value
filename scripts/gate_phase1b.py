"""Gate 1b: m/min rebuilt from 20 matches vs the SkillCorner season aggregate."""
import json

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from offball.paths import CONFIG, PROCESSED, RAW, REPORTS, match_ids

G, FPS = CONFIG["gate_b"], CONFIG["tracking"]["fps"]
KMH = 3.6
HSR_MS, SPRINT_MS = (CONFIG["thresholds_kmh"][k] / KMH for k in ("hsr", "sprint"))


def appearances() -> pd.DataFrame:
    """One row per player and match: metres and minutes, observed and gap-bridged."""
    out = []
    for m in match_ids():
        t = pd.read_parquet(PROCESSED / f"tracking/{m}.parquet",
                            columns=["frame", "period", "player_id", "team_id", "attack_sign", "x", "y", "speed"])
        poss = pd.read_parquet(PROCESSED / f"frames/{m}.parquet", columns=["frame", "possession_group"])
        own = t.frame.map(poss.set_index("frame").possession_group).map({"home team": 1, "away team": -1})
        t = t.sort_values(["player_id", "period", "frame"], ignore_index=False)
        own = own.loc[t.index]
        same = (t.player_id.diff() == 0) & (t.period.diff() == 0)
        t["bridged_m"] = np.hypot(t.x.diff(), t.y.diff()).where(same, 0.0)
        t["metres"] = t.speed / FPS
        t["minute"] = t.speed.notna() / (FPS * 60)
        for name, mask in (("tip", own == t.attack_sign), ("otip", own == -t.attack_sign),
                           ("hsr", (t.speed >= HSR_MS) & (t.speed < SPRINT_MS)), ("sprint", t.speed >= SPRINT_MS)):
            t[f"m_{name}"], t[f"min_{name}"] = t.metres.where(mask, 0.0), t.minute.where(mask, 0.0)
        cols = [c for c in t if c.startswith(("m_", "min_"))] + ["metres", "minute", "bridged_m"]
        out.append(t.groupby(["player_id", "team_id"])[cols].sum().reset_index().assign(match_id=m))
    return pd.concat(out, ignore_index=True)


def aggregate() -> pd.DataFrame:
    """Season m/min per player and team; positions combined with weights matches x minutes."""
    p = pd.read_csv(RAW / "aggregates/aus1league_physicalaggregates_20242025.csv")
    s = pd.DataFrame(dict(player_id=p.player_id, team_id=p.team_id))
    for phase in ("all", "tip", "otip"):
        s[f"d_{phase}"] = p[f"total_distance_full_{phase}"] * p.count_match
        s[f"t_{phase}"] = p[f"minutes_full_{phase}"] * p.count_match
    for band in ("hsr", "sprint"):
        s[f"d_{band}"] = p[f"{band}_distance_full_all"] * p.count_match
    g = s.groupby(["player_id", "team_id"]).sum()
    return pd.DataFrame(dict(all=g.d_all / g.t_all, tip=g.d_tip / g.t_tip, otip=g.d_otip / g.t_otip,
                             hsr=g.d_hsr / g.t_all, sprint=g.d_sprint / g.t_all))


def rates(a: pd.DataFrame) -> pd.DataFrame:
    s = a.groupby(["player_id", "team_id"]).sum(numeric_only=True)
    return pd.DataFrame(dict(all=s.metres / s.minute, bridged=s.bridged_m / s.minutes, tip=s.m_tip / s.min_tip,
                             otip=s.m_otip / s.min_otip, 
                             # high-speed metres happen in observed play: per minute PLAYED, like the aggregate
                             hsr=s.m_hsr / s.minutes, sprint=s.m_sprint / s.minutes))


def main() -> None:
    players = pd.read_parquet(PROCESSED / "players.parquet")
    keepers = set(players.loc[players.role == "Goalkeeper", "player_id"])
    total = players.groupby("player_id").minutes.sum()
    eligible = set(total[total >= G["min_total_minutes"]].index) - keepers
    a = appearances().merge(players[["match_id", "player_id", "minutes"]], on=["match_id", "player_id"], validate="1:1")
    a = a[a.player_id.isin(eligible) & (a.minutes > G["min_match_minutes"])]
    season = aggregate()
    ours = rates(a)
    both = ours.index.intersection(season.index)
    print(f"eligible {len(eligible)}, with season row {len(both)}, matches used per player "
          f"{a.groupby('player_id').size().median():.0f} (median)")

    rng = np.random.default_rng(G["seed"])
    by_match = {m: g for m, g in a.groupby("match_id")}
    ids = list(by_match)
    pick = rng.integers(0, len(both), (G["n_bootstrap"], len(both)))
    match_boot = []  # resampled matches: players who drop out of a resample are skipped
    for _ in range(G["n_bootstrap"] // 4):
        r = rates(pd.concat([by_match[i] for i in rng.choice(ids, len(ids))]))
        match_boot.append(r.loc[r.index.intersection(both)])
    rows = []
    for ours_col, season_col in (("all", "all"), ("bridged", "all"), ("tip", "tip"), ("otip", "otip"),
                                 ("hsr", "hsr"), ("sprint", "sprint")):
        x, y = ours.loc[both, ours_col].to_numpy(), season.loc[both, season_col].to_numpy()
        boot_p = [spearmanr(x[i], y[i]).statistic for i in pick]
        boot_m = [spearmanr(r[ours_col], season.loc[r.index, season_col]).statistic for r in match_boot]
        rows.append(dict(ours=ours_col, season=season_col, n=len(both), spearman=spearmanr(x, y).statistic,
                         player_lo=np.quantile(boot_p, 0.025), player_hi=np.quantile(boot_p, 0.975),
                         match_lo=np.quantile(boot_m, 0.025), match_hi=np.quantile(boot_m, 0.975),
                         mean_ours=x.mean(), mean_season=y.mean(), bias=(x - y).mean(),
                         bias_pct=100 * (x - y).mean() / y.mean(), sd_diff=(x - y).std(ddof=1)))
    t = pd.DataFrame(rows)
    t.round(3).to_csv(REPORTS / "phase1_gate_b.csv", index=False)
    print(t.round(2).to_string(index=False))
    rho = float(t.spearman[0])
    passed = rho >= G["min_spearman"]
    (REPORTS / "phase1_gate_b.json").write_text(json.dumps(dict(primary_spearman=rho, passed=bool(passed))))
    assert passed, f"GATE 1b FAILED: Spearman {rho:.3f} < {G['min_spearman']}"
    print(f"GATE 1b PASSED: Spearman {rho:.3f}")


if __name__ == "__main__":
    main()
