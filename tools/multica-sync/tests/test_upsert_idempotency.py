"""Idempotency tests for the upsert stage."""

from __future__ import annotations

import unittest

from multica_sync.models import (
    ACTION_CREATED,
    ACTION_FAILED,
    ACTION_SKIPPED,
    ACTION_WOULD_CREATE,
)
from multica_sync.stages.upsert import upsert_issues

from .fakes import FakeMulticaClient, make_issue

NOW = "2026-12-11T08:00:00+00:00"
PROJECT = "project-1"


class UpsertIdempotencyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.client = FakeMulticaClient()

    def actions(self, events):
        return [event.action for event in events]

    def test_second_run_creates_nothing(self) -> None:
        issues = [make_issue(1), make_issue(2)]

        first = upsert_issues(
            self.client, issues, PROJECT, dry_run=False, now=NOW
        )
        second = upsert_issues(
            self.client, issues, PROJECT, dry_run=False, now=NOW
        )

        self.assertEqual(self.actions(first), [ACTION_CREATED, ACTION_CREATED])
        self.assertEqual(len(self.client.issues), 2)
        self.assertNotIn(ACTION_CREATED, self.actions(second))
        self.assertEqual(
            self.actions(second), [ACTION_SKIPPED, ACTION_SKIPPED]
        )
        self.assertEqual(len(self.client.issues), 2)

    def test_created_issue_carries_idempotency_metadata(self) -> None:
        issue = make_issue(3)

        events = upsert_issues(
            self.client, [issue], PROJECT, dry_run=False, now=NOW
        )

        self.assertEqual(events[0].action, ACTION_CREATED)
        self.assertEqual(events[0].issue_id, "issue-3")
        self.assertEqual(events[0].identifier, "FAKE-3")
        metadata = self.client.issues[0]["metadata"]
        self.assertEqual(metadata["external_id"], "fake:owner/repo#3")
        self.assertEqual(metadata["source_url"], issue.source_url)
        self.assertEqual(metadata["synced_at"], NOW)

    def test_lookup_is_by_external_id_not_title(self) -> None:
        issue = make_issue(4)
        # Same title, different external id: must not be treated as the same issue.
        self.client.issues.append(
            {
                "id": "other",
                "identifier": "FAKE-9",
                "title": issue.title,
                "project": PROJECT,
                "metadata": {"external_id": "github:owner/repo#4"},
            }
        )

        events = upsert_issues(
            self.client, [issue], PROJECT, dry_run=False, now=NOW
        )

        self.assertEqual(events[0].action, ACTION_CREATED)
        self.assertEqual(len(self.client.issues), 2)

    def test_same_external_id_skips_even_when_title_changed(self) -> None:
        issue = make_issue(5, title="old title")
        self.client.issues.append(
            {
                "id": "existing-5",
                "identifier": "FAKE-5",
                "title": "renamed upstream",
                "project": PROJECT,
                "metadata": {"external_id": issue.external_id},
            }
        )

        events = upsert_issues(
            self.client, [issue], PROJECT, dry_run=False, now=NOW
        )

        self.assertEqual(events[0].action, ACTION_SKIPPED)
        self.assertEqual(events[0].issue_id, "existing-5")
        self.assertEqual(events[0].identifier, "FAKE-5")

    def test_dry_run_writes_nothing(self) -> None:
        issues = [make_issue(6), make_issue(7)]

        events = upsert_issues(
            self.client, issues, PROJECT, dry_run=True, now=NOW
        )

        self.assertEqual(
            self.actions(events), [ACTION_WOULD_CREATE, ACTION_WOULD_CREATE]
        )
        self.assertEqual(self.client.create_calls, [])
        self.assertEqual(self.client.issues, [])

    def test_one_failure_does_not_stop_the_batch(self) -> None:
        self.client.fail_numbers.add(2)
        issues = [make_issue(1), make_issue(2), make_issue(3)]

        events = upsert_issues(
            self.client, issues, PROJECT, dry_run=False, now=NOW
        )

        self.assertEqual(
            self.actions(events),
            [ACTION_CREATED, ACTION_FAILED, ACTION_CREATED],
        )
        self.assertEqual(len(self.client.issues), 2)
        self.assertIn("create failed", events[1].error or "")


if __name__ == "__main__":
    unittest.main()
