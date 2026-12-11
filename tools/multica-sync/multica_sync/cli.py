"""Command line entry point for the issue sync."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Sequence

from .adapters import available_sources, create_adapter
from .errors import SyncError
from .multica_client import MulticaClient
from .pipeline import run_sync


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="multica-sync",
        description="Sync provider issues into Multica with external_id idempotency.",
    )
    parser.add_argument(
        "--source",
        default="github",
        help=f"provider adapter (available: {', '.join(available_sources())})",
    )
    parser.add_argument("--repo", required=True, help="provider repository, e.g. owner/repo")
    parser.add_argument("--project", required=True, help="Multica project ID")
    parser.add_argument("--limit", type=int, default=20, help="max issues to fetch")
    parser.add_argument(
        "--state",
        default="open",
        choices=("open", "closed", "all"),
        help="provider issue state to fetch",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="read-only: fetch and report events without writing to Multica",
    )
    parser.add_argument(
        "--multica-cli",
        default=None,
        help="override the multica executable (default: MULTICA_CLI_PATH or PATH)",
    )
    return parser


def _emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        adapter = create_adapter(args.source, args.repo)
    except ValueError as exc:
        _emit({"ok": False, "error": str(exc)})
        return 1

    client = MulticaClient(cli_path=args.multica_cli)
    try:
        report = run_sync(
            adapter,
            client,
            args.project,
            limit=args.limit,
            state=args.state,
            dry_run=args.dry_run,
        )
    except SyncError as exc:
        _emit(
            {
                "ok": False,
                "source": args.source,
                "repo": args.repo,
                "error": str(exc),
            }
        )
        return 1

    _emit(report.to_dict())
    return 0 if not report.failed else 1


if __name__ == "__main__":
    sys.exit(main())
