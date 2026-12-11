"""Data model shared by the three sync stages.

The provider adapter owns everything provider-specific; everything past
``normalize`` only sees :class:`NormalizedIssue`, which is shaped after the
Multica issue fields the pipeline actually writes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

ACTION_CREATED = "created"
ACTION_WOULD_CREATE = "would_create"
ACTION_SKIPPED = "skipped"
ACTION_FAILED = "failed"


@dataclass(frozen=True)
class RawIssue:
    """A provider-shaped issue payload, untouched by the pipeline."""

    source: str
    repo: str
    payload: Mapping[str, Any]


@dataclass(frozen=True)
class NormalizedIssue:
    """A provider-neutral issue ready to be upserted into Multica."""

    external_id: str
    source: str
    repo: str
    number: int
    title: str
    description: str
    priority: str
    labels: tuple[str, ...]
    source_url: str
    updated_at: str


@dataclass(frozen=True)
class SyncEvent:
    """One unified, provider-neutral outcome of the upsert stage."""

    action: str
    external_id: str
    source: str
    repo: str
    number: int
    title: str
    issue_id: str | None = None
    identifier: str | None = None
    source_url: str | None = None
    updated_at: str | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = {
            "action": self.action,
            "source": self.source,
            "repo": self.repo,
            "number": self.number,
            "external_id": self.external_id,
            "title": self.title,
            "issue_id": self.issue_id,
            "identifier": self.identifier,
            "source_url": self.source_url,
            "updated_at": self.updated_at,
            "error": self.error,
        }
        return {key: value for key, value in data.items() if value is not None}


@dataclass
class SyncReport:
    """Aggregated result of one sync run."""

    source: str
    repo: str
    project: str
    dry_run: bool
    ran_at: str
    events: list[SyncEvent]

    def _select(self, *actions: str) -> list[SyncEvent]:
        return [event for event in self.events if event.action in actions]

    @property
    def created(self) -> list[SyncEvent]:
        return self._select(ACTION_CREATED)

    @property
    def would_create(self) -> list[SyncEvent]:
        return self._select(ACTION_WOULD_CREATE)

    @property
    def skipped(self) -> list[SyncEvent]:
        return self._select(ACTION_SKIPPED)

    @property
    def failed(self) -> list[SyncEvent]:
        return self._select(ACTION_FAILED)

    def to_dict(self) -> dict[str, Any]:
        def dump(events: list[SyncEvent]) -> list[dict[str, Any]]:
            return [event.to_dict() for event in events]

        return {
            "ok": not self.failed,
            "source": self.source,
            "repo": self.repo,
            "project": self.project,
            "dry_run": self.dry_run,
            "ran_at": self.ran_at,
            "created": dump(self.created),
            "would_create": dump(self.would_create),
            "skipped": dump(self.skipped),
            "failed": dump(self.failed),
            "events": dump(self.events),
        }
