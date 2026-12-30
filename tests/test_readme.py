"""The numbers quoted in README.md are the ones in reports/."""
import json
import re

import pandas as pd

from offball.paths import REPORTS, ROOT

TEXT = (ROOT / "README.md").read_text(encoding="utf8")


def read(name, **query):
    d = pd.read_csv(REPORTS / f"{name}.csv")
    for k, v in query.items():
        d = d[d[k] == v]
    assert len(d), (name, query)
    return d


def ci(r, d):
    return f"({r.lo:.{d}f} to {r.hi:.{d}f})"


def test_cost_table():
    for r in read("phase3_run_cost").itertuples():
        assert f"| {r.runs:,} | **{r.hi_metres:.1f}** | {r.hi_metres_lo:.1f} to {r.hi_metres_hi:.1f} | {r.hi_metres_full:.1f} ({r.hi_metres_full_lo:.1f} to {r.hi_metres_full_hi:.1f}) |" in TEXT, r.event_subtype
    s = pd.read_csv(REPORTS / "phase3_unserved_hi_share.csv", index_col=0)
    t = s.loc["targeted"]
    assert f"{t.share_not:.0%} (95% interval {100 * t.lo:.0f} to {t.hi:.0%})" in TEXT
    assert f"slows down, the share is {t.share_not_full:.0%}" in TEXT and f"adds {t.added_metres:.0%} to the total" in TEXT
    assert f"for {t.added_with_own_ball:.0%} of that extra distance" in TEXT
    assert f"{s.share_not['received']:.0%} in runs that did not *receive*" in TEXT


def test_models():
    g = read("phase3_ghost_gate", rows_used="detected", h_s=2.0).set_index("model")
    assert f"{g.error_m['constant velocity']:.2f} m, constant velocity | **{g.error_m['ghost']:.2f} m** | {g.vs_cv['ghost']:.2f} {ci(g.loc['ghost'], 2)} | {g.matches_better['ghost']} of 20" in TEXT
    p = read("phase3_pitch_control", subset="all").set_index("model")
    assert f"{p.log_loss['distance']:.3f}, distance | **{p.log_loss['control']:.3f}** | {p.diff_vs_distance['control']:.3f} {ci(p.loc['control'], 3)} | {p.matches_better['control']} of 20" in TEXT
    x = read("phase3_pitch_control", subset="xPass available").set_index("model").log_loss
    assert f"({x['xPass (SkillCorner)']:.3f} against {x['control']:.3f})" in TEXT


def test_value_and_placebos():
    v = read("phase3b_value", case="not targeted (main)", measure="effect_B").set_index("contrast")
    a, b, raw = v.loc["paired"], v.loc["all runs - P3"], v.loc["raw"]
    assert f"{int(a.n)} unserved runs" in TEXT and f"**{a['mean']:+.3f} points {ci(a, 3)}**" in TEXT
    assert f"all {int(b.n):,} usable unserved runs gives {b['mean']:+.3f} {ci(b, 3)}" in TEXT
    assert f"between {raw['mean']:.3f} and {b['mean']:+.3f}" in TEXT
    p = read("phase3b_placebo", half="all", measure="effect_B")
    for r in p.itertuples():
        assert f"{r.mean:.3f} {ci(r, 3)}" in TEXT, r.kind
    m = read("phase3b_map", by="event_subtype").set_index("group")
    assert f"{m['mean']['dropping_off']:.2f} {ci(m.loc['dropping_off'], 2)}" in TEXT
    assert f"{m['mean']['cross_receiver']:+.2f} {ci(m.loc['cross_receiver'], 2)}" in TEXT


def test_cause_share():
    c = pd.read_csv(REPORTS / "phase5_placebo_cause.csv").set_index("row")["mean"]
    assert 0.3 < c["C1 redraw"] / c["P3"] < 0.45 and 0.35 < c["C2 redraw"] / c["P3"] < 0.45  # "about 40%"


