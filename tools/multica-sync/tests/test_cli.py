"""CLI smoke tests (no real gh / multica calls)."""

from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stdout
from unittest import mock

from multica_sync import cli

from .fakes import FakeAdapter, FakeMulticaClient


class CliTest(unittest.TestCase):
    def test_unknown_source_fails_with_clear_error(self) -> None:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = cli.main(
                ["--source", "gitee", "--repo", "owner/repo", "--project", "p"]
            )

        payload = json.loads(buffer.getvalue())
        self.assertEqual(code, 1)
        self.assertFalse(payload["ok"])
        self.assertIn("github", payload["error"])

    def test_dry_run_exits_zero_and_prints_unified_events(self) -> None:
        adapter = FakeAdapter(
            items=[{"number": 1, "title": "one", "body": "b"}]
        )
        client = FakeMulticaClient()
        buffer = io.StringIO()

        with mock.patch.object(cli, "create_adapter", return_value=adapter), \
                mock.patch.object(cli, "MulticaClient", return_value=client), \
                redirect_stdout(buffer):
            code = cli.main(
                [
                    "--repo", "owner/repo",
                    "--project", "p",
                    "--dry-run",
                ]
            )

        payload = json.loads(buffer.getvalue())
        self.assertEqual(code, 0)
        self.assertTrue(payload["dry_run"])
        self.assertEqual(payload["created"], [])
        self.assertEqual(len(payload["would_create"]), 1)
        self.assertEqual(len(payload["events"]), 1)
        self.assertEqual(client.issues, [])


if __name__ == "__main__":
    unittest.main()
