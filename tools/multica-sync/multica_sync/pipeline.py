"""Compose the three stages into one sync run."""

from __future__ import annotations

from datetime import datetime, timezone

from .adapters.base import ProviderAdapter
from .models import SyncReport
from .stages.fetch import fetch_issues
from .stages.normalize import normalize_issues
from .stages.upsert import MulticaClientLike, upsert_issues


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run_sync(
    adapter: ProviderAdapter,
    client: MulticaClientLike,
    project: str,
    *,
    limit: int = 20,
    state: str = "open",
    dry_run: bool = False,
    now: str | None = None,
) -> SyncReport:
    """Run fetch -> normalize -> upsert and return the aggregated report."""
    ran_at = now or utc_now()
    raw_issues = fetch_issues(adapter, limit, state=state)
    issues = normalize_issues(adapter, raw_issues, ran_at)
    events = upsert_issues(client, issues, project, dry_run=dry_run, now=ran_at)
    return SyncReport(
        source=adapter.source,
        repo=adapter.repo,
        project=project,
        dry_run=dry_run,
        ran_at=ran_at,
        events=events,
    )
