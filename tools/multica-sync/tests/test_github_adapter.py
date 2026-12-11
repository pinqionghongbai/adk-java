"""Normalization tests for the GitHub adapter."""

from __future__ import annotations

import json
import unittest
from types import SimpleNamespace

from multica_sync.adapters.github import GitHubAdapter
from multica_sync.errors import FetchError
from multica_sync.models import RawIssue

NOW = "2026-12-11T08:00:00+00:00"

PAYLOAD = {
    "number": 7,
    "title": "Fix crash",
    "body": "## Steps\n1. open app\n",
    "labels": [{"name": "bug"}, {"name": "ai-ready"}],
    "url": "https://github.com/owner/repo/issues/7",
    "updatedAt": "2026-12-11T07:15:47Z",
    "state": "OPEN",
}


def raw(payload: dict, repo: str = "owner/repo") -> RawIssue:
    return RawIssue("github", repo, payload)


class GitHubNormalizeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.adapter = GitHubAdapter("owner/repo")

    def test_maps_identity_title_and_url(self) -> None:
        issue = self.adapter.normalize(raw(PAYLOAD), NOW)

        self.assertEqual(issue.external_id, "github:owner/repo#7")
        self.assertEqual(issue.source, "github")
        self.assertEqual(issue.repo, "owner/repo")
        self.assertEqual(issue.number, 7)
        self.assertEqual(issue.title, "[github] owner/repo#7: Fix crash")
        self.assertEqual(
            issue.source_url, "https://github.com/owner/repo/issues/7"
        )
        self.assertEqual(issue.updated_at, "2026-12-11T07:15:47Z")

    def test_description_keeps_source_contract(self) -> None:
        description = self.adapter.normalize(raw(PAYLOAD), NOW).description

        self.assertIn("## 来源", description)
        self.assertIn("- 来源：GitHub", description)
        self.assertIn("- 仓库：`owner/repo`", description)
        self.assertIn("外部 ID：`github:owner/repo#7`", description)
        self.assertIn(NOW, description)
        self.assertIn("## 原始内容", description)
        self.assertIn("1. open app", description)
        self.assertIn("## 验收标准", description)

    def test_missing_body_uses_placeholder(self) -> None:
        payload = dict(PAYLOAD, body=None)

        issue = self.adapter.normalize(raw(payload), NOW)

        self.assertIn("_（无正文）_", issue.description)

    def test_priority_mapping(self) -> None:
        cases = [
            ([{"name": "P0"}], "urgent"),
            ([{"name": "critical"}], "urgent"),
            ([{"name": "urgent"}], "urgent"),
            ([{"name": "bug"}], "high"),
            ([{"name": "bug"}, {"name": "critical"}], "urgent"),
            ([{"name": "enhancement"}], "medium"),
            ([], "medium"),
        ]
        for labels, expected in cases:
            with self.subTest(labels=labels):
                issue = self.adapter.normalize(raw(dict(PAYLOAD, labels=labels)), NOW)
                self.assertEqual(issue.priority, expected)

    def test_labels_are_normalized(self) -> None:
        payload = dict(
            PAYLOAD,
            labels=[
                {"name": "bug"},
                {"name": "enhancement"},
                {"name": "documentation"},
                {"name": "ai-ready"},
            ],
        )

        issue = self.adapter.normalize(raw(payload), NOW)

        self.assertEqual(issue.labels, ("bug", "feature", "docs", "ai-ready"))


class GitHubFetchTest(unittest.TestCase):
    def test_parses_gh_json_into_raw_issues(self) -> None:
        captured: dict = {}

        def runner(cmd, **kwargs):
            captured["cmd"] = cmd
            return SimpleNamespace(
                returncode=0, stdout=json.dumps([PAYLOAD]), stderr=""
            )

        adapter = GitHubAdapter("owner/repo", runner=runner)
        issues = adapter.fetch(5, state="open")

        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].source, "github")
        self.assertEqual(issues[0].repo, "owner/repo")
        self.assertEqual(issues[0].payload["number"], 7)
        self.assertIn("--repo", captured["cmd"])
        self.assertIn("owner/repo", captured["cmd"])
        self.assertIn("--limit", captured["cmd"])
        self.assertIn("5", captured["cmd"])

    def test_non_zero_exit_raises_fetch_error(self) -> None:
        def runner(cmd, **kwargs):
            return SimpleNamespace(returncode=1, stdout="", stderr="auth required")

        adapter = GitHubAdapter("owner/repo", runner=runner)

        with self.assertRaises(FetchError) as ctx:
            adapter.fetch(5)
        self.assertIn("auth required", str(ctx.exception))

    def test_invalid_json_raises_fetch_error(self) -> None:
        def runner(cmd, **kwargs):
            return SimpleNamespace(returncode=0, stdout="not-json", stderr="")

        adapter = GitHubAdapter("owner/repo", runner=runner)

        with self.assertRaises(FetchError):
            adapter.fetch(5)


if __name__ == "__main__":
    unittest.main()
