"""The 15 profile metrics, once from the season CSVs and once per match from our own data layer."""
import json

import numpy as np
import pandas as pd

from offball.paths import CONFIG, PROCESSED, RAW, match_ids

KEY = ["player_id", "team_id", "position_group"]
ROLES = ["Central Defender", "Full Back", "Midfield", "Wide Attacker", "Center Forward"]
RUN_GROUPS = {  # metric: (event subtypes, season CSV prefixes)
    "run_behind": (["behind"], ["behindrun"]),
    "run_ahead": (["run_ahead_of_the_ball"], ["aheadoftheballrun"]),
    "run_short": (["coming_short", "dropping_off"], ["comingshortrun", "droppingoffrun"]),
    "run_support": (["support"], ["supportrun"]),
    "run_cross": (["cross_receiver"], ["crossreceiverrun"]),
    "run_wide": (["overlap", "pulling_wide"], ["overlaprun", "pullingwiderun"]),
    "run_half": (["underlap", "pulling_half_space"], ["underlaprun", "pullinghalfspacerun"]),
}
PHYSICAL = ["mpm_tip", "mpm_otip", "hsr_tip", "hsr_otip", "sprint"]
PASSING = ["pass_attempted", "pass_linebreak", "pass_distance"]
METRICS = [*PHYSICAL, *RUN_GROUPS, *PASSING]


def season_table() -> pd.DataFrame:
    """One row per player x team x role, with n_phys and n_event matches behind the means."""
    def load(kind: str) -> pd.DataFrame:
        return pd.read_csv(RAW / f"aggregates/aus1league_{kind}aggregates_20242025.csv")

    d = load("physical").merge(load("obr"), on=KEY, suffixes=("", "_o"), validate="1:1")
    d = d.merge(load("passing"), on=KEY, suffixes=("", "_q"), validate="1:1")
    out = d[[*KEY, "player_short_name", "team_name"]].copy()
    out["n_phys"], out["n_event"] = d.count_match, d.performance_included_count
    out["mpm_tip"], out["mpm_otip"] = d.total_metersperminute_full_tip, d.total_metersperminute_full_otip
    out["hsr_tip"] = d.hsr_distance_full_tip / d.minutes_full_tip * 30
    out["hsr_otip"] = d.hsr_distance_full_otip / d.minutes_full_otip * 30
    out["sprint"] = d.sprint_distance_full_all / d.minutes_full_all * 90
    for name, (_, prefixes) in RUN_GROUPS.items():
        out[name] = sum(d[f"{p}_count_p30tip"] for p in prefixes)
    out["pass_attempted"] = d.pass_count_attempted_p30tip
    out["pass_linebreak"] = d.pass_count_linebreak_attempted_p30tip
    out["pass_distance"] = d.pass_avgdistance
    # every performance failed SkillCorner's quality check: no event metrics exist for these rows
    no_events = out.n_event == 0
    assert no_events.sum() == 2 and out.loc[no_events, "run_behind"].isna().all()
    out = out[~no_events]
    assert out[METRICS].notna().all().all() and set(out.position_group) == set(ROLES)
    return out.reset_index(drop=True)


def match_table(min_minutes: float) -> pd.DataFrame:
    """The same metrics for every outfield appearance longer than min_minutes in the 20 matches."""
    fps = CONFIG["tracking"]["fps"]
    hsr, sprint = (CONFIG["thresholds_kmh"][k] / 3.6 for k in ("hsr", "sprint"))
    out = []
    for m in match_ids():
        players = json.loads((RAW / f"matches/{m}/{m}_match.json").read_text(encoding="utf8"))["players"]
        base = pd.DataFrame([dict(match_id=m, player_id=a["id"], team_id=a["team_id"],
                                  position_group=a["player_role"]["position_group"],
                                  minutes=a["playing_time"]["total"]["minutes_played"],
                                  min_tip=a["playing_time"]["total"]["minutes_tip"],
                                  min_otip=a["playing_time"]["total"]["minutes_otip"])
                             for a in players if a["playing_time"]["total"] is not None])
        base = base[(base.minutes > min_minutes) & base.position_group.isin(ROLES)].set_index("player_id")
        t = pd.read_parquet(PROCESSED / f"tracking/{m}.parquet",
                            columns=["frame", "player_id", "attack_sign", "speed"]).dropna()
        group = pd.read_parquet(PROCESSED / f"frames/{m}.parquet").set_index("frame").possession_group
        own = t.frame.map(group.map({"home team": 1, "away team": -1})) * t.attack_sign  # 1 = in possession
        t["metres"], t["band"] = t.speed / fps, np.where(t.speed >= sprint, 2, np.where(t.speed >= hsr, 1, 0))
        by = lambda mask: t[mask].groupby("player_id").metres  # noqa: E731
        base["mpm_tip"] = by(own == 1).mean() * fps * 60
        base["mpm_otip"] = by(own == -1).mean() * fps * 60
        base["hsr_tip"] = by((own == 1) & (t.band == 1)).sum() / base.min_tip * 30
        base["hsr_otip"] = by((own == -1) & (t.band == 1)).sum() / base.min_otip * 30
        base["sprint"] = by(t.band == 2).sum() / base.minutes * 90
        e = pd.read_csv(RAW / f"matches/{m}/{m}_dynamic_events.csv", low_memory=False,
                        usecols=["event_type", "event_subtype", "player_id", "end_type", "pass_distance",
                                 "furthest_line_break"])
        runs = e[e.event_type == "off_ball_run"]
        for name, (subtypes, _) in RUN_GROUPS.items():
            base[name] = runs[runs.event_subtype.isin(subtypes)].groupby("player_id").size() / base.min_tip * 30
        passes = e[(e.event_type == "player_possession") & (e.end_type == "pass")]
        base["pass_attempted"] = passes.groupby("player_id").size() / base.min_tip * 30
        base["pass_linebreak"] = (passes[passes.furthest_line_break.notna()].groupby("player_id").size()
                                  / base.min_tip * 30)
        base["pass_distance"] = passes.groupby("player_id").pass_distance.mean()
        zero = [c for c in METRICS if c not in ("mpm_tip", "mpm_otip", "pass_distance")]
        base[zero] = base[zero].fillna(0.0)  # no such event or band in the match is a true zero
        out.append(base.reset_index())
    d = pd.concat(out, ignore_index=True)
    assert not d.duplicated(["match_id", "player_id"]).any()
    return d
