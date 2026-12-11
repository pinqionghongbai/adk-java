"""Stage 2: map raw provider payloads onto the shared issue contract."""

from __future__ import annotations

from ..adapters.base import ProviderAdapter
from ..models import NormalizedIssue, RawIssue


def normalize_issues(
    adapter: ProviderAdapter, raw_issues: list[RawIssue], now: str
) -> list[NormalizedIssue]:
    """Normalize every raw issue, preserving provider order.

    A malformed payload is a provider contract violation and aborts the run
    instead of silently dropping issues.
    """
    return [adapter.normalize(raw, now) for raw in raw_issues]
