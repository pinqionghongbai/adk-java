"""Provider adapter registry.

Add a provider by implementing :class:`ProviderAdapter` and registering it in
``_ADAPTERS``; the fetch / normalize / upsert stages stay untouched.
"""

from __future__ import annotations

from .base import ProviderAdapter
from .github import GitHubAdapter

_ADAPTERS: dict[str, type[ProviderAdapter]] = {
    GitHubAdapter.source: GitHubAdapter,
}


def available_sources() -> tuple[str, ...]:
    return tuple(sorted(_ADAPTERS))


def create_adapter(source: str, repo: str, **kwargs) -> ProviderAdapter:
    """Build the adapter for ``source``; raise ``ValueError`` when unknown."""
    try:
        adapter_cls = _ADAPTERS[source]
    except KeyError:
        known = ", ".join(available_sources())
        raise ValueError(
            f"unsupported source {source!r}; available sources: {known}"
        ) from None
    return adapter_cls(repo, **kwargs)


__all__ = [
    "ProviderAdapter",
    "GitHubAdapter",
    "available_sources",
    "create_adapter",
]
