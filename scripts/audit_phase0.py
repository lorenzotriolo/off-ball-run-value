"""Phase 0 gate: check every fact stated in the project brief against the raw data.

Each check compares the brief's claim with the observed value. A claim that fails
must carry a corrected fact (`corrected_ok`), which is asserted
instead. Anything else that fails makes the script exit with an AssertionError.

Usage: uv run python scripts/audit_phase0.py [--skip-tracking]
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import orjson
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/raw/opendata/data"
OUT = ROOT / "reports/phase0_audit.json"
KEY = ["player_id", "team_id", "position_group"]
REFERENCE_LENGTH_M = 105.0  # standard pitch used by the rescaling hypothesis
N_WORKERS = 4  # one tracking file is ~90 MB, read line by line

results: list[dict] = []


def check(name: str, claim, observed, ok: bool, corrected_ok: bool | None = None, note: str = "") -> None:
    """Record a claim. `corrected_ok` asserts the corrected fact when the claim is wrong."""
    status = "CONFIRMED" if ok else ("DIFFERS" if corrected_ok else "FAILED")
    results.append(dict(name=name, claim=claim, observed=observed, status=status, note=note))


def audit_aggregates() -> None:
    def load(kind: str) -> pd.DataFrame:
        return pd.read_csv(DATA / f"aggregates/aus1league_{kind}aggregates_20242025.csv")

    p, o, q = load("physical"), load("obr"), load("passing")
    check("physical shape", [406, 65], list(p.shape), p.shape == (406, 65))
    check("physical players", 268, int(p.player_id.nunique()), p.player_id.nunique() == 268)
    multi = int((p.groupby("player_id").size() > 1).sum())
    check("players with several rows", 104, multi, multi == 104)
    dup = [int(d.duplicated(KEY).sum()) for d in (p, o, q)]
    check("row key is player x team x position", [0, 0, 0], dup, dup == [0, 0, 0])
    med = float(p.count_match.median())
    check("median count_match", 5, med, med == 5)
    lo, hi = float(p.minutes_full_all.min()), float(p.minutes_full_all.max())
    check("per-match means, performances > 60 min", "60 < minutes < ~105", [lo, hi], lo > 60 and hi < 110)

    # m/min is distance over minutes of the SAME phase, so tip/otip volumes need phase minutes
    err = max(
        float((p[f"total_distance_full_{s}"] / p[f"minutes_full_{s}"]
               / p[f"total_metersperminute_full_{s}"] - 1).abs().max())
        for s in ("all", "tip", "otip"))
    check("tip/otip minutes are the right denominator", "ratio = 1", err, err < 1e-2,
          note="max relative error of distance / phase minutes / m_per_min")
    resid = max(
        float((p[f"hi_{m}_full_{s}"] - p[f"hsr_{m}_full_{s}"] - p[f"sprint_{m}_full_{s}"]).abs().max())
        for m in ("distance", "count") for s in ("all", "tip", "otip"))
    check("hi = hsr + sprint", "exact", resid, resid < 0.0101, note="max residual, 2-decimal rounding")
    eq = p.psv99 == p.psv99_top5
    check("psv99_top5 == psv99 iff count_match <= 5", True, bool((eq == (p.count_match <= 5)).all()),
          bool((eq == (p.count_match <= 5)).all()))
    for col, n in (("timetohsr_top3", 147), ("timetosprint_top3", 217)):
        k = int(p[col].isna().sum())
        few = float(p.loc[p.count_match <= 3, col].isna().mean())
        many = float(p.loc[p.count_match > 3, col].isna().mean())
        check(f"{col} missing", n, k, k == n and few > many,
              note=f"missing share {few:.2f} at <=3 matches vs {many:.2f} above")
        rho = float(p[col].corr(p.psv99, method="spearman"))
        check(f"{col}: lower is better", "negative corr with psv99", round(rho, 2), rho < 0)

    m = p.merge(o, on=KEY, validate="1:1").merge(q, on=KEY, suffixes=("_o", "_q"), validate="1:1")
    check("keys shared by the three CSVs", 385, len(m), len(m) == 385)
    share = float((m.count_match == m.performance_count_o).mean())
    check("count_match == performance_count", "~0.40", round(share, 3), abs(share - 0.40) < 0.02)


def load_events() -> pd.DataFrame:
    frames = [pd.read_csv(f, low_memory=False) for f in sorted(DATA.glob("matches/*/*_dynamic_events.csv"))]
    assert len({tuple(f.columns) for f in frames}) == 1, "event schemas differ between matches"
    return pd.concat(frames, ignore_index=True)


def audit_events_and_matches() -> pd.DataFrame:
    e = load_events()
    check("dynamic event columns", 322, e.shape[1], e.shape[1] == 322)
    check("dynamic event rows", "~94000", len(e), abs(len(e) - 94_000) < 1_000)
    runs = e[e.event_type == "off_ball_run"]
    check("off-ball runs", 9898, len(runs), len(runs) == 9898)
    targeted, received = runs.targeted.astype(bool), runs.received.astype(bool)
    not_targeted, not_received = float(1 - targeted.mean()), float(1 - received.mean())
    check("runs not served", "0.65", round(not_targeted, 3), abs(not_targeted - 0.65) < 0.01,
          note=f"0.65 = not TARGETED; not RECEIVED is {not_received:.3f} "
               f"({int((targeted & ~received).sum())} targeted passes did not arrive)")
    by_type = e.groupby("event_type")[["xthreat", "xpass_completion", "possession_epv_total"]].count()
    epv_only = by_type.possession_epv_total.drop("player_possession").sum() == 0
    check("EPV only on player_possession", True, by_type.to_dict("index"),
          bool(epv_only and by_type.loc["player_possession", "possession_epv_total"] > 0))

    meta, players = [], []
    for f in sorted(DATA.glob("matches/*/*_match.json")):
        j = json.loads(f.read_text(encoding="utf8"))
        meta.append((j["id"], j["home_team"]["short_name"], j["away_team"]["short_name"], j["pitch_length"]))
        for a in j["players"]:
            total = a["playing_time"]["total"]
            if total is not None:  # None = named in the squad but never on the pitch
                players.append((j["id"], a["id"], a["player_role"]["name"], total["minutes_played"]))
    meta = pd.DataFrame(meta, columns=["match_id", "home", "away", "length_m"])
    check("matches in repo", 20, len(meta), len(meta) == 20, note="README text still says 10")
    auck = int(((meta.home == "Auckland FC") | (meta.away == "Auckland FC")).sum())
    check("Auckland matches", 7, auck, auck == 7)
    rng = [int(meta.length_m.min()), int(meta.length_m.max())]
    check("pitch length range (m)", [104, 106], rng, rng == [104, 106])

    pl = pd.DataFrame(players, columns=["match_id", "player_id", "role", "minutes"])
    keepers = set(pl.loc[pl.role == "Goalkeeper", "player_id"])

    def summary(d: pd.DataFrame) -> list:
        g = d.groupby("player_id").agg(n=("match_id", "nunique"), mins=("minutes", "sum"))
        return [len(g), float(g.n.median()), int((g.mins >= 270).sum())]

    everyone, outfield = summary(pl), summary(pl[~pl.player_id.isin(keepers)])
    check("outfield players / median apps / >=270 min", [271, 2, 48], outfield, outfield == [271, 2, 48],
          corrected_ok=everyone == [271, 2, 48] and outfield == [253, 2, 43],
          note=f"the brief's numbers include {len(keepers)} goalkeepers: all players = {everyone}")
    return e


def audit_tracking_match(args: tuple[int, pd.DataFrame]) -> dict:
    """Frame coverage, detection share and event-to-tracking distance for one match."""
    match_id, ev = args
    folder = DATA / f"matches/{match_id}"
    length_m = json.loads((folder / f"{match_id}_match.json").read_text(encoding="utf8"))["pitch_length"]
    wanted = set(zip(ev.frame_start, ev.player_id))
    wanted_frames = {f for f, _ in wanted}
    n_frames = n_empty = n_period = n_period_empty = n_pos = n_det = 0
    n_ball = n_ball_det = 0
    pos: dict[tuple[int, int], tuple[float, float, bool]] = {}
    with open(folder / f"{match_id}_tracking_extrapolated.jsonl", "rb") as fh:
        for line in fh:
            fr = orjson.loads(line)
            pd_ = fr["player_data"]
            n_frames += 1
            n_empty += not pd_
            if fr["period"] is not None:
                n_period += 1
                n_period_empty += not pd_
            n_pos += len(pd_)
            n_det += sum(a["is_detected"] for a in pd_)
            n_ball += fr["ball_data"]["x"] is not None
            n_ball_det += bool(fr["ball_data"]["is_detected"])
            if fr["frame"] in wanted_frames:
                for a in pd_:
                    if (fr["frame"], a["player_id"]) in wanted:
                        pos[fr["frame"], a["player_id"]] = (a["x"], a["y"], a["is_detected"])
    hit = ev[[k in pos for k in zip(ev.frame_start, ev.player_id)]]
    xy = np.array([pos[k] for k in zip(hit.frame_start, hit.player_id)], dtype=float)
    # events are oriented so the team in possession attacks left to right
    sign = np.where(hit.attacking_side == "right_to_left", -1.0, 1.0)
    raw = np.hypot(sign * hit.x_start - xy[:, 0], sign * hit.y_start - xy[:, 1])
    k = length_m / REFERENCE_LENGTH_M
    scaled = np.hypot(sign * hit.x_start * k - xy[:, 0], sign * hit.y_start - xy[:, 1])
    unflipped = np.hypot(hit.x_start - xy[:, 0], hit.y_start - xy[:, 1])
    dist = pd.DataFrame(dict(event_type=hit.event_type.values, raw=raw.values, scaled=scaled.values,
                             opposite=np.hypot(-sign * hit.x_start - xy[:, 0], -sign * hit.y_start - xy[:, 1]).values,
                             unflipped=unflipped.values, detected=xy[:, 2]))
    return dict(match_id=match_id, length_m=length_m, frames=n_frames, empty=n_empty / n_frames,
                period_frames=n_period, period_empty=n_period_empty / n_period,
                detected=n_det / n_pos, ball_present=n_ball / n_frames, ball_detected=n_ball_det / n_frames,
                events=len(ev), events_found=len(hit), dist=dist)


def audit_tracking(e: pd.DataFrame) -> None:
    cols = ["frame_start", "player_id", "event_type", "attacking_side", "x_start", "y_start"]
    ev = e.dropna(subset=cols)
    jobs = [(int(m), g[cols]) for m, g in ev.groupby("match_id")]
    with ProcessPoolExecutor(N_WORKERS) as ex:
        rows = list(ex.map(audit_tracking_match, jobs))
    d = pd.concat([r.pop("dist").assign(length_m=r["length_m"]) for r in rows], ignore_index=True)
    t = pd.DataFrame(rows)
    t.round(4).to_csv(ROOT / "reports/phase0_tracking_coverage.csv", index=False)
    lo, md, hi = t["empty"].quantile([0, 0.5, 1]).round(3)
    check("frames without players", "0.26 (one match)", [lo, md, hi], bool(lo <= 0.265 and hi >= 0.255),
          note="min/median/max over matches; within official periods: "
               f"{t.period_empty.quantile([0, .5, 1]).round(3).tolist()}")
    lo, md, hi = t["detected"].quantile([0, 0.5, 1]).round(3)
    check("detected share of positions", "0.59 (one match)", [lo, md, hi], bool(lo <= 0.595 and hi >= 0.585),
          note="min/median/max over matches")
    med = d.groupby("event_type")[["raw", "scaled", "opposite"]].median().round(3)
    print("\nmedian event-to-tracking distance (m) by type\n" + med.to_string())
    non105 = d[d.length_m != REFERENCE_LENGTH_M]
    raw, scaled = float(non105.raw.median()), float(non105.scaled.median())
    check("event x/y must be rescaled to the pitch", "rescale needed", dict(raw=raw, scaled=scaled),
          scaled < raw, corrected_ok=raw < scaled and raw < 1.0,
          note="median metres vs tracking on 104/106 m pitches; coordinates are already in metres")
    found = float(t.events_found.sum() / t.events.sum())
    check("extra: events with tracking at frame_start", "n/a", round(found, 4), found > 0.95)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-tracking", action="store_true")
    args = ap.parse_args()
    audit_aggregates()
    events = audit_events_and_matches()
    if not args.skip_tracking:
        audit_tracking(events)
    OUT.write_text(json.dumps(results, indent=1, default=str), encoding="utf8")
    for r in results:
        if r["status"] != "CONFIRMED" or r["note"]:
            print(f"[{r['status']}] {r['name']}: claim {r['claim']} | observed {str(r['observed'])[:90]} | {r['note']}")
    print({s: sum(r["status"] == s for r in results) for s in ("CONFIRMED", "DIFFERS", "FAILED")})
    failed = [r["name"] for r in results if r["status"] == "FAILED"]
    assert not failed, f"unexplained mismatches: {failed}"


if __name__ == "__main__":
    main()
