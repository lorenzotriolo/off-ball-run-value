"""Team profiles from the season files. Definitions: PLAN.md, Phase 7."""
import numpy as np
import pandas as pd

from offball.paths import PROCESSED, RAW, ROOT

AGG = RAW / "aggregates"
RUNS = {"behind": "behindrun", "run_ahead_of_the_ball": "aheadoftheballrun", "cross_receiver": "crossreceiverrun", "overlap": "overlaprun",
        "underlap": "underlaprun", "support": "supportrun", "pulling_wide": "pullingwiderun", "pulling_half_space": "pullinghalfspacerun",
        "coming_short": "comingshortrun", "dropping_off": "droppingoffrun"}
PLAYERS = 10  # outfield players per team: turns a rate per player into a rate per team
# metric: (numerator, denominator, multiplier). Every value is a ratio of two totals.
RATIOS = {
    "total": ("total_m", "min_all", 90), "hsr": ("hsr_m", "min_all", 90), "sprint": ("sprint_m", "min_all", 90),
    "accel": ("accel_n", "min_all", 90), "decel": ("decel_n", "min_all", 90),
    "tip": ("tip_m", "min_tip", 1), "hi_tip": ("hi_tip_m", "min_tip", 30), "otip": ("otip_m", "min_otip", 1), "hi_otip": ("hi_otip_m", "min_otip", 30),
    "possession": ("min_tip", "min_play", 100), "sprint_tip": ("sprint_tip_m", "sprint_play_m", 100),
    "runs": ("run_all", "run_min", 30 * PLAYERS), "targeted": ("run_targeted", "run_all", 100),
    **{k: (f"run_{k}", "run_min", 30 * PLAYERS) for k in RUNS},
}


def league_table() -> pd.DataFrame:
    t = pd.read_csv(ROOT / "reference/league_table_2024_25.csv")
    assert len(t) == 13 and (3 * t.won + t.drawn == t.points).all() and t.goals_for.sum() == t.goals_against.sum()
    return t


def season_totals() -> pd.DataFrame:
    """One line per team and position with season totals (per-match mean x number of matches)."""
    p = pd.read_csv(AGG / "aus1league_physicalaggregates_20242025.csv")
    n = p.count_match
    phys = pd.DataFrame(dict(
        team_name=p.team_name, role=p.position_group, min_all=n * p.minutes_full_all, min_tip=n * p.minutes_full_tip, min_otip=n * p.minutes_full_otip,
        min_play=n * (p.minutes_full_tip + p.minutes_full_otip), total_m=n * p.total_distance_full_all, hsr_m=n * p.hsr_distance_full_all,
        sprint_m=n * p.sprint_distance_full_all, accel_n=n * p.highaccel_count_full_all, decel_n=n * p.highdecel_count_full_all,
        tip_m=n * p.total_metersperminute_full_tip * p.minutes_full_tip, otip_m=n * p.total_metersperminute_full_otip * p.minutes_full_otip,
        hi_tip_m=n * p.hi_distance_full_tip, hi_otip_m=n * p.hi_distance_full_otip, sprint_tip_m=n * p.sprint_distance_full_tip,
        sprint_play_m=n * (p.sprint_distance_full_tip + p.sprint_distance_full_otip)))
    o = pd.read_csv(AGG / "aus1league_obraggregates_20242025.csv").query("position_group != 'Goalkeeper' and performance_included_count > 0")
    w = o.performance_included_count * o.minutes_tip
    runs = pd.DataFrame(dict(team_name=o.team_name, role=o.position_group, run_min=w, run_all=w * o.offballrun_count_p30tip / 30,
                             run_targeted=w * o.offballrun_count_targeted_p30tip / 30, **{f"run_{k}": w * o[f"{c}_count_p30tip"] / 30 for k, c in RUNS.items()}))
    assert phys.notna().all().all() and runs.notna().all().all()
    key = ["team_name", "role"]
    return phys.groupby(key).sum().join(runs.groupby(key).sum(), how="outer", validate="1:1").reset_index()


