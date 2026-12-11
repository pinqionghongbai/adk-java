"""End-to-end tests of fetch -> normalize -> upsert with in-memory doubles."""

from __future__ import annotations

import unittest

from multica_sync.errors import FetchError
from multica_sync.models import (
    ACTION_CREATED,
    ACTION_SKIPPED,
    ACTION_WOULD_CREATE,
)
from multica_sync.pipeline import run_sync

from .fakes import FakeAdapter, FakeMulticaClient

PROJECT = "project-1"
NOW = "2026-12-11T08:00:00+00:00"
ITEMS = [
    {
        "number": 1,
        "title": "[fake] #1",
        "body": "first",
        "priority": "high",
        "labels": ("bug",),
        "url": "https://example.test/1",
        "updated_at": "2026-12-11T00:00:00Z",
    },
    {
        "number": 2,
        "title": "[fake] #2",
        "body": "second",
        "priority": "medium",
        "labels": ("feature",),
        "url": "https://example.test/2",
        "updated_at": "2026-12-11T00:01:00Z",
    },
]


class PipelineTest(unittest.TestCase):
    def test_second_run_reports_no_created(self) -> None:
        adapter = FakeAdapter(items=ITEMS)
        client = FakeMulticaClient()

        first = run_sync(
            adapter, client, PROJECT, limit=20, dry_run=False, now=NOW
        )
        second = run_sync(
            adapter, client, PROJECT, limit=20, dry_run=False, now=NOW
        )

        self.assertEqual(len(first.created), 2)
        self.assertEqual(second.created, [])
        self.assertEqual(len(second.skipped), 2)
        self.assertEqual(second.failed, [])
        self.assertEqual(len(client.issues), 2)
        self.assertNotEqual(client.find_calls, [])

    def test_dry_run_emits_unified_events_without_writing(self) -> None:
        adapter = FakeAdapter(items=ITEMS)
        client = FakeMulticaClient()

        report = run_sync(
            adapter, client, PROJECT, limit=20, dry_run=True, now=NOW
        )
        payload = report.to_dict()

        self.assertTrue(payload["ok"])
        self.assertTrue(payload["dry_run"])
        self.assertEqual(payload["created"], [])
        self.assertEqual(len(payload["would_create"]), 2)
        self.assertEqual(
            [event["action"] for event in payload["events"]],
            [ACTION_WOULD_CREATE, ACTION_WOULD_CREATE],
        )
        for event in payload["events"]:
            self.assertEqual(event["source"], "fake")
            self.assertEqual(event["repo"], "owner/repo")
            self.assertTrue(event["external_id"].startswith("fake:owner/repo#"))
            self.assertIn("source_url", event)
            self.assertIn("updated_at", event)
        self.assertEqual(client.issues, [])
        self.assertEqual(client.create_calls, [])

    def test_report_groups_events_by_action(self) -> None:
        adapter = FakeAdapter(items=ITEMS)
        client = FakeMulticaClient()

        report = run_sync(
            adapter, client, PROJECT, limit=20, dry_run=False, now=NOW
        )
        payload = report.to_dict()

        self.assertEqual(
            [event["action"] for event in payload["created"]],
            [ACTION_CREATED, ACTION_CREATED],
        )
        self.assertEqual(payload["skipped"], [])
        self.assertEqual(payload["failed"], [])
        self.assertEqual(payload["ran_at"], NOW)

        again = run_sync(
            adapter, client, PROJECT, limit=20, dry_run=False, now=NOW
        )
        self.assertEqual(
            [event["action"] for event in again.to_dict()["skipped"]],
            [ACTION_SKIPPED, ACTION_SKIPPED],
        )

    def test_fetch_failure_aborts_before_upsert(self) -> None:
        adapter = FakeAdapter(items=ITEMS, fail=True)
        client = FakeMulticaClient()

        with self.assertRaises(FetchError):
            run_sync(adapter, client, PROJECT, dry_run=False, now=NOW)
        self.assertEqual(client.find_calls, [])


if __name__ == "__main__":
    unittest.main()
