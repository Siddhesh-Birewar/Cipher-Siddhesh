"""Shared deterministic chronological ordering and keyset pagination for timelines.

Authoritative ordering contract:
- Admin case timeline: newest event first (`order="desc"`).
- Citizen-facing timeline: oldest event first (`order="asc"`), preserving GoldenJourney.
- Valid timestamps always precede missing/invalid timestamps.
- Missing and invalid timestamps are explicitly tagged (`MISSING` / `INVALID`) and
  NEVER replaced with `datetime.now(timezone.utc)`.
- Ties on identical timestamps (normalized to UTC microseconds) are broken
  deterministically using a stable immutable event ID key (numeric-aware suffix
  so e.g. `au-101` > `au-99`).
"""

from __future__ import annotations

import base64
import json
import re
from datetime import datetime, timezone
from typing import Any, Callable, Literal, Sequence, TypeVar

TimestampStatus = Literal["VALID", "MISSING", "INVALID"]
SortOrder = Literal["asc", "desc"]

T = TypeVar("T")

_NUMERIC_SUFFIX_RE = re.compile(r"^(.*?)(\d+)$")
_EPOCH_UTC = datetime(1970, 1, 1, tzinfo=timezone.utc)


class _Rev:
    """Invert comparison order for descending sort keys on arbitrary comparables."""

    __slots__ = ("value",)

    def __init__(self, value: Any) -> None:
        self.value = value

    def __lt__(self, other: "_Rev") -> bool:
        return self.value > other.value

    def __le__(self, other: "_Rev") -> bool:
        return self.value >= other.value

    def __gt__(self, other: "_Rev") -> bool:
        return self.value < other.value

    def __ge__(self, other: "_Rev") -> bool:
        return self.value <= other.value

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, _Rev):
            return NotImplemented
        return self.value == other.value


def parse_event_timestamp(value: Any) -> tuple[datetime | None, TimestampStatus]:
    """Parse an event timestamp into UTC datetime + explicit validity status.

    Never substitutes `now()` for missing or malformed timestamps.
    """
    if value is None:
        return None, "MISSING"
    if isinstance(value, datetime):
        dt_utc = (
            value.replace(tzinfo=timezone.utc)
            if value.tzinfo is None
            else value.astimezone(timezone.utc)
        )
        return dt_utc, "VALID"
    raw = str(value).strip()
    if not raw:
        return None, "MISSING"
    try:
        normalized = raw[:-1] + "+00:00" if raw.endswith(("Z", "z")) else raw
        parsed = datetime.fromisoformat(normalized)
    except (ValueError, TypeError):
        return None, "INVALID"
    dt_utc = (
        parsed.replace(tzinfo=timezone.utc)
        if parsed.tzinfo is None
        else parsed.astimezone(timezone.utc)
    )
    return dt_utc, "VALID"


def timestamp_epoch_us(dt_utc: datetime | None) -> int | None:
    """Convert a UTC datetime to integer epoch microseconds using exact arithmetic."""
    if dt_utc is None:
        return None
    normalized = (
        dt_utc.replace(tzinfo=timezone.utc)
        if dt_utc.tzinfo is None
        else dt_utc.astimezone(timezone.utc)
    )
    delta = normalized - _EPOCH_UTC
    return (delta.days * 86_400 + delta.seconds) * 1_000_000 + delta.microseconds


def validity_rank(ts_status: TimestampStatus) -> int:
    """Rank valid timestamps before invalid, and invalid before missing."""
    if ts_status == "VALID":
        return 0
    if ts_status == "INVALID":
        return 1
    return 2


def stable_event_id_key(event_id: str) -> tuple[str, int, int, str]:
    """Numeric-aware immutable event ID sort key (e.g. `au-101` > `au-99`)."""
    eid = str(event_id or "")
    match = _NUMERIC_SUFFIX_RE.match(eid)
    if match:
        prefix, digits = match.group(1), match.group(2)
        return (prefix, 1, int(digits), eid)
    return (eid, 0, 0, eid)


def _timeline_sort_key(
    ts_utc: datetime | None,
    ts_status: TimestampStatus,
    event_id: str,
    order: SortOrder,
) -> tuple[Any, ...]:
    rank = validity_rank(ts_status)
    id_key = stable_event_id_key(event_id)
    if rank == 0:
        epoch_us = timestamp_epoch_us(ts_utc) or 0
        if order == "desc":
            return (0, -epoch_us, _Rev(id_key))
        return (0, epoch_us, id_key)
    # Missing/invalid timestamps always trail valid timestamps.
    if order == "desc":
        return (rank, 0, _Rev(id_key))
    return (rank, 0, id_key)


def deduplicate_by_event_id(
    items: Sequence[T],
    *,
    get_id: Callable[[T], str],
) -> list[T]:
    """Deduplicate only repeated representations of the same immutable event ID."""
    index_by_id: dict[str, int] = {}
    out: list[T] = []
    for item in items:
        eid = str(get_id(item))
        if eid in index_by_id:
            out[index_by_id[eid]] = item
        else:
            index_by_id[eid] = len(out)
            out.append(item)
    return out


def sort_timeline_items(
    items: Sequence[T],
    *,
    get_timestamp: Callable[[T], Any],
    get_id: Callable[[T], str],
    order: SortOrder,
    deduplicate: bool = True,
) -> list[T]:
    """Return timeline items deterministically ordered by UTC timestamp + event ID."""
    source = deduplicate_by_event_id(items, get_id=get_id) if deduplicate else list(items)

    def _key(item: T) -> tuple[Any, ...]:
        dt_utc, ts_status = parse_event_timestamp(get_timestamp(item))
        return _timeline_sort_key(dt_utc, ts_status, str(get_id(item)), order)

    return sorted(source, key=_key)


