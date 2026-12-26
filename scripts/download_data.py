"""Fetch SkillCorner Open Data (MIT, 1.8 GB, Git LFS) at the commit this project was audited on, and verify checksums."""
import os
import subprocess
from pathlib import Path

URL, COMMIT = "https://github.com/SkillCorner/opendata", "4340d274572876239c154c90bc507a9b3250a656"
DEST = Path(__file__).resolve().parents[1] / "data/raw/opendata"


def git(*args: str, cwd: Path | None = None) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, env=os.environ | {"GIT_LFS_SKIP_SMUDGE": "1"})


if __name__ == "__main__":
    git("lfs", "version")
    if not (DEST / ".git").exists():
        DEST.parent.mkdir(parents=True, exist_ok=True)
        git("clone", "--quiet", URL, str(DEST))
    git("checkout", "--quiet", COMMIT, cwd=DEST)
    git("-c", "lfs.concurrenttransfers=10", "lfs", "pull", cwd=DEST)
    git("lfs", "fsck", cwd=DEST)
