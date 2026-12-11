"""Stage 3: idempotent upsert of normalized issues into Multica.

Idempotency contract: one external issue maps to one Multica issue, keyed by
``metadata.external_id``. The lookup goes through
``issue list --project ... --metadata external_id=<key>`` because
``issue search`` does not return metadata.
"""

from __future__ import annotations

from typing import Any, Protocol

from ..errors import MulticaError
from ..models import (
    ACTION_CREATED,
    ACTION_FAILED,
    ACTION_SKIPPED,
    ACTION_WOULD_CREATE,
    NormalizedIssue,
    SyncEvent,
)

METADATA_KEYS = ("external_id", "source_url", "synced_at")


class MulticaClientLike(Protocol):
    def find_by_external_id(self, external_id: str, project: str) -> dict | None: ...

    def create_issue(self, issue: NormalizedIssue, project: str) -> dict: ...

    def set_metadata(self, issue_id: str, key: str, value: str) -> None: ...


def _event_fields(issue: NormalizedIssue) -> dict[str, Any]:
    return {
        "external_id": issue.external_id,
        "source": issue.source,
        "repo": issue.repo,
        "number": issue.number,
        "title": issue.title,
        "source_url": issue.source_url,
        "updated_at": issue.updated_at,
    }


def upsert_issues(
    client: MulticaClientLike,
    issues: list[NormalizedIssue],
    project: str,
    *,
    dry_run: bool,
    now: str,
) -> list[SyncEvent]:
    """Upsert each issue and return one event per issue.

    A failure on one issue is recorded and does not stop the batch.
    """
    events: list[SyncEvent] = []
    for issue in issues:
        issue_id: str | None = None
        try:
            existing = client.find_by_external_id(issue.external_id, project)
            if existing is not None:
                events.append(
                    SyncEvent(
                        action=ACTION_SKIPPED,
                        issue_id=_opt_str(existing.get("id")),
                        identifier=_opt_str(existing.get("identifier")),
                        **_event_fields(issue),
                    )
                )
                continue

            if dry_run:
                events.append(
                    SyncEvent(action=ACTION_WOULD_CREATE, **_event_fields(issue))
                )
                continue

            created = client.create_issue(issue, project)
            issue_id = _opt_str(created.get("id"))
            if issue_id is None:
                raise MulticaError(
                    f"issue create returned no id for {issue.external_id}"
                )

            metadata = {
                "external_id": issue.external_id,
                "source_url": issue.source_url,
                "synced_at": now,
            }
            for key in METADATA_KEYS:
                client.set_metadata(issue_id, key, metadata[key])

            events.append(
                SyncEvent(
                    action=ACTION_CREATED,
                    issue_id=issue_id,
                    identifier=_opt_str(created.get("identifier")),
                    **_event_fields(issue),
                )
            )
        except Exception as exc:  # noqa: BLE001 - one bad issue must not stop the batch
            events.append(
                SyncEvent(
                    action=ACTION_FAILED,
                    issue_id=issue_id,
                    error=str(exc) or exc.__class__.__name__,
                    **_event_fields(issue),
                )
            )
    return events


def _opt_str(value: Any) -> str | None:
    return None if value is None else str(value)
