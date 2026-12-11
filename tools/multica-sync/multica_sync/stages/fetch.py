"""Stage 1: pull raw issues from the provider."""

from __future__ import annotations

from ..adapters.base import ProviderAdapter
from ..models import RawIssue


def fetch_issues(
    adapter: ProviderAdapter, limit: int, *, state: str = "open"
) -> list[RawIssue]:
    """Return at most ``limit`` raw issues from ``adapter``.

    Provider failures surface as :class:`~multica_sync.errors.FetchError`.
    """
    return adapter.fetch(limit, state=state)
