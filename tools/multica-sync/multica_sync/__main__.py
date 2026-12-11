"""Allow ``python -m multica_sync`` from this directory."""

from __future__ import annotations

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
