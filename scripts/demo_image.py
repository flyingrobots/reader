"""Prepare a fresh Docker build context from Reader's synthetic static demo."""
import argparse
from pathlib import Path
import shutil

from reader_mcp.cli import main as reader


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("context", type=Path, help="New directory for the demo image context")
    args = parser.parse_args()
    context: Path = args.context.absolute()
    try:
        context.mkdir()
    except FileExistsError:
        parser.error("Context already exists. Choose a new directory.")
    reader(["demo", "--export-static", str(context / "site")])
    # Only a completed export gets a build recipe.
    shutil.copyfile(Path(__file__).with_name("demo.Dockerfile"), context / "Dockerfile")


if __name__ == "__main__":
    main()
