"""Thin, testable wrapper around the ``multica`` CLI."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable

from .errors import MulticaError
from .models import NormalizedIssue

Runner = Callable[..., subprocess.CompletedProcess]


class MulticaClient:
    """All Multica writes used by the upsert stage.

    The CLI path comes from ``MULTICA_CLI_PATH`` (injected by the daemon in a
    task run) and falls back to ``multica`` on PATH for manual runs.
    """

    def __init__(self, cli_path: str | None = None, runner: Runner | None = None) -> None:
        self._cli_path = cli_path
        self._runner = runner or subprocess.run

    @property
    def cli_path(self) -> str:
        return self._cli_path or os.environ.get("MULTICA_CLI_PATH") or "multica"

    def find_by_external_id(self, external_id: str, project: str) -> dict | None:
        """Return the project issue whose metadata.external_id matches, if any.

        ``issue search`` does not populate metadata, so the idempotency lookup
        must use ``issue list --metadata``.
        """
        data = self._json(
            [
                "issue", "list",
                "--project", project,
                "--metadata", f"external_id={external_id}",
                # Done issues are listed by default, but cancelled ones are
                # hidden; a synced issue must stay idempotent in any status.
                "--include-closed",
                "--output", "json",
            ]
        )
        items = data.get("issues", []) if isinstance(data, dict) else data
        if not isinstance(items, list):
            raise MulticaError("issue list returned an unexpected payload")
        for item in items:
            metadata = item.get("metadata") or {}
            if metadata.get("external_id") == external_id:
                return item
        return None

    def create_issue(self, issue: NormalizedIssue, project: str) -> dict:
        description_path = self._write_description(issue.description)
        try:
            return self._json(
                [
                    "issue", "create",
                    "--title", issue.title,
                    "--description-file", str(description_path),
                    "--project", project,
                    "--priority", issue.priority,
                    "--status", "todo",
                    "--output", "json",
                ]
            )
        finally:
            description_path.unlink(missing_ok=True)

    def set_metadata(self, issue_id: str, key: str, value: str) -> None:
        self._json(
            [
                "issue", "metadata", "set", issue_id,
                "--key", key,
                "--type", "string",
                "--value", value,
                "--output", "json",
            ]
        )

    def _write_description(self, text: str) -> Path:
        """Write the description inside the working directory.

        ``issue create --description-file`` rejects paths outside the current
        working directory, so a system temp directory is not usable here.
        """
        fd, name = tempfile.mkstemp(
            prefix=".multica-sync-",
            suffix=".md",
            dir=os.getcwd(),
        )
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
        return Path(name)

    def _json(self, args: list[str]) -> Any:
        proc = self._runner(
            [self.cli_path] + args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            raise MulticaError(
                f"multica {' '.join(args[:2])} failed: {proc.stderr.strip()}"
            )
        stdout = (proc.stdout or "").strip()
        if not stdout:
            return {}
        try:
            return json.loads(stdout)
        except json.JSONDecodeError as exc:
            raise MulticaError(
                f"multica {' '.join(args[:2])} returned invalid JSON: {exc}"
            ) from exc
