# Methods

Parameters are in `config.toml`. Results are in `reports/`. Criteria were written in `PLAN.md` before each model.

## 1. Speed and acceleration

Positions come at $f = 10$ frames per second. A raw difference amplifies noise: an error of size $\sigma$ on each position gives a speed error of $\sqrt2\,\sigma f$. We fit a polynomial instead.

Around frame $t$, take the $2m+1$ positions $x_{t+k}$, $k=-m..m$, and fit $p(k)=c_0+c_1k+c_2k^2+c_3k^3$ by least squares. With $A_{kj}=k^j$ the solution is $c=(A^\top A)^{-1}A^\top x$. The derivative at $k=0$ is $c_1$ and the second derivative is $2c_2$. Both are fixed weighted sums of positions, which is the Savitzky-Golay filter. For $m=3$ and a cubic:

$$v_t=\frac{f}{252}\left(22x_{t-3}-67x_{t-2}-58x_{t-1}+58x_{t+1}+67x_{t+2}-22x_{t+3}\right)$$

Speed is $|v|$. The rate of change of speed follows from differentiating $|v|^2 = v\cdot v$, which gives $2|v|\,\dot{|v|}=2\,v\cdot a$, so

$$\dot{|v|}=\frac{v\cdot a}{|v|}$$

The window was chosen on synthetic bursts with known speed: lowest acceleration error among filters that lose under 1% of peak speed. Tracks are cut at gaps and at jumps above 12 m/s, and never bridged.

**Forecast inputs** use a quadratic fitted to the last 7 frames only, read at its last point. The centred filter sees 0.3 s of the future and would leak it.

## 2. Cost of a run

From onset to the logged end of the run we sum $|v|/f$ over frames, in total and above 20 and 25 km/h. SkillCorner starts a run when the player is already above 15 km/h. We walk back while speed keeps falling (tolerance 0.3 m/s, at most 2 s). 45% of runs reach that cap, so duration and total metres are partly a convention. Metres above 20 km/h hardly depend on it.

The logged end is a convention too: many players are still above 20 km/h there. A second value, `hi_metres_full`, keeps adding metres until the first frame below 20 km/h. It stops at a gap in the tracking or at the onset of the same player's next run. It adds 19% in total. The logged value stays the main one in tables, figures and the cost-value map.

## 3. Player profiles

For one metric, in units of the between-row SD of the role, row $i$ is

$$y_i=\text{role}+\text{team}+\text{player}+\text{row}+e_i,\qquad e_i\sim N(0,\sigma^2_{role}/n_i)$$

where $n_i$ is the number of matches. For one effect with prior $N(0,\tau^2)$ and data $\bar y\sim N(\theta,\sigma^2/n)$, multiplying the two densities and completing the square gives

$$E[\theta\mid\bar y]=\frac{\tau^2}{\tau^2+\sigma^2/n}\,\bar y$$

Few matches means strong shrinkage to the role mean. All effects are integrated out exactly and only the SDs are sampled. For the recognition test the model is refitted **without** player identity, otherwise a player's rows would be tied by construction.

*Test:* 90 players have rows in several roles. We rank the player's true row among all rows of the other role. Score 0.632 (0.591-0.671); chance is 0.452.

## 4. Pitch control

A player at $p_i$ with velocity $v_i$ keeps moving for a reaction time $r$, then runs straight at speed $u$. He reaches point $s$ after

$$t_i(s)=r+\frac{|s-(p_i+v_ir)|}{u}$$

The ball needs $T(s)=|s-b|/w$. Being there before the ball brings nothing, so $\tilde t_i=\max(t_i,T)$. Influence decays exponentially with time, and control is the attack's share:

$$C(s)=\frac{\sum_{att}e^{-\beta\tilde t_i}}{\sum_{att}e^{-\beta\tilde t_i}+\sum_{def}e^{-\beta\tilde t_j}}$$

With one player per side this is a logistic function of the time advantage: divide by the attacker's term to get

$$C=\frac1{1+e^{-\beta(\tilde t_{def}-\tilde t_{att})}}$$

*Test:* for each pass, $C$ is computed at the target's expected position, using only what is known when the ball leaves. A one-variable logistic regression turns it into a probability. Values $r=0.3$ s, $u=5$ m/s, $w=18$ m/s, $\beta=6$ were chosen on the training matches of every fold ($\beta$ is at the edge of the grid). They fit passes; they do not describe real top speeds. Log loss: distance 0.417, control 0.313, difference -0.104 (-0.113 to -0.095). SkillCorner's xPass does better than control on common passes (0.256 against 0.289). The target of a failed pass is inferred by SkillCorner.

## 5. Ghost defender

For a defender with position $p$ and velocity $v$ at $t_0$, the forecast after $h$ seconds is

$$\hat d = v\,h + g(z)$$

