"""The pinned target repository. The one place the base commit is recorded."""

from __future__ import annotations

from pathlib import Path

REPO_URL = "https://github.com/pallets/click.git"
CLICK_TAG = "8.5.1"
# Commit the 8.5.1 tag points to (not the annotated tag object's own hash).
BASE_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
DEFAULT_REPO = Path("click")  # clone location, relative to the project root
