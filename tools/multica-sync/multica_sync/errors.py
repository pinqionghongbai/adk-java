"""Exception types raised by the sync pipeline."""

from __future__ import annotations


class SyncError(RuntimeError):
    """Base class for failures that abort a sync run before upsert."""


class FetchError(SyncError):
    """The provider adapter could not return issues."""


class MulticaError(SyncError):
    """A Multica CLI call failed or returned malformed JSON."""
