"""Ghost defender: features at t0 and forecasts of a defender's displacement when nobody is running.

Coordinates: the team in possession attacks towards +x. The pitch is mirrored in y so that the
defender is always at y >= 0 (left and right are equivalent). Nothing after t0 enters the features,
and attacker velocities are excluded so that the ghost cannot know that a run is starting.
"""
import numpy as np
import pandas as pd

from offball.events import load_events, possession
from offball.kinematics import causal_velocity
from offball.paths import CONFIG, PROCESSED

G, FPS = CONFIG["ghost"], CONFIG["tracking"]["fps"]
RUN_MS = G["run_speed_kmh"] / 3.6
BALL_LAG = 5  # frames used for the backward ball velocity
ROLE_CODE = {"Central Defender": 0, "Full Back": 1, "Midfield": 2, "Wide Attacker": 3, "Center Forward": 4, "Substitute": 5}
NEIGH = range(G["n_neighbours"])
FEATURES = ["x", "y", "vx", "vy", "role", "ball_dx", "ball_dy", "ball_vx", "ball_vy", "line_vx", "line_vy",
            "def_dx", "def_dy", "def_deepest_dx", "def_width", "def_length", "att_dx", "att_dy", "att_highest_dx",
            *(f"{t}{k}_{c}" for t in ("att", "def") for k in NEIGH for c in ("dx", "dy"))]


