# Plan

Success criteria are fixed here before modelling. Changes are logged at the bottom with a reason.

## Phase 1: data layer
Fixed on 2026-12-25 after inspecting raw noise and orientation, before computing either gate.

- **Frame of reference.** Metres, origin at centre, home team attacks left to right in both periods. `attack_sign` (+1 home, -1 away) turns any row to its own team's attacking direction.
- **Segments.** Kinematics are computed inside unbroken runs of frames per player and period. A step faster than 12 m/s is a tracking jump and breaks the segment. Nothing is interpolated across gaps.
- **Smoothing.** Savitzky-Golay on x and y. Agreement with event `speed_avg` cannot rank filters (raw speed already matches it within 0.5%), so the window is chosen on synthetic runs with known speed and acceleration, using noise measured on detected positions. *Rule:* among windows with peak-speed bias below 1%, take the lowest acceleration RMSE. The gate correlation is not used.
- **Sanity check of the filter on real runs.** Mean run speed vs `speed_avg`: median ratio within 1%.
- **Gate a.** Median event-to-tracking distance at `frame_start` < 1 m. Also per match: p95, share above 1 m, and distance at lags of +/-5 frames (the minimum must be at lag 0). Less circular check: ball-to-player distance at the start of a possession.
- **Gate b.** m/min vs season aggregate, Spearman >= 0.8.
  - Players: outfield, >= 270 min in the 20 matches; only their appearances > 60 min, as in the aggregate.
  - *Primary estimate:* distance / time over observed frames. Expected bias is positive, because missing frames are mostly dead ball.
  - *Sensitivity:* straight-line distance across gaps / minutes played; TIP and OTIP versions.
  - Aggregate rows of a player are combined with weights `count_match` x minutes.
  - Intervals: bootstrap over players and over matches. Bias in m/min and %.

## Phase 2: season profiles
Fixed on 2026-12-26 after the literature search, before fitting anything.

**H2.** Physical, movement and passing profiles carry player signal beyond role and team.

**What the literature changes here**
- Decroos & Davis 2020 (Player Vectors, 10.1007/978-3-030-46133-1_34): validate a style profile by retrieving the same player in independent data; Manhattan beat Euclidean distance. We copy the test but across *roles* in one season, which is harder.
- Franks et al. 2016 (Meta-analytics, arXiv 1609.09830): discrimination = signal variance / (signal + sampling variance). Reported for every metric.
- Gregson et al. 2010 (10.1055/s-0030-1247546): match-to-match CV about 16% for HSR and 31% for sprint distance in 485 Premier League players, larger for central roles. External check on our between-match variance.
- Carling et al. 2016 (10.1080/02640414.2016.1176228): same question within one club, high variability; supports pooling the variance instead of estimating it per player.
- Hennig 2007 (10.1016/j.csda.2006.11.025): cluster-wise bootstrap Jaccard for archetypes. Only the bibliographic record was read; the 0.75 cut-off is the usual convention.

**Metrics (15), all recomputable per match from the 20 matches**
- Physical (5): m/min TIP, m/min OTIP, HSR metres TIP per 30 min TIP, HSR metres OTIP per 30 min OTIP, sprint metres per 90 min.
- Movement, count per 30 min TIP (7): behind; ahead of the ball; short (coming short + dropping off); support; cross receiver; wide (overlap + pulling wide); half-space (underlap + pulling half-space).
- Passing (3): attempted per 30 min TIP; line-breaking attempted per 30 min TIP; mean pass distance.
- Excluded: `hi` and `psv99_top5` (redundant), `timeto*` (missing not at random), acceleration counts (metric version unknown), PSV-99 (its per-match formula is not published, so its between-match variance cannot be estimated).

**Between-match variance.** From appearances > 60 min in the 20 matches: variance inside player x team x role, pooled by role. *Assumption:* it transfers to the season. *Checks:* our per-match metric must correlate with the aggregate (metrics below Spearman 0.6 are dropped, before the gate); CV of HSR and sprint next to Gregson.

**Model, per metric.** y_i = role + team + player + player-role + e_i, with e_i ~ N(0, sd_role^2 / matches_i). Half-normal priors on the SDs; the between-match SD has an informative prior from the step above. Metrics are fitted separately, so correlated noise between metrics is ignored (declared).

