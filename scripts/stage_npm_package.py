"""Stage an npm package with the canonical Python sources."""

from argparse import ArgumentParser
from pathlib import Path
import shutil
import subprocess


ROOT = Path(__file__).resolve().parents[1]
NPM = Path("installers/npm")
PYTHON = Path("tzero")
NPM_PYTHON = NPM / "src" / "tzero"


def stage_package(destination: Path) -> None:
    tracked = subprocess.check_output(
        ["git", "ls-files", "-z", "--", NPM.as_posix(), PYTHON.as_posix()], cwd=ROOT
    ).decode("utf-8")
    package_files = []
    for entry in tracked.split("\0"):
        if not entry:
            continue
        source = Path(entry)
        if source.is_relative_to(NPM_PYTHON):
            continue
        if source.is_relative_to(PYTHON):
            target = Path("src") / source
        else:
            target = source.relative_to(NPM)
        package_files.append((source, target))

    destination.mkdir(parents=True)
    for source, target in package_files:
        output = destination / target
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / source, output)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="New staging directory")
    stage_package(parser.parse_args().destination)
