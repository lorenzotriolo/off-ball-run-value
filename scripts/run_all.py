"""Regenerate every table and figure: uv run python scripts/run_all.py [--from STEP] [--list]

Steps run in order and any error stops the run. Times are printed; the whole run needs about 6 GB of free memory.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
STEPS = ["download_data", "audit_phase0", "run_coverage",
         "choose_smoothing", "build_data_layer", "gate_phase1a", "gate_phase1b",
         "phase2_match_variance", "phase2_fit anon full", "gate_phase2", "phase2_similarity", "phase2_archetypes", "phase2_archetypes_check",
         "phase3_run_cost", "phase3_pitch_control", "phase3_ghost_data", "phase3_ghost_fit detected", "phase3_ghost_fit all", "gate_phase3a",
         "phase3b_ghost_fit", "phase3b_effects placebo", "gate_phase3b", "phase3b_placebo_diagnosis",
         "phase3b_effects runs", "phase3b_effects runs_early", "phase3b_effects placebo_all_defenders",
         "phase3b_effects runs_all_defenders", "phase3b_value", "phase3b_type_check",
         "phase5_placebo_cause controls", "phase5_placebo_cause redraw", "phase5_placebo_verdict", "phase5_positive_control",
         "phase5c_gate", "phase6_sprints", "phase7_teams", "phase8_defender_shift",
         "figures", "build_app", "readme_animation", "paper_figures", "build_report"]

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--from", dest="first", choices=STEPS, default=STEPS[0])
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        sys.exit("\n".join(STEPS))
    t_all = time.time()
    for step in STEPS[STEPS.index(a.first):]:
        name, *args = step.split()
        t = time.time()
        print(f"\n=== {step}", flush=True)
        subprocess.run([sys.executable, "-X", "utf8", str(SCRIPTS / f"{name}.py"), *args], check=True)
        print(f"--- {step}: {time.time() - t:.0f} s", flush=True)
    print(f"\nAll done in {(time.time() - t_all) / 60:.0f} min")
