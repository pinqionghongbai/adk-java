"""In-memory doubles so the pipeline runs without gh or multica."""

from __future__ import annotations

from typing import Any

from multica_sync.adapters.base import ProviderAdapter
from multica_sync.errors import FetchError, MulticaError
from multica_sync.models import NormalizedIssue, RawIssue


def make_issue(number: int, *, title: str | None = None) -> NormalizedIssue:
    external_id = f"fake:owner/repo#{number}"
    return NormalizedIssue(
        external_id=external_id,
        source="fake",
        repo="owner/repo",
        number=number,
        title=title or f"[fake] owner/repo#{number}: issue {number}",
        description=f"## 原始内容\nbody {number}\n",
        priority="medium",
        labels=("bug",),
        source_url=f"https://example.test/owner/repo/issues/{number}",
        updated_at="2026-12-11T00:00:00Z",
    )


class FakeMulticaClient:
    """Minimal stand-in for :class:`multica_sync.multica_client.MulticaClient`."""

    def __init__(self) -> None:
        self.issues: list[dict[str, Any]] = []
        self.create_calls: list[NormalizedIssue] = []
        self.find_calls: list[tuple[str, str]] = []
        self.fail_numbers: set[int] = set()

    def find_by_external_id(self, external_id: str, project: str) -> dict | None:
        self.find_calls.append((external_id, project))
        for item in self.issues:
            if item["metadata"].get("external_id") == external_id:
                return item
        return None

    def create_issue(self, issue: NormalizedIssue, project: str) -> dict:
        if issue.number in self.fail_numbers:
            raise MulticaError(f"create failed for {issue.external_id}")
        self.create_calls.append(issue)
        record = {
            "id": f"issue-{issue.number}",
            "identifier": f"FAKE-{issue.number}",
            "title": issue.title,
            "project": project,
            "metadata": {},
        }
        self.issues.append(record)
        return record

    def set_metadata(self, issue_id: str, key: str, value: str) -> None:
        for item in self.issues:
            if item["id"] == issue_id:
                item["metadata"][key] = value
                return
        raise MulticaError(f"unknown issue {issue_id}")


class FakeAdapter(ProviderAdapter):
    source = "fake"

    def __init__(
        self,
        repo: str = "owner/repo",
        items: list[dict[str, Any]] | None = None,
        *,
        fail: bool = False,
    ) -> None:
        super().__init__(repo)
        self.items = items or []
        self.fail = fail

    def fetch(self, limit: int, *, state: str = "open") -> list[RawIssue]:
        if self.fail:
            raise FetchError("provider unavailable")
        return [
            RawIssue(self.source, self.repo, item) for item in self.items[:limit]
        ]

    def normalize(self, raw: RawIssue, now: str) -> NormalizedIssue:
        payload = raw.payload
        number = int(payload["number"])
        return NormalizedIssue(
            external_id=f"{self.source}:{self.repo}#{number}",
            source=self.source,
            repo=self.repo,
            number=number,
            title=str(payload.get("title", "")),
            description=str(payload.get("body", "")),
            priority=str(payload.get("priority", "medium")),
            labels=tuple(payload.get("labels", ())),
            source_url=str(payload.get("url", "")),
            updated_at=str(payload.get("updated_at", "")),
        )
