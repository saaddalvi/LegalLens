"""Build the backend's Docker image, and optionally push it to a registry for Railway to run.

    python scripts/deploy_image.py IMAGE          # only build, touch nothing remote
    python scripts/deploy_image.py IMAGE --push   # also push it (needs `docker login`)

IMAGE is a full tagged name such as ghcr.io/you/legallens-api:20261220-1200.

The built Corpus (`data/chroma`) is gitignored, so a host cannot build the image from the
repository. It is built here, with the Corpus in it, and the host pulls the result.

Secrets are not handled here and are never in the image: set them in the host's settings.
"""

import argparse
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR / "src"))

# Railway runs x86; without this an Apple Silicon machine would build an image it cannot run.
PLATFORM = "linux/amd64"


def check_corpus(store: Path) -> int:
    """Count the built Corpus's Provisions; refuse one that is missing or only the sample."""
    from legallens.core.embeddings import VoyageEmbedder
    from legallens.law.corpus import Corpus
    from legallens.main import is_fixture_corpus

    if not (store / "chroma.sqlite3").exists():
        sys.exit(
            f"No built Corpus at {store}. Run `python -m legallens.build_corpus` first."
        )
    corpus = Corpus(store, VoyageEmbedder())  # counting makes no API call
    count = corpus.count()
    if count == 0 or is_fixture_corpus(corpus):
        sys.exit(
            f"The Corpus at {store} is empty or only the sample fixture; not shipping it."
        )
    return count


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("image", help="full tagged name, e.g. ghcr.io/you/legallens-api:v1")
    ap.add_argument("--push", action="store_true", help="push the image after building")
    args = ap.parse_args()
    # The Dockerfile copies the Corpus from here, so this is the one to check.
    count = check_corpus(BACKEND_DIR / "data" / "chroma")
    print(f"Building {args.image} with {count} Provisions")
    build = ["docker", "build", "--platform", PLATFORM, "-t", args.image]
    for command in [build + [str(BACKEND_DIR)]] + (
        [["docker", "push", args.image]] if args.push else []
    ):
        if subprocess.run(command, check=False).returncode:
            sys.exit(f"`docker {command[1]}` failed; see its output above.")
    if not args.push:
        print("Nothing was pushed. Add --push to push.")


if __name__ == "__main__":
    main()