**Gate.** Players with rows in several roles. For each (row, other role), rank all candidate rows of that other role by Manhattan distance and find the same player.
- The gate uses an *anonymous* model without player effects. The full model pulls a player's rows together and would pass by construction.
- *Primary profile:* row deviations from role and team, shrunk. *Score:* mean percentile of the true match (0.5 = chance).
- *Pass:* 95% interval (bootstrap over players) above 0.5 AND permutation p < 0.05 with identities shuffled inside role pairs.
- *Also reported:* candidates restricted to team-mates; raw z-scores as baseline; deviations from role only; Euclidean; only rows with >= 3 matches; top-10 and MRR.

**Similarity.** Same role, rows with >= 5 matches, full model, team effect removed. For each posterior draw recompute the 10 nearest; report P(B in top 10 of A).

**Archetypes.** k-means inside each role, k = 2-5, rows >= 5 matches. Published only if every cluster has mean bootstrap Jaccard >= 0.75 AND the weakest cluster beats the 95th percentile of data simulated from a single Gaussian with the same covariance.

**Reliability.** Discrimination per metric at the median number of matches, plus split-half correlation in the 20 matches.

## Phase 3: value of movement
Part A (a-d: literature, cost, pitch control, ghost) fixed on 2026-12-26 before fitting. Part B (e, f: value, placebo, map) starts only if the ghost gate passes.

**a. What exists and what is different here**
- Llana et al. 2022 (arXiv 2204.02313): EPV gain across high-intensity runs, on and off the ball. No counterfactual for the defenders.
- Teranishi et al. 2022 (arXiv 2206.01899): compares an attacker's real movement with a predicted one to value chances created for team-mates.
- Esposito et al. 2026 (Chasing Shadows, OpenAlex W7250509431): detects decoy runs with thresholds and values the space left by one engaged defender. Its counterfactual is the median velocity of the defensive line plus a decaying personal residual; it names trajectory prediction models as future work.
- Le et al. 2017 (Data-driven ghosting): imitation learning of whole defences, on private data.
- Analytics Cup 2026 finalist Z. Cochran: decision making and route optimisation of off-ball runs, on this open data.
- *Difference in one sentence:* we value every logged run, served or not, against a defender forecast that is tested on unseen matches and on placebo runs, and we put its physical cost next to it, on public data.
- Fernandez & Bornn 2018 and Spearman's pass-probability papers were not readable through our sources; they are credited for the ideas, not checked line by line.

**b. Physical cost.** Per logged run. *Onset* = frame of minimum runner speed in the 2 s before the logged start (the log starts only above 15 km/h). From onset to run end: metres, metres >= 20 km/h, metres >= 25 km/h, peak speed, peak acceleration, duration. Implausible frames excluded from peaks. Means by type with match-bootstrap intervals; also on runs detected in >= 80% of frames.

**c. Pitch control (H3a).** Arrival time of player i at point s: t_i = r + |s - (p_i + v_i r)| / v_max. Ball arrival T = distance / ball speed. Control = A / (A + D) with A, D = sum over the team of exp(-beta * t_i), optionally with t_i replaced by max(t_i, T).
- Point s: targeted player moved forward by his velocity for T. Uses only information at the pass, for completed and failed passes alike (reception coordinates exist only for completed ones). The target of a failed pass is SkillCorner's inference.
- r, v_max, beta, ball speed and the max option: grid search on training matches only, leave-match-out.
- *Baseline:* logistic regression on distance. *Success:* lower log loss, 95% interval of the difference (match bootstrap) below 0. *Benchmark:* xPass, on the passes where it exists. Offside passes excluded.

**d. Ghost defender (H3b)**
- Unit: outfield defender at time t0 (one per second, attackers in possession), displacement after 1, 2 and 3 s. 3 s is exploratory.
- *No-run window:* no logged run by the attack AND no off-ball attacker at >= 15 km/h between t0 and t0 + h.
- *Inputs at t0 only:* defender position and velocity, role, ball position and velocity, median velocity of the other defenders, team shape, nearest attackers' and defenders' positions. **Attacker velocities are left out on purpose:** they would tell the ghost that a run is starting.
- Velocities use the last 0.7 s only. The smoothed `vx, vy` columns look 0.3 s ahead and must not enter a forecast.
- *Primary rows:* defender detected at t0 and at t0 + h. Extrapolated positions are SkillCorner's model, not observations. *Sensitivity:* all rows.
- *Model:* gradient boosting on the residual over constant velocity, fixed settings, no tuning. Ridge as a simpler check.
- *Baselines:* constant velocity (gate); constant position; damped velocity; line velocity with decaying residual (Esposito et al., but using the line velocity at t0, because its real future is unknown to a forecast).
- **Gate:** mean Euclidean error at 1 s and 2 s, leave-match-out, lower than constant velocity, 95% interval of the difference below 0. The best baseline is reported next to it.
- *Transfer check, decisive for part B:* the ghost is trained without runs and used with runs. In held-out windows with a logged run, compare error and mean bias for defenders > 25 m from every runner.

