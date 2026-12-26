"""H3c: value of runs for team-mates, against the same player 4 s earlier (plan written after the P3 failure)."""
import json

import numpy as np
import pandas as pd

from offball.paths import CONFIG, PROCESSED, RAW, REPORTS, match_ids

R = CONFIG["run_value"]
IDS = np.array(sorted(match_ids()))
PICK = np.random.default_rng(R["seed"]).integers(0, len(IDS), (R["n_bootstrap"], len(IDS)))
KEYS = ["match_id", "event_id"]


def sums(v: pd.Series, m: pd.Series):
    g = v.groupby(m)
    return g.sum().reindex(IDS, fill_value=0).to_numpy(), g.size().reindex(IDS, fill_value=0).to_numpy()


def contrast(a: pd.DataFrame, b: pd.DataFrame | None, col: str, level: float = 0.95) -> dict:
    """Mean of a[col] minus mean of b[col]; whole matches resampled jointly. NaNs dropped."""
    a = a.dropna(subset=[col])
    S, N = sums(a[col], a.match_id)
    mean, boot = S.sum() / N.sum(), S[PICK].sum(1) / N[PICK].sum(1)
    per_match = S / np.maximum(N, 1)
    if b is not None:
        b = b.dropna(subset=[col])
        T, K = sums(b[col], b.match_id)
        mean, boot = mean - T.sum() / K.sum(), boot - T[PICK].sum(1) / K[PICK].sum(1)
        per_match = per_match - T / np.maximum(K, 1)
    lo, hi = np.quantile(boot, [(1 - level) / 2, (1 + level) / 2])
    return dict(n=len(a), mean=mean, lo=lo, hi=hi, matches_positive=int((per_match > 0).sum()))


def load(mode: str) -> pd.DataFrame:
    return pd.read_parquet(PROCESSED / f"effects_{mode}.parquet")


def paired(runs: pd.DataFrame, pre: pd.DataFrame) -> pd.DataFrame:
    j = runs.merge(pre[[*KEYS, "effect_B", "area_B"]], on=KEYS, suffixes=("", "_pre"), validate="one_to_one")
    return j.assign(effect_B=j.effect_B - j.effect_B_pre, area_B=j.area_B - j.area_B_pre)


def adjusted(d: pd.DataFrame, pre_mean: float) -> pd.DataFrame:
    """Type means standardised to the covariate mix of all runs (OLS), minus the P3 mean."""
    d = d.dropna(subset=["effect_B"])
    Z = pd.concat([pd.get_dummies(d.event_subtype), pd.get_dummies(d[["phase", "game_state"]], drop_first=True),
                   d[["ball_x", "defenders_ahead"]].assign(ball_x2=d.ball_x ** 2)], axis=1).astype(float)
    n_type = d.event_subtype.nunique()
    Z.iloc[:, n_type:] -= Z.iloc[:, n_type:].mean()
    X, y = Z.to_numpy(), d.effect_B.to_numpy()
    XX = np.stack([X[d.match_id == m].T @ X[d.match_id == m] for m in IDS])
    Xy = np.stack([X[d.match_id == m].T @ y[d.match_id == m] for m in IDS])
    fit = np.linalg.solve(XX.sum(0), Xy.sum(0))[:n_type]
    return pd.Series(fit - pre_mean, index=Z.columns[:n_type])


def auckland() -> list[int]:
    out = []
    for m in IDS:
        j = json.loads((RAW / f"matches/{m}/{m}_match.json").read_text(encoding="utf8"))
        if "Auckland" in j["home_team"]["name"] + j["away_team"]["name"]:
            out.append(m)
    assert len(out) == 7
    return out


if __name__ == "__main__":
    info = pd.read_parquet(PROCESSED / "run_cost.parquet")[[*KEYS, "event_subtype", "targeted", "received", "hi_metres", "game_state",
                                                          "player_position", "team_in_possession_phase_type"]].rename(columns={"team_in_possession_phase_type": "phase"})
    data = {k: load(k).merge(info, on=KEYS, validate="one_to_one") for k in ("runs", "runs_early", "runs_all_defenders")}
    P3 = {k: load(k).query("kind.str.startswith('P3')", engine="python") for k in ("placebo", "placebo_all_defenders")}
    r, p3 = data["runs"], P3["placebo"]
    for d in data.values():
        d["targeted"], d["received"] = d.targeted.astype(bool), d.received.astype(bool)
    un = r[~r.targeted]
    akl = auckland()
    cases = {"not targeted (main)": (un, p3), "not received": (r[~r.received], p3), "targeted": (r[r.targeted], p3),
             "t0 one second earlier": (data["runs_early"].query("~targeted"), p3),
             "extrapolated defenders included": (data["runs_all_defenders"].query("~targeted"), P3["placebo_all_defenders"]),
             "without Auckland": (un[~un.match_id.isin(akl)], p3[~p3.match_id.isin(akl)]),
             "ball kept at t1": (un[un.kept_ball == True], p3[p3.kept_ball == True])}  # noqa: E712
    rows = []
    for name, (a, b) in cases.items():
        for col in ("effect_B", "area_B"):
            rows.append(dict(case=name, measure=col, contrast="paired") | contrast(paired(a, b), None, col))
            rows.append(dict(case=name, measure=col, contrast="all runs - P3") | contrast(a, b, col))
            if name in ("not targeted (main)", "targeted"):
                rows.append(dict(case=name, measure=col, contrast="raw") | contrast(a, None, col))
    t = pd.DataFrame(rows)
    t.round(4).to_csv(REPORTS / "phase3b_value.csv", index=False)
    print(f"runs {len(r)}, usable {r.effect_B.notna().sum()}; not targeted {len(un)}, usable {un.effect_B.notna().sum()}")
    print(t.round(3).to_string(index=False))

    maps = []
    adj = adjusted(un, p3.effect_B.mean())
    for by in ("event_subtype", "player_position", "phase"):
        for k, g in un.groupby(by):
            if g.effect_B.notna().sum() < 100:
                continue
            c, a = contrast(g, p3, "effect_B", 0.995), contrast(g, p3, "area_B", 0.995)
            maps.append(dict(by=by, group=k, hi_metres=g.hi_metres.mean(), **c, adjusted=adj.get(k) if by == "event_subtype" else np.nan,
                             area=a["mean"], area_lo=a["lo"], area_hi=a["hi"]))
    m = pd.DataFrame(maps)
    m.round(4).to_csv(REPORTS / "phase3b_map.csv", index=False)
    print(m[m.by != "player_position"].drop(columns="by").round(3).to_string(index=False))