def encode_timeline_cursor(
    ts_utc: datetime | None,
    ts_status: TimestampStatus,
    event_id: str,
) -> str:
    """Encode a stable keyset pagination cursor for timeline boundaries."""
    payload = {
        "r": validity_rank(ts_status),
        "t": timestamp_epoch_us(ts_utc) if ts_status == "VALID" else None,
        "id": str(event_id),
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_timeline_cursor(cursor: str) -> tuple[int, int | None, str]:
    """Decode a keyset pagination cursor; raises ValueError if malformed."""
    raw = str(cursor or "").strip()
    if not raw:
        raise ValueError("Empty timeline cursor.")
    padded = raw + "=" * (-len(raw) % 4)
    try:
        data = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    except Exception as exc:
        raise ValueError("Malformed timeline cursor.") from exc
    if not isinstance(data, dict):
        raise ValueError("Malformed timeline cursor payload.")
    rank = data.get("r")
    ts_val = data.get("t")
    eid = data.get("id")
    if rank not in (0, 1, 2):
        raise ValueError("Invalid cursor validity rank.")
    if rank == 0 and not isinstance(ts_val, int):
        raise ValueError("Invalid cursor timestamp.")
    if rank != 0 and ts_val is not None:
        raise ValueError("Non-valid cursor must not carry a timestamp.")
    if not isinstance(eid, str) or not eid:
        raise ValueError("Invalid cursor event id.")
    return rank, ts_val, eid


def _cursor_sort_key(rank: int, ts_epoch_us: int | None, event_id: str, order: SortOrder) -> tuple[Any, ...]:
    id_key = stable_event_id_key(event_id)
    if rank == 0:
        epoch_us = ts_epoch_us or 0
        if order == "desc":
            return (0, -epoch_us, _Rev(id_key))
        return (0, epoch_us, id_key)
    if order == "desc":
        return (rank, 0, _Rev(id_key))
    return (rank, 0, id_key)


def paginate_sorted_timeline(
    sorted_items: Sequence[T],
    *,
    get_timestamp: Callable[[T], tuple[datetime | None, TimestampStatus]],
    get_id: Callable[[T], str],
    limit: int,
    cursor: str | None = None,
    order: SortOrder = "desc",
) -> tuple[list[T], str | None, bool, int]:
    """Slice an already-sorted timeline strictly after `cursor` without skips or duplicates."""
    total_count = len(sorted_items)
    safe_limit = max(1, int(limit))

    filtered: list[T]
    if cursor:
        c_rank, c_ts, c_id = decode_timeline_cursor(cursor)
        c_key = _cursor_sort_key(c_rank, c_ts, c_id, order)
        filtered = []
        for item in sorted_items:
            dt_utc, ts_status = get_timestamp(item)
            i_key = _timeline_sort_key(dt_utc, ts_status, str(get_id(item)), order)
            if i_key > c_key:
                filtered.append(item)
    else:
        filtered = list(sorted_items)

    page = filtered[:safe_limit]
    has_more = len(filtered) > safe_limit
    next_cursor: str | None = None
    if has_more and page:
        last_dt, last_status = get_timestamp(page[-1])
        next_cursor = encode_timeline_cursor(last_dt, last_status, str(get_id(page[-1])))
    return page, next_cursor, has_more, total_count


def paginate_citizen_history_asc(
    asc_sorted_items: Sequence[T],
    *,
    get_timestamp: Callable[[T], tuple[datetime | None, TimestampStatus]],
    get_id: Callable[[T], str],
    limit: int,
    cursor: str | None = None,
) -> tuple[list[T], str | None, bool, int]:
    """Paginate citizen timeline in ASC order (oldest -> newest) for prepend 'load older'.

    - First page (`cursor=None`): returns the newest `limit` valid/tail events in ASC order,
      with `next_cursor` pointing to the oldest item on that page.
    - Subsequent page (`cursor!=None`): returns the `limit` immediately older items in ASC
      order strictly preceding `cursor`.
    - Zero skips and zero duplicates across identical-timestamp boundaries.
    """
    total_count = len(asc_sorted_items)
    safe_limit = max(1, int(limit))

    # Work in reverse (DESC) order internally to slice from newest backward, then flip to ASC.
    desc_items = list(reversed(asc_sorted_items))
    if cursor:
        c_rank, c_ts, c_id = decode_timeline_cursor(cursor)
        # Cursor points to the oldest item already loaded in the client's ASC view.
        c_key = _cursor_sort_key(c_rank, c_ts, c_id, "asc")
        older_desc = []
        for item in desc_items:
            dt_utc, ts_status = get_timestamp(item)
            i_key = _timeline_sort_key(dt_utc, ts_status, str(get_id(item)), "asc")
            if i_key < c_key:
                older_desc.append(item)
    else:
        older_desc = desc_items

    slice_desc = older_desc[:safe_limit]
    has_more = len(older_desc) > safe_limit
    page_asc = list(reversed(slice_desc))
    next_cursor: str | None = None
    if has_more and page_asc:
        oldest_dt, oldest_status = get_timestamp(page_asc[0])
        next_cursor = encode_timeline_cursor(oldest_dt, oldest_status, str(get_id(page_asc[0])))
    return page_asc, next_cursor, has_more, total_count
