"""The numbers quoted in README.md are the ones in reports/."""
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
        assert f"| {r.runs:,} | **{r.hi_metres:.1f}** | {r.hi_metres_lo:.1f} to {r.hi_metres_hi:.1f} |" in TEXT, r.event_subtype
    s = pd.read_csv(REPORTS / "phase3_unserved_hi_share.csv", index_col=0)
    t = s.loc["targeted"]
    assert f"{t.share_not:.0%} (95% interval {100 * t.lo:.0f} to {t.hi:.0%})" in TEXT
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
