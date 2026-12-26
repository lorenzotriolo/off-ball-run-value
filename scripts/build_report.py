"""report/report.html, with every number read from reports/, and report/report.pdf if a Chromium browser is found."""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pandas as pd

from offball.paths import REPORTS, ROOT

BROWSERS = ["msedge", "google-chrome", "chromium", "chrome", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]


def ci(r, d=3):
    return f"{r.lo:.{d}f} to {r.hi:.{d}f}"


def numbers() -> dict:
    read = lambda n: pd.read_csv(REPORTS / f"{n}.csv")  # noqa: E731
    c, g = read("phase3_run_cost").set_index("event_subtype"), read("phase3_ghost_gate").query("rows_used == 'detected' and h_s == 2").set_index("model")
    s, pc = pd.read_csv(REPORTS / "phase3_unserved_hi_share.csv", index_col=0), read("phase3_pitch_control").query("subset == 'all'").set_index("model")
    v = read("phase3b_value").query("case == 'not targeted (main)' and measure == 'effect_B'").set_index("contrast")
    p3 = read("phase3b_placebo").query("half == 'all' and measure == 'effect_B'").set_index("kind").loc["P3 same player 4 s before"]
    drop = read("phase3b_map").query("by == 'event_subtype'").set_index("group").loc["dropping_off"]
    a, b, t = v.loc["paired"], v.loc["all runs - P3"], s.loc["targeted"]
    return dict(runs=f"{c.runs.sum():,}", share=f"{t.share_not:.0%}", share_ci=f"{100 * t.lo:.0f}-{t.hi:.0%}", share_rec=f"{s.loc['received'].share_not:.0%}",
                overlap=f"{c.hi_metres['overlap']:.0f}", behind=f"{c.hi_metres['behind']:.0f}", short=f"{c.hi_metres['coming_short']:.1f}",
                g2=f"{g.error_m['ghost']:.2f}", cv2=f"{g.error_m['constant velocity']:.2f}", pc=f"{pc.log_loss['control']:.3f}", dist=f"{pc.log_loss['distance']:.3f}",
                n1=f"{int(a.n):,}", main=f"{a['mean']:+.3f}", main_ci=ci(a), n2=f"{int(b.n):,}", sec=f"{b['mean']:+.3f}", sec_ci=ci(b),
                p3=f"{p3['mean']:.3f}", p3_ci=ci(p3), drop=f"{drop['mean']:.3f} points, 99.5% interval {ci(drop)}")


if __name__ == "__main__":
    n = numbers()
    html = re.sub(r"\{([a-z0-9_]+)\}", lambda m: n[m[1]], (ROOT / "report/template.html").read_text(encoding="utf8"))
    page = ROOT / "report/report.html"
    page.write_text(html, encoding="utf8", newline="\n")
    exe = next((p for b in BROWSERS if (p := shutil.which(b) or (b if Path(b).exists() else None))), None)
    if exe is None:
        print("report.html written. PDF NOT rebuilt: no Chromium browser found; print report/report.html to PDF by hand.")
    else:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            subprocess.run([exe, "--headless", "--disable-gpu", f"--user-data-dir={profile}", "--no-pdf-header-footer",
                            f"--print-to-pdf={ROOT / 'report/report.pdf'}", page.as_uri()], check=True, capture_output=True, timeout=120)
        print("report.html and report.pdf written")
