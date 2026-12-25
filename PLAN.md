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
- **H3a (pitch control).** Time-to-intercept control predicts pass outcome better than distance alone. *Baseline:* logistic regression on distance. *Success:* lower leave-match-out log loss, interval of the difference excludes 0. Compare with xPass as a benchmark.
- **H3b (ghost defender).** A model trained on no-run windows predicts defender displacement at 1-2 s better than constant velocity. *Success:* lower leave-match-out error (m), interval of the difference excludes 0. Also report a constant-position and a damped-velocity baseline.
- **H3c (unserved value).** Unserved runs are associated with a positive change in danger-weighted control for team-mates, relative to the ghost. *Success:* interval excludes 0 AND placebo runs on random windows give an effect compatible with 0. A null is a publishable result.
- **Primary definition of unserved:** not targeted. Sensitivity: not received.
- **Main threats, to be handled before estimating:**
  1. *Selection of runs.* A run is logged only if the runner was a likely passing option. "No-run windows" can therefore contain unlogged fast movement: define them from tracking speed as well as from the event file.
  2. *Extrapolated defenders.* Extrapolated positions come from a model, so a "reaction" there may be an artefact. Headline estimate needs a detected-defender version (rule 6).
  3. *Ghost gap is not causal.* The gap also contains anything that differs between windows with and without runs (transition, ball zone, score). Match or adjust on these.
  4. *EPV surface.* EPV is SkillCorner's and exists only for ball possessions; the danger surface inherits that support.
  5. *Few clusters.* 20 matches, 7 with Auckland: match bootstrap plus a sensitivity without Auckland.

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
