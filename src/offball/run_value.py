"""Value of a run for team-mates: danger-weighted control with real against ghost defenders."""
import joblib
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from offball.events import load_events
from offball.ghost import FEATURES, MatchState
from offball.paths import CONFIG, PROCESSED, match_ids
from offball.pitch_control import arrival_time

R, FPS = CONFIG["run_value"], CONFIG["tracking"]["fps"]
H = R["horizon_frames"]
GX, GY = np.meshgrid(np.arange(-52.5 + R["grid_m"] / 2, 52.5, R["grid_m"]),
                     np.arange(-34 + R["grid_m"] / 2, 34, R["grid_m"]), indexing="ij")
GRID = np.column_stack([GX.ravel(), GY.ravel()])


def danger_surface() -> np.ndarray:
    """Kernel mean of EPV at possession start on GRID (attack towards +x), symmetric in y. Benchmark model: SkillCorner."""
    d = pd.concat([load_events(m, ["x_start", "y_start", "possession_epv_for_start"]) for m in match_ids()])
    d = d[(d.event_type == "player_possession")].dropna(subset=["possession_epv_for_start", "x_start", "y_start"])
    p = np.concatenate([d[["x_start", "y_start"]].to_numpy(), d[["x_start", "y_start"]].to_numpy() * [1, -1]])
    v = np.tile(d.possession_epv_for_start.to_numpy(), 2)
    out = np.empty(len(GRID))
    for i, g in enumerate(GRID):
        w = np.exp(-((p - g) ** 2).sum(1) / (2 * R["danger_bandwidth_m"] ** 2))
        assert w.sum() > 5, f"no EPV support near {g}"
        out[i] = (w * v).sum() / w.sum()
    return out


def gain_weights(w: np.ndarray, ball: np.ndarray) -> dict[str, np.ndarray]:
    """Phase 5c weights, w already summing to 1. ball: position with the attack towards +x."""
    here = w[np.argmin(((GRID - ball) ** 2).sum(1))]
    box = (GRID[:, 0] > 52.5 - 16.5) & (np.abs(GRID[:, 1]) < 20.16)
    return {"G1": np.maximum(0, w - here), "G2": np.where(box, w, 0)}


def influence(p, v, ball):
    """exp(-beta t) of each player on each grid point: (grid, players). t is floored at the ball's arrival."""
    t = arrival_time(GRID[:, None], p, v, R["reaction_s"], R["max_speed_ms"])
    t_ball = np.linalg.norm(GRID - ball, axis=1) / R["ball_speed_ms"]
    return np.exp(-R["beta"] * np.maximum(t, t_ball[:, None]))


