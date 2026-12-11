"""Regression tests for the idempotency lookup command."""

from __future__ import annotations

import json
import unittest
from types import SimpleNamespace

from multica_sync.multica_client import MulticaClient

KEY = "github:owner/repo#1"


class FindByExternalIdTest(unittest.TestCase):
    def test_lookup_uses_metadata_filter_not_issue_search(self) -> None:
        captured: dict = {}

        def runner(cmd, **kwargs):
            captured["cmd"] = cmd
            payload = {
                "issues": [
                    {
                        "id": "issue-1",
                        "identifier": "DAYS-13",
                        "metadata": {"external_id": KEY},
                    }
                ]
            }
            return SimpleNamespace(
                returncode=0, stdout=json.dumps(payload), stderr=""
            )

        client = MulticaClient(cli_path="multica", runner=runner)
        found = client.find_by_external_id(KEY, "project-1")

        cmd = captured["cmd"]
        self.assertEqual(found["identifier"], "DAYS-13")
        self.assertIn("issue", cmd)
        self.assertIn("list", cmd)
        self.assertIn("--project", cmd)
        self.assertIn("project-1", cmd)
        self.assertIn("--metadata", cmd)
        self.assertIn(f"external_id={KEY}", cmd)
        self.assertIn("--include-closed", cmd)
        self.assertNotIn("search", cmd)

    def test_lookup_ignores_rows_with_a_different_external_id(self) -> None:
        def runner(cmd, **kwargs):
            payload = {
                "issues": [
                    {
                        "id": "decoy",
                        "identifier": "DAYS-12",
                        "metadata": {},
                    },
                    {
                        "id": "issue-1",
                        "identifier": "DAYS-13",
                        "metadata": {"external_id": KEY},
                    },
                ]
            }
            return SimpleNamespace(
                returncode=0, stdout=json.dumps(payload), stderr=""
            )

        client = MulticaClient(cli_path="multica", runner=runner)

        found = client.find_by_external_id(KEY, "project-1")

        self.assertEqual(found["id"], "issue-1")

    def test_lookup_returns_none_when_no_metadata_matches(self) -> None:
        def runner(cmd, **kwargs):
            payload = {
                "issues": [
                    {"id": "decoy", "metadata": {}, "title": KEY},
                ]
            }
            return SimpleNamespace(
                returncode=0, stdout=json.dumps(payload), stderr=""
            )

        client = MulticaClient(cli_path="multica", runner=runner)

        self.assertIsNone(client.find_by_external_id(KEY, "project-1"))


if __name__ == "__main__":
    unittest.main()
