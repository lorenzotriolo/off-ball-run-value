"""Why does P3 miss zero? Uses placebo windows only; the value of real runs stays unread."""
import numpy as np
import pandas as pd

from offball.boot import match_mean
from offball.events import possession
from offball.paths import CONFIG, PROCESSED, REPORTS, match_ids

R = CONFIG["run_value"]
d = pd.read_parquet(PROCESSED / "effects_placebo.parquet").dropna(subset=["effect_B"]).reset_index(drop=True)
d["confirm"] = ~d.match_id.isin(sorted(match_ids())[:10])
players = pd.read_parquet(PROCESSED / "players.parquet").query("is_home").groupby("match_id").team_id.first()
poss = {m: possession(m, int(d.t0[d.match_id == m].max()) + R["pre_trend_frames"] + 1, players[m])[0] for m in match_ids()}
d["same_team_4s"] = [poss[m][t + R["pre_trend_frames"]] == poss[m][t] for m, t in zip(d.match_id, d.t0.astype(int))]
p1, p2, p3 = (d[d.kind.str.startswith(k)] for k in ("P1", "P2", "P3"))
cuts = {"P1 all": p1, "P1, same team has the ball 4 s later": p1[p1.same_team_4s], "P1, it does not": p1[~p1.same_team_4s],
        "P3 all": p3, "P3 confirm half": p3[p3.confirm], "P3 ball kept at t1": p3[p3.kept_ball.astype(bool)],
        "P3 all near defenders detected": p3[p3.all_seen.astype(bool)],
        "P3 ball own half": p3[p3.ball_x < 0], "P3 ball opposing half": p3[p3.ball_x >= 0],
        "P2+P3 pooled": pd.concat([p2, p3]), "P2+P3 pooled, confirm half": pd.concat([p2, p3]).query("confirm")}
t = pd.DataFrame([dict(cut=k) | match_mean(g.effect_B, g.match_id, R["n_bootstrap"], R["seed"]) for k, g in cuts.items()])
t.round(5).to_csv(REPORTS / "phase3b_placebo_diagnosis.csv", index=False)
print(t.round(3).to_string(index=False))
c = p3[p3.confirm]
print("P3 confirm by match:", c.groupby("match_id").effect_B.mean().round(3).tolist())
loo = [match_mean(g.effect_B, g.match_id, 2000, R["seed"])["hi"] for g in (c[c.match_id != m] for m in c.match_id.unique())]
print("upper bound leaving one match out:", np.round(loo, 3).tolist())
ids = c.match_id.unique()
S, N = c.groupby("match_id").effect_B.sum().to_numpy(), c.groupby("match_id").size().to_numpy()
pick = np.random.default_rng(R["seed"]).integers(0, len(ids), (20000, len(ids)))
b = S[pick].sum(1) / N[pick].sum(1)
print("interval corrected for 3 placebos:", np.quantile(b, [0.025 / 3, 1 - 0.025 / 3]).round(3), "| random halves of 20 matches where P3 misses 0:", end=" ")
rng, miss = np.random.default_rng(R["seed"]), 0
for _ in range(300):
    h = rng.choice(p3.match_id.unique(), 10, replace=False)
    g = p3[p3.match_id.isin(h)]
    r = match_mean(g.effect_B, g.match_id, 500, R["seed"])
    miss += not r["lo"] <= 0 <= r["hi"]
print(miss / 300)
print("sd per window", p3.effect_B.std().round(2), "| mean value of the scene", p3.real_B.mean().round(1), "| corr with gap_x", p3[["effect_B", "gap_x"]].corr().iloc[0, 1].round(2))
