# Off-Ball Run Value

**What does a run without the ball cost, and what does it give the team when the pass goes elsewhere?**

[Lorenzo Triolo](https://lorenzotriolo.github.io/) · 20 matches, A-League 2024/25, [SkillCorner Open Data](https://github.com/SkillCorner/opendata) · [open the app](https://lorenzotriolo.github.io/off-ball-run-value/app/) · [two-page paper](report/report.pdf) · [every formula](METHODS.md) · [hypotheses, written first](PLAN.md)

![An overlap at real speed, then the forecast position of the nearby defenders](reports/figures/5_run.gif)

*Auckland FC against Wellington Phoenix. An Auckland midfielder releases the ball and overlaps; no pass is aimed at them. After two seconds the picture freezes: the squares show where our model expected the four nearest defenders to be without the run. This is the overlap closest to the median effect of its type, not the best-looking one.*

## The answer in three lines

1. **Most of the effort goes unserved.** Of all metres above 20 km/h in logged off-ball runs, 59% (95% interval 57 to 62%) belong to runs that no pass targeted. That is less surprising than it sounds: those are 65% of the runs. There is one ball and many runners. If we keep counting until each runner slows down, the share is 54%.
2. **We found no measurable average gain of space for team-mates.** The change is +0.007 points (-0.040 to 0.061), on a scale where an average scene is worth about 40. That is not evidence that such runs create nothing. Nearby defenders do move: they drop 0.72 m more than expected. And our own test shows that this measure cannot see a marker pulled out of position.
3. **Two of our own checks failed.** The first is the one just mentioned: when we move a defender away from goal by hand, the measure calls it a loss. The second: the method shows a small bias four seconds before a run starts, when it should show nothing. We changed the comparison because of it, looked for the cause, and did not find it. Both are explained below.

The work is as much about these checks as about the result. A metric for off-ball movement is easy to build and hard to trust.

## Why this is hard to measure

"That run opened up space" is a claim about something nobody saw: where the defenders would have been without it. Comparing the space before and after the run does not help, because the play moves on anyway. Defenders drop, the ball travels, team-mates shift.

So the project builds the missing scene:

1. **Forecast the defenders.** A model, the *ghost*, learns how defenders move when no runner is near them. It is always tested on matches it has never seen.
2. **Build two versions of the same moment**, two seconds after the run starts. In one, the defenders who were within 10 m of the runner stand where they really were. In the other, they stand where the ghost puts them. Everybody else is identical, and the runner is removed from both.
3. **Measure what team-mates control in each.** A point on the pitch belongs to whoever can reach it first. Points count more where possession is more dangerous.
4. **Take the difference.** That is the value of the run for the others, in points of danger-weighted space.
5. **Repeat it where nobody runs.** These placebos should return zero. If they do not, the method is measuring something other than runs.

$$\Delta = V_{\text{real}} - V_{\text{ghost}}, \qquad V = 100\,\frac{\sum_s \text{danger}(s)\,\text{control}(s)}{\sum_s \text{danger}(s)}$$

The runner is left out on purpose. How dangerous it would be to *serve* the runner is already covered by SkillCorner's xThreat. The open question is what the run does for everyone else.

## What a run costs

All logged runs, served or not. The cost starts when the player starts accelerating, not when the provider starts the clock. The main column stops where the provider ends the run. Many players are still above 20 km/h at that point, so the last column keeps counting until they slow down.

| Type of run | Runs | Metres above 20 km/h, per run | 95% interval | Until they slow down (95% interval) |
|---|---:|---:|---|---|
| Overlap | 301 | **17.0** | 15.6 to 18.6 | 18.6 (17.0 to 20.4) |
| Behind | 746 | **11.9** | 10.8 to 13.1 | 15.9 (14.6 to 17.4) |
| Underlap | 233 | **11.4** | 10.1 to 13.1 | 12.2 (10.7 to 14.1) |
| Cross receiver | 935 | **11.0** | 9.9 to 12.0 | 11.5 (10.4 to 12.5) |
| Run ahead of the ball | 2,714 | **6.9** | 6.5 to 7.4 | 8.8 (8.2 to 9.5) |
| Support | 1,651 | **6.4** | 5.7 to 7.0 | 7.6 (6.9 to 8.3) |
| Pulling wide | 644 | **4.3** | 3.5 to 5.1 | 4.9 (4.1 to 5.9) |
| Pulling into the half-space | 294 | **2.1** | 1.6 to 2.6 | 2.3 (1.7 to 2.9) |
| Dropping off | 1,097 | **2.0** | 1.7 to 2.4 | 2.0 (1.7 to 2.4) |
| Coming short | 1,273 | **1.6** | 1.4 to 1.9 | 1.8 (1.5 to 2.1) |

An overlap costs ten times as much high-speed running as coming short. Counting until the player slows down adds 19% to the total, most of all to runs in behind; the team still has the ball for 75% of that extra distance. For load planning the last column is the safer price. A game plan built on overlaps and runs in behind is therefore a physical decision as well as a tactical one. "Unserved" needs a definition too: 59% of these metres are in runs that were not *targeted*, and 69% in runs that did not *receive* the ball. We use the first throughout. A targeted run costs a little more on average, 7.5 m against 5.9 m, so unserved runs are not the most expensive ones.

## Can the tools be trusted?

Both models had to beat simple rivals on unseen matches before being used. The criterion was fixed in advance.

| Task | Simple rival | Our model | Difference (95% interval) | Matches won |
|---|---:|---:|---|---:|
| Where is a defender after 2 s? Mean error | 2.35 m, constant velocity | **1.78 m** | -0.57 (-0.59 to -0.55) | 20 of 20 |
| Is a pass completed? Log loss | 0.417, distance | **0.313** | -0.104 (-0.113 to -0.095) | 20 of 20 |

Two caveats. An error of 1.78 m is large for one action, so we never judge a single run or a single player. And SkillCorner's own pass model still beats ours on the passes it covers (0.256 against 0.289); ours is there because it can be computed for scenes that never happened.

## What unserved runs give team-mates

![Placebos and unserved runs with their intervals](reports/figures/3_effect.png)

Compared with the same player four seconds earlier, 953 unserved runs change the space of team-mates by **+0.007 points (-0.040 to 0.061)**. A second estimate on all 5,029 usable unserved runs gives +0.005 (-0.025 to 0.039). The answer stays compatible with zero when we include defenders outside the camera view, start one second earlier, or drop Auckland, who play in 7 of the 20 matches.

This is not proof that such runs are useless. How much it does say depends on the next test.

### Would we have seen an effect?

A null result is worth little if the instrument is blind. So we moved the real defenders by a known distance in the same 953 runs and ran the comparison again. To be detectable with 80% power, the average effect must reach 0.072 points.

| What we did to the defenders near the runner | Change in value | Detectable? |
|---|---:|---|
| Nearest one follows the runner, 2 m | +0.046 | no, it takes 3.2 m |
| All of them follow the runner, 1 m | +0.115 | yes, from 0.6 m |
| Nearest one steps out, 2 m away from goal | -0.074 | seen as a **loss** |
| Nearest one disappears | +0.933 | yes |

The third row surprised us. We had written down beforehand that a defender pulled out of position must be a gain, and it is not. The code is right; the measure is the reason. Its danger weights are too flat: 29% of them lie in the attacking team's own half. A defender who steps out leaves space near goal and takes more of it in midfield, and the sum is negative.

The rule we had fixed for this case is plain: **the null result is uninformative about space opened by pulling defenders out of position**, the classic decoy. What the measure does react to is the whole nearby defence shifting towards the runner. If the bias described below cancels, an average shift of more than about half a metre is unlikely.

This is a fault of the measure, not of the forecast or the data. So we tried two sharper ones: space more dangerous than where the ball is, and space in the penalty area only. Both now score a displaced defender as a gain, which confirms the diagnosis. Neither passed the full gate. The first reached 0.016 where 0.019 was needed, and its placebos were off zero; the second was less precise still. We had agreed to stop in that case, so **we never looked at what they say about real runs**.

### Defenders do move

A value close to zero can be read as "the defence did not react". It did. We added this check after a review of the finished project, with exploratory numbers already seen. It compares where the nearby defenders were with where the ghost expected them, in the same 953 pairs.

| Unserved runs, two seconds after the start | Metres more than expected (95% interval) |
|---|---:|
| Towards their own goal | **+0.72** (0.56 to 0.89) |
| Towards the runner | +0.26 (0.12 to 0.40) |

The first is positive in 20 matches of 20, and its direction follows the run. Against the average placebo, defenders drop 1.56 m more on runs in behind and step up 0.57 m when the attacker comes short. So runs go with a clear movement of the defence, and our measure of space does not turn it into value. The second row stays below the half metre mentioned above.

This is an association. It also rests on a forecast we could not check in this setting: the ghost learned from defenders more than 15 m from any runner, and in the placebos nobody runs within 25 m.

### Cost against value

![Cost and value by type of run](reports/figures/4_cost_value.png)

Intervals here are at 99.5%, because ten types are tested at once. Costly runs lean above zero, but only two types clear it, and we tried to break both:

- **Dropping off is negative**, -0.22 (-0.33 to -0.13). It survives a comparison with idle players in the same positions, but not the comparison with the same player four seconds earlier. We call it a lead, not a finding.
- **Attacking a cross looks positive**, +0.14 (0.01 to 0.27). The gain disappears against idle players in the same positions. We make no claim.

## The placebo that failed

Three placebos repeat the whole computation where no run can have had an effect.

| Placebo | Should be | Is |
|---|---:|---|
| Idle attacker, random moment | 0 | 0.008 (-0.006 to 0.023) |
| Idle attacker, far from a run in progress | 0 | -0.005 (-0.028 to 0.021) |
| **Same player, 4 s before their run** | **0** | **-0.035 (-0.063 to -0.009)** |

**What we did.** We stopped before computing any real run and wrote a new rule: compare each run with the same player four seconds earlier, so that a constant bias cancels out. Everything in the previous section follows that rule.

**Then we looked for the cause.** Five explanations were written down with a pass mark before testing: the positions on the pitch, the fact that the team keeps the ball, the moment, the player, and the noise in the ghost. None passed. One did pass at first; we drew its random controls again under a rule fixed beforehand, and it failed. Controls in the same positions reproduce about 40% of the bias. The rest is unexplained.

**What this means.** The bias is not constant, so cancelling it is less safe than we hoped. If the bias during a run lies anywhere between zero and the value above, the estimate for all usable runs stays between -0.030 and +0.005: no gain. If it is stronger than that, it could hide one.

## Sprint more, win more?

Tom Allen and colleagues found that sprint distance goes with league position in the Premier League, moderately ([r = 0.32](https://doi.org/10.1177/17479541251371004)), while in a later study its link with points was small and [running in possession went with fewer points](https://doi.org/10.5114/biolsport.2026.159531). Allen's advice to coaches is to ask when, where and for what they want players to sprint. Season totals cannot answer. We opened up 4,592 sprints.

- **Whose ball?** 50% of sprint metres come while the opponents have it. With their own team on the ball, centre forwards cover 65% of their sprint metres, centre backs 14%.
- **When?** Transitions fill 4% of possession time and 27% of sprint metres (21 to 33%).
- **What for?** 49% of the sprint metres in logged runs get no pass.
- **In behind?** Teams that make more of these runs tend to earn more points, [also after accounting for squad value](https://doi.org/10.1080/24748668.2026.2769732). Here a pass is aimed at 45% of them and 24% receive it, at 11.9 m above 20 km/h each.
- **"If my opponent runs, I run"?** In 73% of sprints the nearest opponent also goes above 20 km/h. Next to a random team-mate it happens in 28% of cases, and next to one who is not running in 8%. We cannot tell who follows whom.

Over the whole season, A-League teams that sprinted more finished with more points (r = 0.64, 0.14 to 0.88, 13 teams). For runs in behind the link is unclear (0.26, -0.34 to 0.71). Both intervals contain the Premier League value. With 13 teams, one season and three links checked, this describes a season. It does not show that sprinting wins.

## The app

**[Open the app](https://lorenzotriolo.github.io/off-ball-run-value/app/)**. It is one file, [`app/index.html`](app/index.html), and also works offline.

- **Sprints:** the section above, with maps by position.
- **Teams:** the 13 teams side by side on 23 measures: volume, bursts, running with and without the ball, and which runs they make. Each value has a 95% interval and each rank the places it could take.
- **Players:** physical profiles of 210 player seasons as pizza, radar or ranges, one against another, plus every metric for the whole position. Each percentile has a 95% range, because an average over a few matches is uncertain. There is no ranking.
- **Single runs:** 20 animated runs, with the forecast defenders.
- **Research:** the three Premier League studies, what each found and what this dataset adds.
- **Method:** every step in plain words, with the tests that failed. You can move the defenders on a real scene and watch pitch control react.

## Other things we tested

- **Do players keep a recognisable profile when they change role?** Somewhat. Given a player's profile in one role, their true profile in another ranks at the 63rd percentile (59 to 67), against 45 by chance. What carries over is mostly physical; movement is largely set by the role.
- **Are there player archetypes within a role?** Not that we can defend. Two of 20 clusterings passed a first rule narrowly and failed once we corrected for having tried 20. None is published.

## If you use this dataset

Things we learned the hard way, all checked in code:

- **The possession label in the tracking files names the wrong team in about 15% of logged runs.** Used naively, attackers and defenders swap places. We found it by drawing a frame, and recomputed everything. `offball.events.possession` rebuilds possession from the events.
- **Only 56% of positions are seen by the camera** in a typical match; the rest are estimated. Around runs it is better: 84% for the five defenders nearest to the runner.
- **Do not rescale event coordinates.** They are already in metres and match the tracking.
- **`psv99_top5` equals `psv99` for every player with five matches or fewer.** Their ratio measures appearances, not speed.
- **Logged runs are pre-selected.** A run is recorded only if the player was a likely passing option or received the ball. Sprints that nobody would have served are not in the data.

## What a club can use today

- **The cost table**, to put a physical price on patterns of play, with intervals.
- **Two questions for any provider's off-ball metric.** What does it return when nobody runs? What does it return when you move a defender yourself?
- **The design**, on a full season. Twenty matches cannot separate the run types; the same code on more matches might.

## Limits

- The data are observational. We say "associated with", never "caused by".
- Twenty matches are not a sample of the league. We publish no player ranking.
- The danger weights are flat, so space far from goal counts more than a coach would accept. This also affects the values by type of run.
- Only defenders within 10 m and only two seconds are measured. A run can also help by giving the passer one more option, or later in the move.
- Offside is ignored.
- Pass targets, run types and the danger surface come from SkillCorner's models. Their errors are inherited.

## Reproduce it

You need [uv](https://docs.astral.sh/uv/), Git with [Git LFS](https://git-lfs.com), about 5 GB of disk and 6 GB of free memory.

```
uv run python scripts/run_all.py
```

This downloads the data (1.8 GB, fixed commit, checksums verified) and rebuilds every table and figure, the paper and the app. It takes a little over an hour on a laptop with an i5-1235U. `--list` shows the steps, `--from phase3b_value` restarts from one, and `uv run pytest` runs the tests, including one that compares the numbers on this page with the tables.

Rebuilding from a clean clone on the same machine gave identical tables. Other systems have not been tried. If `uv` reports a certificate error, add `--native-tls` after `uv`. The PDF needs [Tectonic](https://tectonic-typesetting.github.io) on the PATH or in `tools/tectonic/`; without it the run writes the LaTeX source and says that the PDF was not rebuilt.

| Where | What |
|---|---|
| [`report/report.pdf`](report/report.pdf) | the study in two pages |
| [`METHODS.md`](METHODS.md) | every formula, derived step by step |
| [`PLAN.md`](PLAN.md) | hypotheses and pass marks, written before each model, and every later change |
| [`STATE.md`](STATE.md) | detailed results and open points |
| [`app/index.html`](app/index.html) | the app, built from [`app/src/`](app/src) |
| `src/offball/` | kinematics, possession, pitch control, ghost, run value, player model |
| `scripts/` | one script per step |
| `reports/` | every number, as CSV or JSON |

## Closest prior work

[Chasing Shadows: Detecting and Valuing Decoy Runs](https://lirias.kuleuven.be/handle/20.500.12942/798971) (Esposito, Cascioli and Angonese, 2026) selects decoy runs with thresholds and values the space left by the defender who follows. We take every logged run, test the defender forecast on unseen matches, check the method with placebos, and put the physical cost next to the value. The idea of a ghost defence comes from [Le et al. (2017)](https://authors.library.caltech.edu/records/74xh3-ysx85), and pitch control based on arrival times from Spearman et al. (2017).

## Licence and credit

Code: MIT ([LICENSE](LICENSE)). Data: SkillCorner Open Data, MIT ([LICENSE-DATA.txt](LICENSE-DATA.txt)). `app/index.html` and the animation contain short excerpts of the data. The final table comes from [Wikipedia](https://en.wikipedia.org/wiki/2024%E2%80%9325_A-League_Men).
