"""Compare the tables of a fresh run with the committed ones: uv run python scripts/compare_reports.py <other repo>"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from offball.paths import REPORTS

other, worst = Path(sys.argv[1]) / "reports", []
assert other.resolve() != REPORTS.resolve(), "give the path of another copy of the repository"
for f in sorted(REPORTS.glob("*.csv")):
    a, b = pd.read_csv(f), pd.read_csv(other / f.name)
    assert list(a.columns) == list(b.columns) and len(a) == len(b), f"{f.name}: different shape"
    num = a.select_dtypes("number").columns
    assert a.drop(columns=num).astype(str).equals(b.drop(columns=num).astype(str)), f"{f.name}: different labels"
    x, y = a[num].to_numpy(float), b[num].to_numpy(float)
    assert (np.isnan(x) == np.isnan(y)).all(), f"{f.name}: different missing values"
    d = np.nanmax(np.abs(x - y), initial=0)
    worst.append((f.name, d, int((np.nan_to_num(x) != np.nan_to_num(y)).sum()), x.size))
t = pd.DataFrame(worst, columns=["table", "max_abs_difference", "cells_changed", "cells"])
print(t[t.cells_changed > 0].to_string(index=False) if t.cells_changed.any() else "all cells identical")
print(f"{len(t)} tables, {t.cells.sum()} numbers, {t.cells_changed.sum()} changed")