class Valuer:
    def __init__(self, match_id: int, danger: np.ndarray):
        self.s = MatchState(match_id)
        self.models = joblib.load(PROCESSED / f"ghost_far_models/{match_id}.joblib")
        r = pd.read_parquet(PROCESSED / "ghost_far_residuals.parquet").query("match_id != @match_id")
        self.edges = np.quantile(r.length, np.linspace(0, 1, R["residual_bins"] + 1)[1:-1])
        b = np.digitize(r.length, self.edges)
        self.pool = [r.loc[b == k, ["rx", "ry"]].to_numpy() for k in range(R["residual_bins"])]
        self.w = danger / danger.sum()
        self.rng = np.random.default_rng([R["seed"], match_id])
        s = self.s
        n = s.n_frames
        kern = lambda a: np.array([a[i: i + H + 1].any(0) for i in range(n)])  # noqa: E731
        self.running = kern(s.logged | s.fast)  # [frame, player]: runs at some point in [t0, t0 + h]
        self.any_run, self.any_logged = self.running.any(1), kern(s.logged).any(1)
        self.pos = np.stack([s.arr["x"], s.arr["y"]], -1)
        self.vel = np.nan_to_num(np.stack([s.arr["cvx"], s.arr["cvy"]], -1))
        self.travel = self._travel_time()

    def _travel_time(self) -> float:
        """Least-squares seconds of travel at current velocity over h, for outfield players of this match."""
        d = self.pos[H:] - self.pos[:-H]
        ok = (self.s.arr["segment"][H:] == self.s.arr["segment"][:-H]) & ~self.s.keeper
        v = self.vel[:-H][ok]
        return float((v * d[ok]).sum() / (v * v).sum())

    def runner_distance(self, t0: int, p: np.ndarray) -> float:
        """inf if nobody runs; NaN if a runner's position is unknown at t0 (the window is then not a placebo)."""
        k = self.running[t0]
        return np.hypot(*(self.pos[t0, k] - p).T).min() if k.any() else np.inf

    def effect(self, t0: int, runner: int, detected_only: bool = True, scene: bool = False) -> dict | None:
        """Real minus ghost value for the team-mates of `runner`; None if the window cannot be used.

        `scene` adds the arrays the app draws: swapped defenders, their mean ghost and the change of control per cell.
        """
        s, t1 = self.s, t0 + H
        if t0 < 0 or t1 >= s.n_frames or s.period[t0] != s.period[t1] or s.poss[t0] != s.sign[runner]:
            return None
        rows = s.rows(t0)
        if rows is None or np.isnan(self.pos[t0, runner]).any() or np.isnan(s.ball[t1]).any():
            return None
        side = s.poss[t0]
        near = rows[np.hypot(*(self.pos[t0, rows.defender] - self.pos[t0, runner]).T) <= R["near_m"]]
        truth = s.outcome(near, H)
        both = near.det0 & truth[f"det{H}"]
        n_near, all_seen = len(near), bool(both.all())
        keep = truth[f"dx{H}"].notna() & (both if detected_only else True)
        near, truth = near[keep], truth[keep]
        if len(near) == 0:
            return None
        X = np.column_stack([near[FEATURES].to_numpy(float), np.full(len(near), self.any_run[t0]),
                             np.full(len(near), self.any_logged[t0])])
        pred = near[["vx", "vy"]].to_numpy(float) * H / FPS + np.column_stack([m.predict(X) for m in self.models])
        b = np.digitize(np.hypot(*pred.T), self.edges)
        draws = np.stack([self.pool[k][self.rng.integers(0, len(self.pool[k]), R["n_draws"])] for k in b], 1)  # (K, n, 2)
        to_pitch = np.column_stack([np.ones(len(near)), near.mirror])
        start = self.pos[t0, near.defender] * side  # attack towards +x
        ghosts = start + (pred + draws) * to_pitch
        real = self.pos[t1, near.defender] * side

        here = ~np.isnan(self.pos[t1, :, 0])
        mate = here & (s.sign == side) & (np.arange(len(s.ids)) != runner) & ~np.isnan(self.pos[t0, :, 0])
        rest = here & (s.sign == -side)
        rest[near.defender] = False
        D0 = influence(self.pos[t1, rest] * side, self.vel[t1, rest] * side, s.ball[t1] * side).sum(1)
        zero = np.zeros((len(near), 2))
        out = {}
        for name, p, v, ball in (("A", self.pos[t1, mate], self.vel[t1, mate], s.ball[t1]),
                                 ("B", self.pos[t0, mate] + self.vel[t0, mate] * self.travel, self.vel[t0, mate], s.ball[t0])):
            M = influence(p * side, v * side, ball * side).sum(1)
            D = D0 if name == "A" else influence(self.pos[t1, rest] * side, self.vel[t1, rest] * side, ball * side).sum(1)
            share = lambda q: M / (M + D + influence(q, zero, ball * side).sum(1) + 1e-300)  # noqa: E731, B023
            s_real, s_ghost = share(real), np.mean([share(q) for q in ghosts], axis=0)
            out["real_" + name] = 100 * self.w @ s_real
            out["effect_" + name] = 100 * self.w @ (s_real - s_ghost)  # percentage points of danger-weighted space
            out["area_" + name] = R["grid_m"] ** 2 * (s_real - s_ghost).sum()  # m2, no danger weights
        for name, u in gain_weights(self.w, ball * side).items():  # version B
            out["effect_" + name] = 100 * u @ (s_real - s_ghost)
        if scene:  # ends with version B, the one used for the results
            out |= dict(swapped=near.defender.to_numpy(), ghost_end=start + pred * to_pitch, change=s_real - s_ghost,
                        real_end=real, others=M + D, mates=M, ball=ball * side)
        gap = truth[[f"dx{H}", f"dy{H}"]].to_numpy() - pred
        me = self.pos[t0, runner] * side
        return out | dict(n_near=n_near, n_swapped=len(near), all_seen=all_seen, gap_x=gap[:, 0].mean(), gap_y=gap[:, 1].mean(),
                          gap_sq=(gap ** 2).sum(1).mean(), pool_sq=np.mean([(self.pool[k] ** 2).sum(1).mean() for k in b]),
                          kept_ball=bool(s.poss[t1] == side), x=me[0], y=me[1], ball_x=s.ball[t0, 0] * side,
                          defenders_ahead=int((self.pos[t0, rows.defender, 0] * side > me[0]).sum()))

    # windows ---------------------------------------------------------------------------------
    def runs(self) -> pd.DataFrame:
        c = pd.read_parquet(PROCESSED / "run_cost.parquet").query("match_id == @self.s.match_id")
        c = c[c.player_id.isin(self.s.ids)]
        return pd.DataFrame(dict(event_id=c.event_id, t0=c.frame_start.astype(int), runner=np.searchsorted(self.s.ids, c.player_id)))

    def placebos(self) -> pd.DataFrame:
        s, runs = self.s, self.runs()
        frames = np.flatnonzero(s.poss[:-H])
        frames = frames[frames % CONFIG["ghost"]["stride_frames"] == 0]
        pool = []
        for t in np.union1d(frames, runs.t0):
            if s.poss[t] == 0:
                continue
            quiet = np.flatnonzero((s.sign == s.poss[t]) & ~s.keeper & ~self.running[t] & (np.arange(len(s.ids)) != s.carrier[t])
                                   & ~np.isnan(self.pos[t, :, 0]))
            for q in quiet:
                if self.runner_distance(t, self.pos[t, q]) > R["placebo_far_m"]:
                    pool.append((t, q, *self._state(t, q)))
        pool = pd.DataFrame(pool, columns=["t0", "runner", "x", "y", "bx", "by"]).dropna()
        want = pd.DataFrame([self._state(t, r) for t, r in zip(runs.t0, runs.runner)], columns=["x", "y", "bx", "by"], index=runs.index)
        ok = want.notna().all(axis=1)
        out = []
        grid = pool[pool.t0.isin(frames)]
        _, i = cKDTree(grid[["x", "y", "bx", "by"]]).query(want[ok], k=R["match_neighbours"])
        pick = i[np.arange(len(i)), self.rng.integers(0, R["match_neighbours"], len(i))]
        out.append(grid.iloc[pick][["t0", "runner"]].assign(event_id=runs.event_id[ok].to_numpy(), kind="P1 random window"))
        same = pool.merge(runs[["t0", "event_id"]], on="t0").groupby("event_id").sample(1, random_state=R["seed"])
        out.append(same[["t0", "runner", "event_id"]].assign(kind="P2 same window, other player"))
        pre = runs.assign(t0=runs.t0 - R["pre_trend_frames"])
        pre = pre[[t >= 0 and s.poss[t] == s.sign[r] and not self.running[t, r] and t + H < s.n_frames
                   and self.runner_distance(t, self.pos[t, r]) > R["placebo_far_m"] for t, r in zip(pre.t0, pre.runner)]]
        out.append(pre.assign(kind="P3 same player 4 s before"))
        return pd.concat(out, ignore_index=True)

    def _state(self, t: int, q: int):
        side = self.s.sign[q]
        p, b = self.pos[t, q] * side, self.s.ball[t] * side
        m = 1 if p[1] >= 0 else -1
        return p[0], p[1] * m, b[0], b[1] * m