**e. Unserved value (H3c).** Fixed on 2026-12-26 before computing any value. *Hypothesis:* unserved runs are associated with a positive change in danger-weighted space controlled by the runner's team-mates.
- *Window:* t0 = logged start of the run, t1 = t0 + 2 s (a horizon that passed the ghost gate). Defender velocity at t0 may already contain part of the reaction, so the estimate leans towards zero. Sensitivity: t0 one second earlier.
- *Second ghost, the correction for the general shift:* same inputs and settings, trained only on defenders > 15 m from every runner, in windows with and without runs, plus two flags: "somebody runs in this window", "a logged run is in this window". It answers: where would this defender go if a run is on, but not near him? Assumption: the general shift is the same near and far from the runner, given the inputs.
- *Local effect:* only defenders within 10 m of the runner at t0 and detected at t0 and t1 are swapped, real against ghost. Everybody else is identical in the two arms. The runner is removed from both arms: we value space for team-mates only. Swapped defenders have zero velocity in both arms, because the ghost forecasts positions only.
- *Ghost as a distribution:* a mean forecast is smoother than reality and control is not linear, so the ghost arm averages 10 draws of forecast + real out-of-match residual (same decile of forecast length).
- *Value:* V = 100 x sum(danger x team-mates' control) / sum(danger), on a 2 m grid. Effect = V(real) - V(ghost), in percentage points of danger-weighted space. Danger = kernel average of SkillCorner's `possession_epv_for_start` by location, mirrored in y. Control = the function validated in 3c.
- *Two versions, chosen on placebos only:* (A) team-mates and ball where they really are at t1; (B) team-mates and ball from information at t0. A risks a bias: real defenders move together with real attackers, ghosts do not.
- *Placebos (nobody near is running):* P1 random windows, a non-running attacker matched on own and ball position to a real run; P2 same window as a real run, a non-running attacker > 25 m from every runner; P3 same runner 4 s before his run, if nobody within 25 m runs.
- *Blind order:* choose A or B on placebos of the 10 matches with the lowest ids; confirm on the other 10; only then compute real runs.
- *Gate:* P1 interval contains 0 (brief). A claim on value is made only if P2 and P3 contain 0 too. Intervals: match bootstrap. If a placebo fails, stop and diagnose.
- *Success of H3c:* interval of the mean effect of not-targeted runs above 0. Sensitivities: not received; t0 - 1 s; all defenders including extrapolated; without Auckland; ball still with the attack at t1.
- Threats: runs are pre-selected as passing options; the gap is an association, not a causal effect; danger inherits EPV's support; offside is ignored; only 20 matches, 7 with Auckland.

**f. Map** of cost and value by run type, role and phase.

## Phase 4: portfolio
README, `METHODS.md`, 2-page report, app with 2D run animations, minimal tests, one command to regenerate everything from a clean clone.

## Compute budget
Laptop CPU (10 cores / 12 threads), 24 GB RAM with about 6 GB free at audit time, no CUDA GPU. Consequences: stream tracking per match, at most 4 workers, tabular or small models for the ghost, no large neural networks.

## Extensions (propose after Phase 4, then wait)
Pressing coordination; small GNN receiver model (only if it beats logistic regression); body orientation case study.

## Change log
- Phase 0: outfield sample is 253 players (43 with >= 270 min), not 271 (48).
- Phase 0: event coordinates are already in metres and must not be rescaled before joining to tracking.
- Phase 0: gate 1a is weak evidence. In 10 of 20 matches events and tracking are identical by construction (median distance exactly 0 m). It tests orientation and synchronisation, not positional accuracy. Proposed addition: report p95 and the share above 1 m per match.
- Phase 1, smoothing test: the first synthetic profile (mono-exponential rise and decay) failed every window. It jumped to a deceleration of 6-11 m/s2 or more in one instant, which no player does, and counted rounding noise twice. Replaced by a smooth burst with peak acceleration 3 or 6 m/s2. The selection rule (peak-speed bias < 1%, then lowest acceleration RMSE) is unchanged.
- Phase 1, smoothing candidates: no quadratic filter met the 1% rule (best: 1.7% loss at 5 frames, a property of local quadratics at a speed peak). Cubic filters were added to the candidates instead of loosening the threshold.
- Phase 1, gate b: HSR and sprint (diagnostics, not the gate) were first divided by observed minutes, which inflated the bias to +30% and +45%. The aggregate divides by minutes played; now ours does too.
- Phase 1: frames above 10 m/s or 8 m/s2 are flagged `implausible`, not removed. Added after seeing smoothed speeds of 12-14 m/s; limits come from the league's best season PSV-99 (9.1 m/s). The gates do not use the flag.
- Phase 2, archetypes: bootstrap Jaccard with a no-cluster null replaces the adjusted Rand threshold; it judges each cluster and says what "stable" would look like with no clusters at all.
- Phase 2, model: the first anonymous fit used one signal SD on the raw scale for all roles. It gave `run_behind` a discrimination of 0.03 against a split-half of 0.68, because the true spread differs 20-fold between centre-backs and forwards. Metrics are now in units of their role's SD (raw z-score baseline too). Changed before the gate was run. Chains lengthened because one R-hat was 1.07.
- Phase 2, data: two season rows whose only match failed SkillCorner's quality check are dropped (383 rows remain); the match count behind event metrics is `performance_included_count`.
- Phase 2, gate: added a second permutation that swaps identities only among rows with a similar number of matches, because shrinkage makes rows with few matches look alike. Added after the first pass; the conclusion did not change.
- Phase 2, archetypes: the pre-set rule ignored that 20 (role, k) pairs are tried. The two solutions that passed narrowly were re-tested with 1,000 null simulations against 0.05/20. Neither survives, so none is published.
- Phase 3b, onset: "minimum speed in the previous 2 s" sat almost always at the 2 s limit (median 1.9 s). Replaced by walking back only while speed keeps falling (0.3 m/s tolerance, same 2 s limit). Changed before the ghost was fitted. High-intensity metres and peak speed barely depend on it; duration and total metres do.
- Phase 3c, grid: the first grid put reaction time, maximum speed and ball speed at its edge, so it was widened once (still chosen on training matches only). beta stays at its upper edge (6), worth 0.001 in log loss.
- Phase 3d, result that constrains part B: in windows with a logged run, defenders > 25 m from every runner also drop 0.25 m more than the ghost expects at 2 s (0.72 m within 10 m). The raw ghost gap therefore mixes the run with a general shift: windows without runs are calmer by selection. Part B must not use the raw gap alone. The design of the correction is to be fixed here before any value is computed.
- Phase 3e, gate result (2026-12-26): **not passed in full.** Version B was chosen on the first 10 matches. On the other 10, P1 (+0.011, -0.008 to 0.034) and P2 (-0.052, -0.099 to 0.001) contain 0; P3 does not (-0.039, -0.071 to -0.003). Real runs were not computed. Diagnosis on placebos only (`scripts/phase3b_placebo_diagnosis.py`): on all 20 matches P3 contains 0 (-0.023, -0.052 to 0.007), and so does the interval corrected for three placebos (-0.077 to 0.004). But P2 and P3 pooled are negative in the confirmation half (-0.045, -0.068 to -0.017), so chance alone is not a safe explanation. Working conclusion: near moments with runs, the ghost arm may understate defenders by some hundredths of a point. The rule is not relaxed after the fact.
- Phase 3, bug found while drawing a frame: the tracking possession label contradicts the runner's team in about 15% of runs. Replaced by phases + runs + possession events; both ghosts, both gates and all placebos rerun. The figures of the two entries above are superseded: far defenders 0.29 m, near 1.08 m; P1 0.000 (-0.016 to 0.021), P2 0.007 (-0.037 to 0.052), P3 -0.046 (-0.076 to -0.017). P3 now fails on all 20 matches and after correction for three placebos, so chance is not a good explanation. Real runs still not computed.
- **Phase 3e, second plan, written after the P3 failure and before reading any real run (2026-12-26).** The estimator (version B) is unchanged. Everything below must be reported as "decided after a failed placebo".
  - *Primary:* not-targeted runs whose P3 window exists. Paired difference = effect of the run - effect of the same player 4 s earlier. Match bootstrap. H3c holds if the 95% interval is above 0. An interval below 0 is reported as evidence against it; an interval containing 0 as inconclusive.
  - *Assumption:* the bias seen 4 s before is the same during the run. It cannot be tested.
  - *Representativeness:* P3 exists for few runs. Secondary estimate on all not-targeted runs: mean effect - mean P3 effect, both resampled together by match. Primary and secondary must agree in sign, otherwise no claim.
  - *Secondary measure:* the same effect without danger weights, in m2 controlled by team-mates. It separates "no space" from "space in harmless places".
  - *Sensitivities, same contrast:* not received; targeted runs; t0 one second earlier; extrapolated defenders included (runs and placebos); without Auckland; ball kept at t1.
  - *Map:* per run type, mean effect minus mean P3, against high-intensity metres. Raw, and adjusted by linear regression for ball x, defenders ahead, phase and score. Ten types: intervals at 99.5% (Bonferroni) decide which types differ from 0. By role and phase: descriptive.
- Phase 3e, outcome of the second plan: primary 0.007 (-0.040 to 0.061), secondary 0.005 (-0.025 to 0.039): inconclusive around zero, H3c not supported. The per-type checks against position-matched P1 were added after seeing the map and are labelled post hoc.

# Phase 5a: why does placebo P3 miss zero? (written 2026-12-26, before computing any of the controls below)

**What is already known.** P3 = -0.035 (-0.063 to -0.009), 1,645 usable windows, seen in both halves of the matches. The first diagnosis showed that random windows (P1) read +0.040 when the team loses the ball within 4 s and -0.002 when it keeps it. H2 below was suggested by that table, so it is not a fresh idea tested on fresh data. P1 is matched to the state at the start of runs, not to the state 4 s earlier.

**Rule.** Only placebo windows are computed. The effect of real runs is not recomputed and the main result is not changed by anything found here.

**Hypotheses, as a ladder.** Each step adds one property of P3. Controls are idle attackers with nobody running within 25 m, exactly as in P1, three per P3 window, matched on own position and ball position.
- *H1, state.* The bias belongs to the positions where P3 windows happen. Control C1: matched to the P3 state.
- *H2, selection on the future.* P3 exists only if the team still has the ball 4 s later. Control C2: as C1, and the same team has the ball at t0 + 4 s.
- *H3, moment.* Something about the moments before runs, for every attacker. O: other idle attackers at the same t0 as P3, compared with their own C2-type controls (M).
- *H4, player.* Something about the player who will run: P3 - C2 differs from 0 while O - M does not.
- *H5, noise.* Ghost draws use one residual pool. If defenders before a run are more predictable than the pool, the ghost arm is too noisy and the value is biased because control is not linear. Test: P3 again without residual draws. With d = effect(no noise) - effect(noise) and q = observed / drawn mean squared residual, the bias is about -(1 - q) d.
- *Lead time (descriptive).* The same placebo 6 s before the run. A bias caused by early reactions to the run should shrink; one caused by the situation should not.

**Decision.** Match bootstrap, 95%, same draws on both sides of a difference.
- H1 or H2 explains P3 if its control has an interval below 0, its point estimate is at least half of P3, and P3 minus the control contains 0. Same sign in both halves of the matches.
- H3 or H4 is supported if the corresponding difference excludes 0, with the same sign in both halves.
- H5 explains P3 if the implied bias is at least half of P3 with the same sign.
- If nothing passes, the cause stays unknown and is reported so. Five hypotheses are tested, so a single narrow pass is called suggestive.

**Consequence.** If a cause is found, the assumption behind the paired comparison (same bias before and during the run) is reviewed in words. Any corrected estimate of real runs needs its own plan first.

**Added after the first pass (2026-12-26).** By the rule, H1 passes (C1 -0.024) and H4 passes narrowly (-0.040, -0.075 to -0.002). They do not fit together well, and C2 is less negative than C1, the opposite of the P1 table that suggested H2. Controls are random draws, so C1 and C2 are drawn again with two new seeds. *Rule fixed before the redraw:* H1 is kept only if it passes again on the new draws alone, against the same P3 windows. H4 uses O and M, which have one possible draw per window or are far fewer; it stays "suggestive" at best.

**Outcome (2026-12-26).** The redraw rejects H1: C1 is -0.013 (-0.026 to 0.000) and P3 - C1 no longer contains 0 (-0.023, -0.049 to -0.002). H2, H3 and H5 fail. H4 passes once (-0.040, -0.075 to -0.002) and misses on the new controls (-0.036, -0.074 to 0.002). **The cause stays unknown.** See STATE.md, Phase 5a.

# Phase 5b: positive control. Would the method see an effect if there were one? (written 2026-12-26, before computing)

**Gap.** The placebos test whether the method returns zero when nothing happens. Nothing so far tests whether it returns something when something happens. Without that, "no measurable gain" could mean a blind instrument.

**Test.** In the real scene of every usable not-targeted run, near defenders are moved by a known distance d and the value is computed again. Ghosts, noise draws, team-mates and the P3 arm stay untouched. The response is the mean change of value; it is exact, without forecast noise. The runner stays removed, as in the main analysis.
- *S1 follow:* the nearest defender is moved d metres towards the runner's position at t1 (not beyond it). This is the usual story of a decoy run.
- *S2 follow, all:* every swapped defender does the same.
- *S3 pulled out:* the nearest defender is moved d metres away from the centre of their own goal.
- *S4 removed:* the nearest defender disappears. This is the ceiling for one defender.
- d = 1, 2, 3, 5 m.

**What we expect.** S3 and S4 must be positive by construction, or the code is wrong. The sign of S1 is open: following a run in behind also brings the defender closer to dangerous space.

**Criterion.** Standard errors come from the published intervals: SE = (hi - lo) / 3.92. An effect is detectable with 80% power if it exceeds 2.8 SE. The method is called *sensitive* if S3 at d = 2 m or less is detectable in the primary (paired) design. 2 m is chosen because defenders near a run were seen to retreat about 1 m more than expected (Phase 3A) and the ghost misses by 1.8 m. S1 is reported by the same rule. The distances at 80% power, and the distances matching the upper bound of the primary interval, are found by linear interpolation.
- If S3 passes and S1 passes: the null result speaks about dragged defenders, up to the distance found.
- If S3 passes and S1 does not: the method sees displaced defenders, but following the runner is not worth much to team-mates in this measure, or is too small to see here. Say so.
- If S3 fails: the null is uninformative, and README and paper must say it.

**End to end.** The paired estimate is recomputed with S1 and S3 at 2 m injected in the runs.

**Outcome (2026-12-26).** *The method is not sensitive by this criterion: S3 has the wrong sign.* Pulling the nearest defender 2 m away from goal gives -0.074 points (paired sample), not a gain. We checked for a bug first. The geometry is right: in a synthetic scene, counting only the last 22 m, the same move is a gain, and S4 is positive. The prediction "positive by construction" was wrong, because the danger surface is flat: 29% of its weight lies in the attacking team's own half. A defender who steps out gives space near goal and takes more of it in midfield. S1 is not detectable at 2 m either (0.046 against 0.072 needed); it would take 3.2 m. S2 is detectable from 0.6 m, S4 easily. By the rule above, the null is uninformative about space opened by displaced defenders, and README, paper and STATE say so. The response to S2 is reported as a description of what the measure does react to; it was not a way to pass.

# Phase 5c: a measure that counts only what a pass would add (written 2026-12-26, before computing)

**Status.** This is a second measure, designed after the first gave a null and failed its positive control. It is labelled so wherever it appears. Only the danger weights change; ghosts, noise draws, windows and control model are the same.

**Weights.** w(s) is the danger surface already used, b the ball position at t0. Two candidates, tried in this order; the first that passes is used, and the second is not looked at if the first passes.
- *G1 gain over the ball:* u(s) = max(0, w(s) - w(b)).
- *G2 penalty area:* u(s) = w(s) inside the penalty area under attack, 0 elsewhere.

Value = 100 * sum u(s) C(s) / sum w(s). The denominator is fixed, so scenes with much to gain count more, and there is no division by a number close to zero.

**Gate, in this order, before any effect of a real run is printed.**
1. *Positive control.* Nearest defender pulled 2 m away from goal (S3) in the paired sample: response >= 2.8 SE. The SE comes from the paired estimate, whose script prints the SE only, never the mean. Removal (S4) must be positive. S1 and S2 are reported.
2. *Placebos.* P1, P2 and P3 must each contain zero at 95%. P3 failed for the first measure; here a failure is a failure, with no new rule.

**If a candidate passes:** same two contrasts as Phase 3B (paired 953 runs, primary; all usable runs minus the mean of P3, secondary), not targeted runs. "Runs gain space" is claimed only if both intervals are above zero. Types at 99.5%, only as a description. Sensitivities: estimated defenders included, without Auckland.
**If neither passes:** no value for real runs is reported with these measures. The project keeps the answer it has, and says that two further measures were tried.

**Outcome (2026-12-26).** *Neither candidate passes, so no effect of real runs was computed with them.* G1 now gives a pulled-out defender the right sign (0.0164, 0.0129 to 0.0203, at 2 m) but needs 0.0186, and all three placebos are below zero. G2 has the right sign too (0.0137 against 0.0226 needed) and fails P2 (-0.0119, -0.0188 to -0.0055). The diagnosis of Phase 5b was right: flat weights caused the wrong sign. What is missing now is precision and a forecast without bias near goal.

# Phase 6: when, where and for what do players sprint? (written 2026-12-26, before computing)

**Origin.** A post by Tom Allen on two of his papers. *Is it as simple as run more, win more?* (Allen et al. 2025, 3,379 Premier League matches): sprint distance and final position rs = 0.32, home and away running r = 0.68-0.75. *Possession in motion* (Allen et al. 2026, 1,675 matches): sprint distance and points r = 0.25, possession r = 0.74, running per minute in possession r = -0.22 to -0.57. Allen asks coaches when, where and for what they want sprints. Season totals cannot say. Tracking and events can describe it. Twenty matches cannot test whether sprinting wins, and we do not try to: the winner minus loser difference is shown with its interval, as context only.

**Sprint.** At least 0.7 s in a row above 25 km/h, on frames without tracking errors, outfield players. Possession from the events (never the tracking label). Everything is repeated on sprints detected by the camera for at least 80% of frames.

**Description (no test).** Share of sprint metres by possession (own, opponent, no team), by phase of play, by third; share of in-possession sprint metres inside a logged off-ball run, by run type and served or not. Match bootstrap intervals.

**H6 "if my opponent runs, I run".** For each sprint, take the nearest outfield opponent at its start. Does this opponent exceed 20 km/h between the start and one second after the end? *Control:* at the same moment, a random team-mate of the sprinter who stays below 15 km/h in that window, and the opponent nearest to them (not the same opponent). *Criterion:* the difference in shares has a 95% match-bootstrap interval above zero. We also report the same for sprints with and without the ball in the team.

**Profiles in the app.** Season averages from the SkillCorner file, percentiles inside the position group, at least 5 matches. No league table. A season average of a few matches is noisy, so each percentile carries a 95% range: the average plus or minus 1.96 times the match-to-match SD over the square root of the matches, read on the same scale. The SD is estimated from our own tracking in the 20 matches (pooled within player, as a coefficient of variation per role). Metrics whose range covers most of the scale are shown as such, not hidden.

**Outcome (2026-12-26).** *H6 passes.* The nearest opponent exceeds 20 km/h in 73% of sprints, against 8% for the control: +64 points (63 to 66). Seen by the camera only: +61 (57 to 63). The control team-mate is slow by definition, so this shows that fast opponents are found next to sprinters, not who follows whom. After the first run and before the app was built, three definitions were corrected: sprint metres per observed minute in the match comparison (gaps in the footage hit both teams), and the thresholds for accelerations (8 frames) and peak speed (99.9th percentile), so that our counts resemble the season file. The last two only affect the ranges of the profiles. A table of runs by type (per match, targeted, received) was added after reading Allen et al. 2026b on runs in behind.

# Phase 7: teams, and an app that explains itself
Fixed on 2026-12-26 before computing any team number.

**Team profiles.** Descriptive, from the season files, so they rest on about 23 to 29 matches per team and not on our 20.
- *Physical value of a team:* total over its rows / total minutes, with weights `count_match` x minutes. Read as "per outfield player". Only performances above 60 minutes are in the files, so substitutes are missing.
- *Runs of a team:* runs per 30 minutes with the ball, weighted by `performance_count` x minutes with the ball, times 10 outfield players.
- *Interval:* value +/- 1.96 x cv x league mean / sqrt(matches), where matches = minutes / 900 and cv is the match-to-match variation of a *team* around its own mean in our 20 matches (40 team-matches, 27 degrees of freedom). It assumes that this variation is the same for all teams.
- *Position in the league* is shown as a rank from 1 to 13, with the ranks reached at the two ends of the interval. Higher means more, not better.
- *Check on roles:* the same ranking after comparing each row with the league mean of its position. If Spearman between the two is below 0.8 for a metric, the app says so.

**H7, exploratory: does the A-League look like the Premier League studies?** Pearson r over 13 teams between final points and (a) sprint metres per 90, (b) runs in behind per 30 minutes with the ball, (c) share of possession, the three quantities in Allen et al. 2025, 2026 and 2026b. Fisher 95% interval. With 13 teams only |r| above 0.55 differs from zero, so *no outcome confirms or refutes those studies*; we only say whether the interval contains their value. No other metric is tested against points. Table: regular season, 26 matches (Wikipedia, from the A-Leagues ladder). The season files probably include finals.

**App.** Landing page, Teams, Research and Method are added. The demo of pitch control on the Method page must match the Python code within 0.01 points on a real scene (test).

*Correction before any result:* runs are weighted by `performance_included_count`, not `performance_count`. SkillCorner leaves some matches out of its averages, and two rows (one match each) have no value at all; they are dropped.

**Outcome (2026-12-26).**
- Teams rest on 23.2 to 29.0 matches. The order by position is sensitive (Spearman below 0.8) for runs in behind (0.79), runs to attack a cross (0.65) and support (0.80 rounded, 0.797).
- H7: sprint metres and points r = 0.64 (0.14 to 0.88); runs in behind 0.26 (-0.34 to 0.71); possession 0.55 (-0.00 to 0.84). All three intervals contain the Premier League value. Only the first excludes zero, one of three tests on 13 teams: nothing is confirmed or refuted.
- App: the browser version of pitch control matches Python on a real scene (`tests/test_app.py`). The scene in the demo was chosen because it shows the flaw of the measure clearly, and the page says so.

# Phase 8: corrections after a critical review (written 2026-12-30)

**Status.** These three points come from a review of the finished project. Exploratory numbers for all three had been seen before this text was written, so nothing here is a blind test. The estimator of Phase 3B, its rule and its result do not change.

**a. Cost of a run beyond the logged end.** Phase 3a stops at SkillCorner's end of the run, even when the player is still above 20 km/h. *Added quantity:* metres above 20 km/h from the onset until the player first drops below 20 km/h after the logged end. It stops at a gap in the tracking and at the start of the same player's next logged run, so nothing is counted twice. Match bootstrap, as before. *Both* values are published: the logged one stays the main column, because the rest of the project (map, figures, app) is built on it; the second is a fuller price. We also report how much of the added distance is covered while the team still has the ball, since the player may be running for another reason. The unserved share is given under both definitions.

**b. Do the defenders near a run move at all?** Phase 3B only turns positions into value. *Added description:* real minus forecast position of the swapped defenders, 2 s after t0, in metres, (i) towards their own goal and (ii) towards the runner's position at t0 + 2 s, along the line from the forecast. Same windows, same ghost (without noise draws), same paired contrast with P3 as the main result; by type against the mean of P3 with 99.5% intervals. The mean displacement towards goal must equal the one stored by Phase 3B. No pass mark: it is a description, reported whatever it says. *Limits to state next to it:* association only; the ghost learnt from defenders more than 15 m from any runner, and placebos have no runner within 25 m, so the forecast close to a runner has never been checked.

**c. Control for "if my opponent runs, I run" (H6).** The control team-mate was chosen among those who *stay* below 15 km/h, which selects on the future and favours quiet areas. *New main control:* a random outfield team-mate, whatever their speed, and the opponent nearest to them (not the same opponent). The old control is kept as the extreme case. Same sprints for both. *Criterion unchanged:* 95% interval of the difference above zero.

**Correction to (a), after a first run.** Stopping at the *logged* start of the next run still counted some metres twice, because the cost of that run begins at its onset, up to 2 s earlier. The tail now stops at the onset of the next run. The effect is below 0.1 m for every type; both versions were seen.

**Outcome (2026-12-30).**
- *a.* Counting until the player slows down adds 19% (75% of it with the team still on the ball). Overlap 18.6 m instead of 17.0, behind 15.9 instead of 11.9; the order of the types does not change. Unserved share 54% (52 to 57) instead of 59%.
- *b.* Paired, not targeted: nearby defenders are 0.72 m (0.56 to 0.89) closer to their own goal than forecast and 0.26 m (0.12 to 0.40) closer to the runner. By type the direction follows the run: behind +1.56 m, coming short -0.57, dropping off -1.05. Two placebos are not zero in the second measure (P1 0.29, P3 0.48), so its raw value must not be quoted.
- *c.* The new control reads 28%, the old one 8%. H6 still passes: +45 points (43 to 47) instead of +64.