def test_positive_control():
    k = read("phase5_positive_control", design="paired").set_index(["shift", "metres"])
    follow, everyone, out = k.loc[("follow", 2.0)], k.loc[("follow, all", 1.0)], k.loc[("pulled out", 2.0)]
    assert f"must reach {follow.needed:.3f} points" in TEXT
    assert f"2 m | {follow.response:+.3f} | no, it takes {follow.metres_at_80_power:.1f} m" in TEXT and not follow.detectable
    assert f"1 m | {everyone.response:+.3f} | yes, from {everyone.metres_at_80_power:.1f} m" in TEXT and everyone.detectable
    assert f"away from goal | {out.response:.3f} |" in TEXT
    assert 0.45 < everyone.metres_at_upper_bound < 0.55  # "about half a metre"
    assert f"disappears | {k.response['removed'].iloc[0]:+.3f} |" in TEXT
    own = read("phase5_danger_profile", zone="own half").share_of_weight.iloc[0]
    assert f"{own:.0%} of them lie in the attacking team's own half" in TEXT
    t = pd.read_csv(REPORTS / "phase3_unserved_hi_share.csv", index_col=0).loc["targeted"]
    assert f"those are {t.share_of_runs:.0%} of the runs" in TEXT and f"{t.hi_metres_if_yes:.1f} m against {t.hi_metres_if_not:.1f} m" in TEXT


def test_second_measure():
    g = read("phase5c_gate", weights="G1", test="pulled out", metres=2.0).iloc[0]
    assert f"reached {g.value:.3f} where {g.needed:.3f} was needed" in TEXT and not g.ok


def test_sprints():
    c = read("phase6_sprint_context", sample="all").set_index(["breakdown", "group"])
    share = c.share
    t = c.loc[("phase, own team", "transition")]
    assert f"{share['possession', 'opponents']:.0%} of sprint metres come while the opponents have it" in TEXT
    assert f"centre forwards cover {share['own team in possession, by role', 'Center Forward']:.0%}" in TEXT
    assert f"centre backs {share['own team in possession, by role', 'Central Defender']:.0%}" in TEXT
    assert f"{share['phase, time', 'transition']:.0%} of possession time and {t.share:.0%} of sprint metres ({100 * t.lo:.0f} to {t.hi:.0%})" in TEXT
    assert f"{share['served', 'not targeted']:.0%} of the sprint metres in logged runs get no pass" in TEXT
    b = read("phase6_run_types", type="behind").iloc[0]
    assert f"aimed at {b.targeted:.0%} of them and {b.received:.0%} receive it" in TEXT
    m = read("phase6_mirror", sample="all").iloc[0]
    assert f"In {m.nearest:.0%} of sprints" in TEXT and f"happens in {m.control:.0%} of cases, and next to one who is not running in {m.control_slow:.0%}" in TEXT and m.lo > 0


def test_defender_shift():
    d = read("phase8_defender_shift", group="not targeted", contrast="paired").set_index("measure")
    goal, runner = d.loc["towards_goal"], d.loc["towards_runner"]
    assert f"own goal | **{goal['mean']:+.2f}** {ci(goal, 2)} |" in TEXT and f"the runner | {runner['mean']:+.2f} {ci(runner, 2)} |" in TEXT
    assert goal.matches_positive == 20 and f"drop {goal['mean']:.2f} m more than expected" in TEXT and runner["mean"] < 0.5
    t = read("phase8_defender_shift", measure="towards_goal", contrast="all runs - P3, 99.5%").set_index("group")["mean"]
    assert f"drop {t['behind']:.2f} m more on runs in behind and step up {-t['coming_short']:.2f} m" in TEXT


def test_app_clips_can_be_read_by_the_figures():
    clips = re.search(r"CLIPS=(\[.*?\]);", (ROOT / "app/index.html").read_text(encoding="utf8"))
    assert len(json.loads(clips[1])) == 20


def test_teams():
    r = pd.read_csv(REPORTS / "phase7_points.csv").set_index("metric")
    a, b = r.loc["sprint"], r.loc["behind"]
    assert f"r = {a.r:.2f}, {a.lo:.2f} to {a.hi:.2f}, {int(a.teams)} teams" in TEXT and f"({b.r:.2f}, {b.lo:.2f} to {b.hi:.2f})" in TEXT
    assert a.contains_theirs and b.contains_theirs
    t = read("phase7_teams")
    assert t.team_name.nunique() == 13 and f"on {t.metric.nunique()} measures" in TEXT
    assert ((t.rank_best <= t["rank"]) & (t["rank"] <= t.rank_worst) & (t.lo <= t.value) & (t.value <= t.hi)).all()