def match_totals() -> pd.DataFrame:
    """The same totals for each team in each of the 20 matches, from tracking and events (appearances above 60 minutes)."""
    a = pd.read_parquet(PROCESSED / "appearance_physical.parquet").merge(
        pd.read_parquet(PROCESSED / "match_metrics.parquet")[["player_id", "match_id", "team_id", "minutes", "min_tip", "min_otip"]],
        on=["player_id", "match_id"], validate="1:1")
    d = pd.read_parquet(PROCESSED / "run_cost.parquet")[["match_id", "player_id", "event_subtype", "targeted"]]
    d = d.merge(a[["match_id", "player_id", "team_id"]], on=["match_id", "player_id"], validate="m:1")
    f = pd.read_parquet(PROCESSED / "sprint_frames.parquet", columns=["match_id", "sprint", "metres", "possession"])
    key = ["match_id", "team_id"]
    out = pd.DataFrame(dict(match_id=a.match_id, team_id=a.team_id, min_all=a.minutes, min_tip=a.min_tip, min_otip=a.min_otip, min_play=a.min_tip + a.min_otip,
                            total_m=a.total * a.minutes, hsr_m=a.hsr, sprint_m=a.sprint, accel_n=a.accel, decel_n=a.decel, tip_m=a.tip * a.min_tip,
                            otip_m=a.otip * a.min_otip, hi_tip_m=a.hi_tip * a.min_tip, hi_otip_m=a.hi_otip * a.min_otip, run_min=a.min_tip)).groupby(key).sum()
    out["run_all"] = d.groupby(key).size()
    out["run_targeted"] = d.groupby(key).targeted.sum().astype(float)
    for k in RUNS:
        out[f"run_{k}"] = d[d.event_subtype == k].groupby(key).size()
    side = pd.read_parquet(PROCESSED / "players.parquet")[["match_id", "team_id", "is_home"]].drop_duplicates()
    f["is_home"] = f.sprint.map(sprint_side(f.sprint.unique()))
    f = f.merge(side, on=["match_id", "is_home"], validate="m:1")
    out["sprint_tip_m"] = f[f.possession == "own team"].groupby(key).metres.sum()
    out["sprint_play_m"] = f[f.possession != "nobody"].groupby(key).metres.sum()
    assert len(out) == 40
    return out.fillna(0).reset_index()


def sprint_side(names) -> dict:
    """'<match>-<index of player in the sorted ids>-<frame>' -> does the sprinter play at home?"""
    p = pd.read_parquet(PROCESSED / "players.parquet")
    ids = {}
    out = {}
    for s in names:
        m, i, _ = map(int, s.split("-"))
        if m not in ids:
            seen = np.sort(pd.read_parquet(PROCESSED / f"tracking/{m}.parquet", columns=["player_id"]).player_id.unique())
            ids[m] = p[p.match_id == m].set_index("player_id").is_home.reindex(seen).to_numpy()
        out[s] = bool(ids[m][i])
    return out


def ratios(t: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({m: k * t[a] / t[b] for m, (a, b, k) in RATIOS.items()}, index=t.index)


def match_cv() -> pd.Series:
    """Match-to-match variation of a team around its own mean, as a share of the league mean."""
    t = match_totals()
    r = ratios(t)
    dev = r - r.groupby(t.team_id).transform("mean")
    df = len(t) - t.team_id.nunique()
    n = t.groupby("team_id").match_id.transform("size")
    assert (n > 1).sum() - t.team_id[n > 1].nunique() == df  # a team seen once adds a zero and no degree of freedom
    return np.sqrt((dev ** 2).sum() / df) / r.mean()


def role_adjusted(s: pd.DataFrame) -> pd.DataFrame:
    """Team value / the value expected if each position had produced the league average of that position."""
    league = s.drop(columns="team_name").groupby("role").sum()
    out = {}
    for m, (a, b, _) in RATIOS.items():
        expected = s[b] * s.role.map(league[a] / league[b])
        out[m] = s.groupby("team_name")[a].sum() / expected.groupby(s.team_name).sum()
    return pd.DataFrame(out)