class MatchState:
    """Tracking of one match as arrays [frame, player] for fast lookups."""

    def __init__(self, match_id: int):
        players = pd.read_parquet(PROCESSED / "players.parquet").query("match_id == @match_id")
        t = pd.read_parquet(PROCESSED / f"tracking/{match_id}.parquet",
                            columns=["player_id", "period", "frame", "segment", "attack_sign", "x", "y", "speed", "is_detected"])
        t = causal_velocity(t.sort_values(["player_id", "period", "frame"]), FPS, G["causal_window"], G["causal_polyorder"])
        f = pd.read_parquet(PROCESSED / f"frames/{match_id}.parquet")
        self.ids = np.sort(t.player_id.unique())
        n = int(f.frame.max()) + 1
        self.match_id, self.n_frames = match_id, n
        col, fr = np.searchsorted(self.ids, t.player_id), t.frame.to_numpy()
        self.arr = {}
        for c in ("x", "y", "cvx", "cvy", "speed", "is_detected", "segment"):
            a = np.full((n, len(self.ids)), np.nan)
            a[fr, col] = t[c].to_numpy(float)
            self.arr[c] = a
        self.sign = t.groupby("player_id").attack_sign.first().loc[self.ids].to_numpy()
        role = players.set_index("player_id").role
        self.keeper = np.array([role[i] == "Goalkeeper" for i in self.ids])
        self.role = np.array([self._role_code(role[i]) for i in self.ids])
        self.period = np.zeros(n, int)
        home = players.loc[players.is_home, "team_id"].iloc[0]
        self.poss, carrier_id = possession(match_id, n, home)
        known = np.isin(carrier_id, self.ids)
        self.carrier = np.where(known, np.searchsorted(self.ids, carrier_id), -1)
        self.ball = np.full((n, 2), np.nan)
        k = f.frame.to_numpy()
        self.period[k] = f.period
        self.ball[k] = f[["ball_x", "ball_y"]].to_numpy(float)
        self._runs()

    @staticmethod
    def _role_code(name: str) -> int:
        if "Center Back" in name:
            return ROLE_CODE["Central Defender"]
        if name.endswith("Back"):
            return ROLE_CODE["Full Back"]
        if "Midfield" in name:
            return ROLE_CODE["Midfield"]
        if "Winger" in name or name in ("Left Forward", "Right Forward"):
            return ROLE_CODE["Wide Attacker"]
        return {"Center Forward": 4, "Goalkeeper": -1}[name]

    def _runs(self):
        """logged[frame, player]: inside a logged run; any_run[frame]: logged or fast off-ball attacker."""
        n, p = self.arr["x"].shape
        self.logged = np.zeros((n, p), bool)
        e = load_events(self.match_id, ["player_id", "frame_start", "frame_end"])
        for r in e[(e.event_type == "off_ball_run") & e.player_id.isin(self.ids)].itertuples():
            self.logged[r.frame_start: r.frame_end + 1, np.searchsorted(self.ids, r.player_id)] = True
        run_frames, runner = np.nonzero(self.logged)
        wrong = (self.poss[run_frames] == -self.sign[runner]).mean()
        assert wrong < 0.02, f"{self.match_id}: {wrong:.1%} of run frames have the runner's team out of possession"
        attack = (self.sign[None] == self.poss[:, None]) & ~self.keeper
        off_ball = attack & (np.arange(p)[None] != self.carrier[:, None])
        self.fast = off_ball & (np.nan_to_num(self.arr["speed"]) >= RUN_MS)
        self.any_run = self.logged.any(1) | self.fast.any(1)

    def rows(self, t0: int) -> pd.DataFrame | None:
        """Features of every outfield defender at t0, or None if the frame cannot be used."""
        s = self.poss[t0]
        if s == 0 or t0 < BALL_LAG or self.period[t0] != self.period[t0 - BALL_LAG]:
            return None
        P = np.column_stack([self.arr["x"][t0], self.arr["y"][t0]]) * s
        V = np.column_stack([self.arr["cvx"][t0], self.arr["cvy"][t0]]) * s
        ball, before = self.ball[t0] * s, self.ball[t0 - BALL_LAG] * s
        on = ~np.isnan(P[:, 0])
        D = np.flatnonzero(on & (self.sign == -s) & ~self.keeper)
        A = np.flatnonzero(on & (self.sign == s) & ~self.keeper)
        if len(D) < 7 or len(A) < 7 or np.isnan(ball).any() or np.isnan(before).any() or np.isnan(V[D]).any():
            return None
        ball_v = (ball - before) * FPS / BALL_LAG
        X = np.empty((len(D), len(FEATURES)))
        off = A[A != self.carrier[t0]]
        for i, d in enumerate(D):
            m = np.array([1.0, 1.0 if P[d, 1] >= 0 else -1.0])
            p, others = P[d] * m, D[D != d]
            q, a = P[others] * m, P[off] * m
            near_a = a[np.argsort(np.hypot(*(a - p).T))[: G["n_neighbours"]]] - p
            near_d = q[np.argsort(np.hypot(*(q - p).T))[: G["n_neighbours"]]] - p
            X[i] = np.r_[p, V[d] * m, self.role[d], ball * m - p, ball_v * m, np.median(V[others], 0) * m,
                         q.mean(0) - p, q[:, 0].max() - p[0], np.ptp(q[:, 1]), np.ptp(q[:, 0]),
                         a.mean(0) - p, a[:, 0].max() - p[0], near_a.ravel(), near_d.ravel()]
        out = pd.DataFrame(X, columns=FEATURES)
        out["defender"], out["frame"], out["mirror"] = D, t0, np.where(P[D, 1] >= 0, 1, -1)
        out["det0"] = self.arr["is_detected"][t0, D] == 1
        return out

    def outcome(self, rows: pd.DataFrame, h: int) -> pd.DataFrame:
        """True displacement after h frames in the row's own coordinates; NaN across gaps."""
        t0, d = rows.frame.to_numpy(), rows.defender.to_numpy()
        t1 = np.minimum(t0 + h, self.n_frames - 1)
        same = (self.arr["segment"][t0, d] == self.arr["segment"][t1, d]) & (t1 == t0 + h)
        s = self.poss[t0]
        dx = np.where(same, (self.arr["x"][t1, d] - self.arr["x"][t0, d]) * s, np.nan)
        dy = np.where(same, (self.arr["y"][t1, d] - self.arr["y"][t0, d]) * s * rows.mirror, np.nan)
        return pd.DataFrame({f"dx{h}": dx, f"dy{h}": dy, f"det{h}": self.arr["is_detected"][t1, d] == 1}, index=rows.index)
