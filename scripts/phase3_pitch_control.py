"""H3a: does time-to-intercept control predict pass completion better than distance alone?"""
from concurrent.futures import ProcessPoolExecutor
from itertools import product

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from offball.events import load_events
from offball.kinematics import causal_velocity
from offball.paths import CONFIG, PROCESSED, REPORTS, match_ids
from offball.pitch_control import arrival_time, control

C, G, FPS = CONFIG["pitch_control"], CONFIG["ghost"], CONFIG["tracking"]["fps"]
MAX_PLAYERS = 21  # everyone but the passer


def one_match(match_id: int) -> dict:
    """State of all players at the moment of each pass, in the pitch frame (home attacks right)."""
    e = load_events(match_id, ["player_id", "frame_end", "end_type", "pass_outcome", "player_targeted_id",
                               "player_targeted_xpass_completion"])
    q = e[(e.event_type == "player_possession") & e.pass_outcome.isin(["successful", "unsuccessful"])
          & e.player_targeted_id.notna()]
    t = pd.read_parquet(PROCESSED / f"tracking/{match_id}.parquet",
                        columns=["player_id", "period", "frame", "segment", "attack_sign", "x", "y", "is_detected"])
    t = causal_velocity(t.sort_values(["player_id", "period", "frame"]), FPS, G["causal_window"], G["causal_polyorder"])
    frames = {f: g for f, g in t[t.frame.isin(q.frame_end)].groupby("frame")}
    rows, P, V, A = [], [], [], []
    for r in q.itertuples():
        g = frames.get(r.frame_end)
        if g is None or not {r.player_id, r.player_targeted_id} <= set(g.player_id):
            continue
        passer, target = g[g.player_id == r.player_id].iloc[0], g[g.player_id == r.player_targeted_id].iloc[0]
        if passer.attack_sign != target.attack_sign or np.isnan(target.cvx):
            continue
        o = g[g.player_id != r.player_id]
        pad = lambda a: np.concatenate([a, np.full((MAX_PLAYERS - len(a), 2), np.nan)])  # noqa: E731
        P.append(pad(o[["x", "y"]].to_numpy()))
        V.append(pad(o[["cvx", "cvy"]].fillna(0.0).to_numpy()))
        A.append(np.r_[o.attack_sign.to_numpy() == passer.attack_sign, np.zeros(MAX_PLAYERS - len(o), bool)])
        rows.append(dict(match_id=match_id, y=r.pass_outcome == "successful", tx=target.x, ty=target.y,
                         tvx=target.cvx, tvy=target.cvy, distance=np.hypot(target.x - passer.x, target.y - passer.y),
                         xpass=r.player_targeted_xpass_completion, detected=o.is_detected.mean(),
                         both_detected=bool(passer.is_detected and target.is_detected)))
    return dict(rows=pd.DataFrame(rows), P=np.array(P), V=np.array(V), A=np.array(A), asked=len(q))


def loss(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -np.where(y, np.log(p), np.log(1 - p))


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def lmo(X, y, m):
    """Out-of-match probabilities of a logistic calibration."""
    p = np.empty(len(y))
    for k in np.unique(m):
        te = m == k
        p[te] = LogisticRegression(C=1e6).fit(X[~te], y[~te]).predict_proba(X[te])[:, 1]
    return p


if __name__ == "__main__":
    with ProcessPoolExecutor(CONFIG["tracking"]["n_workers"]) as ex:
        parts = list(ex.map(one_match, match_ids()))
    d = pd.concat([p["rows"] for p in parts], ignore_index=True)
    P, V, A = (np.concatenate([p[k] for p in parts]) for k in "PVA")
    y, m = d.y.to_numpy(bool), d.match_id.to_numpy()
    print(f"passes {len(d)} of {sum(p['asked'] for p in parts)}, completed {y.mean():.3f}")

    target, tv, dist = d[["tx", "ty"]].to_numpy(), d[["tvx", "tvy"]].to_numpy(), d.distance.to_numpy()
    grid = list(product(C["reaction_s"], C["max_speed_ms"], C["beta"], C["ball_speed_ms"], [False, True]))
    feats = np.empty((len(grid), len(d)), "float32")
    for g, (r, vmax, beta, vb, use_ball) in enumerate(grid):
        T = dist / vb
        s = target + tv * T[:, None]
        feats[g] = logit(control(arrival_time(s[:, None], P, V, r, vmax), A, beta, T if use_ball else None))

    # choose the grid point on the training matches only
    p_control, p_both, chosen = np.empty(len(d)), np.empty(len(d)), []
    in_fold = np.empty((len(grid), len(np.unique(m))))
    full = np.array([loss(y, LogisticRegression(C=1e6).fit(f[:, None], y).predict_proba(f[:, None])[:, 1]) for f in feats])
    for j, k in enumerate(np.unique(m)):
        te = m == k
        in_fold[:, j] = full[:, ~te].mean(1)  # two-parameter calibration on 15k passes: fold refits change nothing
        g = int(in_fold[:, j].argmin())
        chosen.append(grid[g])
        for out, X in ((p_control, feats[g][:, None]), (p_both, np.column_stack([feats[g], dist]))):
            out[te] = LogisticRegression(C=1e6).fit(X[~te], y[~te]).predict_proba(X[te])[:, 1]
    print("grid point chosen (reaction, vmax, beta, ball speed, max):", pd.Series(chosen).value_counts().to_dict())

    models = {"base rate": lmo(np.zeros((len(d), 1)), y, m), "distance": lmo(dist[:, None], y, m),
              "control": p_control, "control + distance": p_both}
    has = d.xpass.notna().to_numpy()
    xp = np.full(len(d), np.nan)
    xp[has] = lmo(logit(d.xpass[has].to_numpy())[:, None], y[has], m[has])
    rng = np.random.default_rng(C["seed"])
    ids, code = np.unique(m, return_inverse=True)
    pick = rng.integers(0, len(ids), (C["n_bootstrap"], len(ids)))

    def compare(name, p, ref, keep, subset):
        diff = (loss(y, p) - loss(y, ref))[keep]
        S, N = np.bincount(code[keep], diff, len(ids)), np.bincount(code[keep], minlength=len(ids))
        boot = S[pick].sum(1) / N[pick].sum(1)
        return dict(model=name, subset=subset, n=int(keep.sum()), log_loss=loss(y, p)[keep].mean(),
                    diff_vs_distance=diff.mean(), lo=np.quantile(boot, 0.025), hi=np.quantile(boot, 0.975),
                    matches_better=int((S < 0).sum()))

    everything, seen = np.ones(len(d), bool), (d.both_detected & (d.detected >= 0.8)).to_numpy()
    rows = [compare(n, p, models["distance"], everything, "all") for n, p in models.items()]
    rows += [compare(n, models[n], models["distance"], seen, "80% of players detected") for n in ("distance", "control")]
    rows += [compare(n, p, models["distance"], has, "xPass available") for n, p in (*models.items(), ("xPass (SkillCorner)", xp))]
    t = pd.DataFrame(rows)
    t.round(4).to_csv(REPORTS / "phase3_pitch_control.csv", index=False)
    print(t.round(4).to_string(index=False))
    cal = pd.DataFrame(dict(p=p_control, y=y)).groupby(pd.qcut(p_control, 5, duplicates="drop"), observed=True).mean()
    print("calibration, predicted vs observed by fifth:", cal.round(3).to_numpy().tolist())