Constant velocity is the starting point, and gradient-boosted trees $g$ learn the correction. The inputs $z$ are taken at $t_0$: position, velocity, role, ball position and velocity, median velocity of the other defenders, team shape, nearest opponents and team-mates. **Attacker velocities are excluded**, because they would reveal that a run is starting.

*First ghost (gate).* Trained where nobody runs: no logged run and no off-ball attacker above 15 km/h between $t_0$ and $t_0+h$. For each match the model is trained on the other 19.

| Horizon | Constant velocity | Ghost | Difference (95% interval) |
|---|---|---|---|
| 1 s | 0.72 m | 0.58 m | -0.136 (-0.142 to -0.131) |
| 2 s | 2.35 m | 1.78 m | -0.570 (-0.594 to -0.547) |

*The calm problem.* Moments without runs are calmer. When a run is on, defenders more than 25 m from any runner also drop 0.29 m more than the first ghost expects; those within 10 m drop 1.08 m more. The raw gap is therefore not the effect of the run.

*Second ghost (used for value).* Trained on defenders more than 15 m from every runner, in all windows, with two extra inputs: does anybody run in this window, and is a logged run on? It assumes that, given the inputs, the general shift is the same near and far from the runner.

**Possession** comes from phases of play, overwritten by logged runs and possession events. The possession label inside the tracking file contradicts the runner's team in about 15% of runs, so we do not use it.

## 6. Value of a run for team-mates

Let $t_0$ be the logged start and $t_1=t_0+2$ s. Two scenes are identical except for the defenders who were within 10 m of the runner at $t_0$ and seen by the camera at both times:

- **real:** where they are at $t_1$;
- **ghost:** $p+\hat d+\varepsilon_k$, with $k=1..10$ residuals $\varepsilon_k$ drawn from forecasts on other matches, among forecasts of similar length.

The residuals matter because control is not linear: $E[C(X)]\ne C(E[X])$. A smooth mean forecast would differ from reality even with no effect at all.

The runner is removed from both scenes. Swapped defenders have zero velocity in both, since the ghost forecasts positions only. Team-mates are placed where their position and velocity at $t_0$ lead, so that real defenders gain no advantage from reacting to them.

With danger $w(s)$ on a 2 m grid (the last metre before the goal line is not covered):

$$V=100\,\frac{\sum_s w(s)\,C(s)}{\sum_s w(s)},\qquad \text{effect}=V_{real}-\frac1{10}\sum_{k}V_{ghost,k}$$

$w(s)$ is a Gaussian kernel mean (4 m) of SkillCorner's EPV at the start of possessions, made symmetric across the pitch. The unit is points of danger-weighted space.

## 7. Placebos

| Placebo | What it is | Effect, 20 matches |
|---|---|---|
| P1 | random moment, idle attacker, matched on own and ball position | 0.008 (-0.006 to 0.023) |
| P2 | same moment as a run, idle attacker over 25 m from any runner | -0.005 (-0.028 to 0.021) |
| P3 | same player, 4 s before his run | **-0.035 (-0.063 to -0.009)** |

The version of the estimator was chosen on placebos of 10 matches and confirmed on the other 10. P3 failed there too (-0.046, -0.076 to -0.017). We do not know the cause. We tested five explanations with new controls (criteria in `PLAN.md`, Phase 5a): position, keeping the ball, the moment, the player, and the noise of the ghost. None passes. Controls matched on position reproduce about 40% of the bias. The bias also changes with lead time (-0.010 six seconds before, -0.028 to 0.010).

Before reading any real run we fixed a second rule. If the bias $b$ is the same before and during the run, then

$$(\text{effect}+b)-(0+b)=\text{effect}$$

so the paired difference removes it. The equality of $b$ is an assumption, and the changes just described make it a fragile one. For any $b$ between 0 and the P3 value the estimate for all usable runs stays between -0.030 and 0.005, so it shows no gain. A more negative $b$ during runs could hide one.

**Result, runs not targeted:** paired 0.007 (-0.040 to 0.061), 953 runs; all usable runs minus the mean of P3, 0.005 (-0.025 to 0.039), 5,029 runs. The interval still contains zero with estimated positions included, without Auckland, with the start one second earlier, and for runs not received.

**By type,** intervals are at 99.5% because ten types are tested. Dropping off is negative (-0.22, -0.33 to -0.13). It holds against position-matched placebos but not in the paired comparison, so it is only suggestive. The positive value of cross receivers disappears against position-matched placebos. Those checks were added after seeing the map.

## 8. Positive control

Placebos ask for zero when nothing happens. This test asks for a response when something does. In the real scene of each usable run not targeted, a near defender at $q$ is moved by $d$ metres towards a point $a$ (never past it), or away from it:

$$q'=q\pm d\,\frac{a-q}{|a-q|},\qquad \text{response}=V(q')-V(q)$$

