"""Contract every provider adapter must satisfy."""

from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import NormalizedIssue, RawIssue


class ProviderAdapter(ABC):
    """Turns a provider's issue API into the shared sync contract."""

    source: str

    def __init__(self, repo: str) -> None:
        self.repo = repo

    @abstractmethod
    def fetch(self, limit: int, *, state: str = "open") -> list[RawIssue]:
        """Return raw provider payloads; raise FetchError on failure."""

    @abstractmethod
    def normalize(self, raw: RawIssue, now: str) -> NormalizedIssue:
        """Map one raw payload onto :class:`NormalizedIssue`."""
