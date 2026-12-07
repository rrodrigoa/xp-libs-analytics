"""Narrow internal contracts for query lifecycle orchestration."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from xp_libs_analytics.ingest import Snapshot

type Execution = tuple[str, str, Snapshot, datetime, Callable[[], dict[str, Any]]]