The ghost arm does not change, so the forecast noise cancels exactly. The standard error of the main estimate is $SE=(hi-lo)/3.92$. An effect is found with 80% power if it exceeds $(1.96+0.84)\,SE=2.8\,SE$, which is 0.072 points in the paired design and 0.045 in the secondary one.

| Displacement (paired design) | Response | 80% power at |
|---|---|---|
| nearest defender follows the runner, 2 m | 0.046 (0.029 to 0.062) | 3.2 m |
| all near defenders follow, 1 m | 0.115 (0.102 to 0.127) | 0.6 m |
| nearest defender pulled 2 m away from goal | -0.074 (-0.090 to -0.058) | wrong sign |
| nearest defender removed | 0.933 (0.874 to 1.002) | yes |

We had predicted a positive sign in the third row. It is negative because $w(s)$ is flat: 29% of the weight lies in the attacking team's own half, 38% between the halfway line and 36 m, 33% in the last 16 m. $w$ is the value of having the ball at $s$, and even harmless possession has some value. The space given near goal is outweighed by the space taken in midfield. By the rule fixed in `PLAN.md`, the null result is therefore uninformative about defenders pulled out of position. In the secondary design even 5 m of following by one defender (0.025) stays below what is detectable.

### Displacement of the defenders, in metres

Added after a review (`PLAN.md`, Phase 8). For a swapped defender with real position $q$, mean forecast $\hat q$ and runner at $a$ (all at $t_1$), the shift towards their own goal is $(q-\hat q)_x$ and the shift towards the runner is

$$(q-\hat q)\cdot\frac{a-\hat q}{|a-\hat q|}$$

averaged over the defenders of a window. Paired with P3, runs not targeted give 0.72 m (0.56 to 0.89) towards goal and 0.26 m (0.12 to 0.40) towards the runner. The defence moves although $V$ does not change. Two placebos are not zero for the second quantity (P1 0.29, P3 0.48 m), so only the paired value is quoted. The forecast close to a runner has never been checked: it was trained beyond 15 m, and placebos have no runner within 25 m.

### Weights that count only what a pass would add

Two replacements for $w$ were tried, in this order: $u_1(s)=\max(0,\,w(s)-w(b))$ with $b$ the ball, and $u_2(s)=w(s)$ inside the penalty area and 0 elsewhere. Both are divided by $\sum_s w(s)$, a constant. Both give a displaced defender the right sign. Neither passes: $u_1$ reaches 0.0164 where 0.0186 is needed and all its placebos are negative; $u_2$ reaches 0.0137 of 0.0226 and fails P2. By the rule in `PLAN.md`, real runs were not valued with them.

## 9. Sprints and physical profiles

A sprint is at least 7 consecutive frames above 25 km/h. Shares are ratios of sprint metres, with matches resampled. For the opponent test, let $q$ be the opponent nearest to the sprinter at the start and $q'$ the one nearest to a random team-mate who stays below 15 km/h. We compare how often each exceeds 20 km/h until one second after the sprint: 73% against 8%. The team-mate is slow by construction, so this control sits in quiet areas. The main control is therefore a random team-mate at any speed: 28%, a difference of 45 points (43 to 47).

The percentile of a player is their rank among players of the same position with at least 5 matches. Its range is the rank of $\bar x \pm 1.96\,cv\,\mu/\sqrt n$, where $\mu$ is the mean of the position, $n$ the number of matches and $cv$ the match-to-match variation in our 20 matches (`reports/phase6_match_noise.csv`). It treats the rest of the group as known, so it is a little narrow.

## 10. Teams

For a physical metric, the value of a team is $\sum_i n_i x_i / \sum_i n_i m_i$ over its outfield rows: $x_i$ is the mean per match, $m_i$ the mean minutes and $n_i$ the number of matches, scaled to 90 minutes. Runs are counted per 30 minutes with the ball and multiplied by 10 outfield players. The files hold only performances above 60 minutes.

The interval is $x \pm 1.96\,cv\,\bar x/\sqrt M$. Here $\bar x$ is the league mean, $M$ the minutes divided by 900 (23 to 29 matches) and $cv$ the match-to-match variation of a team around its own mean in our 20 matches, assumed equal for all teams. We recompute each ranking after comparing every row with the league mean of its position. The Spearman correlation between the two is below 0.8 for runs in behind, runs to attack a cross and support runs, and the app says so (`reports/phase7_team_checks.csv`).

Correlations with points are Pearson $r$ over 13 teams with Fisher intervals, $\tanh(\operatorname{atanh} r \pm 1.96/\sqrt{10})$. They treat the team values as exact.

## 11. Intervals

Rows from one match are not independent, so we resample matches. Draw 20 matches with replacement, recompute the statistic, repeat 4,000 times and take the 2.5% and 97.5% quantiles. Differences between models or groups use the same draws on both sides. With 20 matches these intervals are approximate, and probably a little narrow.
