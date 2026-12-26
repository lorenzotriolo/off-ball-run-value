# Off-Ball Run Value

**What is an unserved run worth?**

A forward sprints in behind and the pass goes elsewhere. The run cost energy, but event data barely records it. This project asks **what an off-ball run costs physically, and how much space it creates for team-mates when the runner is not served**. It uses 20 matches of [SkillCorner Open Data](https://github.com/SkillCorner/opendata) (A-League 2024/25).

## Main results

1. **Most of the effort goes unserved.** 59% of the metres above 20 km/h in logged off-ball runs (95% interval 57-62%) are in runs that no pass targeted. An overlap costs 17 m at that speed, a run in behind 12 m, coming short less than 2 m.
2. **We found no measurable average gain of space for team-mates.** Two seconds after an unserved run starts, the change is +0.007 points of danger-weighted space (-0.040 to 0.061). The average scene is worth about 40 points. If the bias of the method is the same before and during a run, an average gain above about 0.06 points is unlikely.
3. **The tools behind this answer were tested on unseen matches.** A "ghost" that forecasts defenders beats constant velocity in 20 of 20 matches (1.78 m against 2.35 m at two seconds). Pitch control predicts pass completion better than distance does (log loss 0.313 against 0.417).

![Effect of unserved runs and of placebo runs](reports/figures/3_effect.png)

This does not show that unserved runs are useless. It shows that this measure, on 20 matches, cannot tell their average effect on nearby defenders from zero.

**Read more:** [two-page paper](report/report.pdf) · [methods, with every formula](METHODS.md) · [animated runs](app/index.html) (download the file and open it in a browser)

## How it works

1. Rebuild speed and acceleration from positions at 10 frames per second.
2. Train a ghost: where does a defender go when nobody runs near him?
3. At each run, swap the defenders within 10 m of the runner for their ghosts. Everybody else stays in place.
4. Compare how much dangerous space the team-mates control in the two scenes.
5. Repeat where no run can have had an effect. These placebos should give zero.

## Limits

- **One of three placebos failed.** Four seconds before a run, the method already reads -0.035 points (-0.063 to -0.009). We then compared each run with the same player four seconds earlier. That rule was written after the failure, but before we looked at any real run.
- The comparison assumes the same bias before and during the run. This cannot be checked, and five attempts to explain the failed placebo did not find the cause. A stronger bias during runs could hide a gain.
- Only defenders within 10 m and only the first two seconds count. A run can also help by giving the passer one more option, which we do not measure.
- SkillCorner logs a run only if the runner was a likely passing option. Fast movements that nobody would have served are missing.
- Broadcast tracking sees 56% of positions in a typical match. The effect uses only defenders seen by the camera; including estimated positions does not change the conclusion.
- 20 matches, 7 of them with Auckland, are not a sample of the league. We publish no player ranking.
- The data are observational. We say "associated with", not "caused by".
- Pass targets, run types and possession value (EPV) come from SkillCorner's own models.

## Reproduce

You need [uv](https://docs.astral.sh/uv/), Git with [Git LFS](https://git-lfs.com), about 5 GB of disk and 6 GB of free memory.

```
uv run python scripts/run_all.py
```

This downloads the data (1.8 GB, fixed commit, checksums verified) and rebuilds every table, figure and the app. It takes about an hour on a laptop with an i5-1235U, 10 of them for the download. Use `--list` to see the steps and `--from "phase3b_value"` to restart from one. Tests: `uv run pytest`.

The paper is written in LaTeX. To rebuild its PDF, put [Tectonic](https://tectonic-typesetting.github.io) on the PATH or in `tools/tectonic/`. It downloads its LaTeX packages on first use. Without it, the run still writes `report/report.tex` and warns that the PDF was not rebuilt.

| Path | Content |
|---|---|
| `src/offball/` | kinematics, pitch control, ghost, run value, player model |
| `scripts/` | one script per step |
| `reports/` | every number, as CSV or JSON |
| `PLAN.md` | hypotheses and success criteria, written before each model, and a log of every change |
| `STATE.md` | results and open points |

## Closest prior work

[Chasing Shadows](https://lirias.kuleuven.be/retrieve/8549f17c-b284-4a3b-a756-a706897eca59) (Esposito, Cascioli and Angonese, 2026) detects decoy runs with thresholds and values the space left by the defender who follows. Here every logged run counts, the defender forecast is tested on unseen matches, placebo runs check the method, and the physical cost sits next to the value.

## Author and credit

[Lorenzo Triolo](https://lorenzotriolo.github.io/)

Code: MIT licence ([LICENSE](LICENSE)). Data: SkillCorner Open Data, MIT licence ([LICENSE-DATA.txt](LICENSE-DATA.txt)). `app/index.html` contains short excerpts of it.
