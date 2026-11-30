# Copyright 2026 Wimble Robotics
# SPDX-License-Identifier: Apache-2.0
"""When to write the ring buffer, and which events a snapshot covers (no ROS).

The ring recorder holds the last ``ring_s`` seconds. To keep context on both
sides of an event, the snapshot is taken ``post_event_s`` after it, so the
event bag holds about ``ring_s - post_event_s`` seconds before the event and
``post_event_s`` after. Events that arrive before a pending snapshot is taken
join it, and snapshots are at least ``min_gap_s`` apart, so a burst of events
(a stall that is also a shock and a current spike) gives one bag, not five.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import math
from typing import Optional, Sequence

SEVERITY_NAMES = {0: 'INFO', 1: 'WARN', 2: 'ALERT', 3: 'CRITICAL'}
_SEVERITY_VALUES = {name.lower(): value for value, name in SEVERITY_NAMES.items()}
_SEVERITY_VALUES.update({'warning': 1, 'error': 2})


@dataclass
class Event:
    """Something worth a snapshot."""

    kind: str
    summary: str = ''
    severity: int = 1
    source: str = ''
    details: dict = field(default_factory=dict)

    def as_dict(self, stamp: float, wall: float) -> dict:
        """The event as written to the events log."""
        record = {'stamp': round(stamp, 3), 'wall': round(wall, 3),
                  'severity': SEVERITY_NAMES.get(self.severity, self.severity),
                  'kind': self.kind, 'summary': self.summary, 'source': self.source}
        if self.details:
            record['details'] = self.details
        return record


def parse_severity(value, default: int = 1) -> int:
    """Severity from an int (0-3) or a name (info, warn, alert, critical, error)."""
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)) and math.isfinite(value):
        return int(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text.lstrip('-').isdigit():
            return int(text)
        return _SEVERITY_VALUES.get(text, default)
    return default


def parse_trigger(text: str) -> Event:
    """Event from a trigger message: a JSON object, or plain text as the summary.

    JSON keys: ``kind``, ``summary``, ``severity`` (int or name), ``source``;
    any other keys are kept as details.
    """
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        return Event(kind='manual', summary=text.strip())
    known = ('kind', 'summary', 'severity', 'source')
    return Event(kind=str(data.get('kind') or 'manual'),
                 summary=str(data.get('summary') or ''),
                 severity=parse_severity(data.get('severity')),
                 source=str(data.get('source') or ''),
                 details={k: v for k, v in data.items() if k not in known})


class SnapshotScheduler:
    """Collect events and decide when the next snapshot is due."""

    def __init__(self, post_event_s: float = 5.0, min_gap_s: float = 8.0,
                 min_severity: int = 0, ignore_kind_prefixes: Sequence[str] = ()):
        """Configure the timing and the event filter."""
        self.post_event_s = post_event_s
        self.min_gap_s = min_gap_s
        self.min_severity = min_severity
        self.ignore_kind_prefixes = tuple(p for p in ignore_kind_prefixes if p)
        self.due: Optional[float] = None
        self.last_snapshot = -math.inf
        self.pending: list = []

    def accepts(self, event: Event) -> bool:
        """Whether this event deserves a snapshot."""
        return (event.severity >= self.min_severity
                and not event.kind.startswith(self.ignore_kind_prefixes))

    def add(self, now: float, event: Event, wall: float) -> Optional[float]:
        """Record an event; return the time the snapshot is due (None if filtered)."""
        if not self.accepts(event):
            return None
        self.pending.append(event.as_dict(now, wall))
        if self.due is None:
            self.due = max(now + self.post_event_s, self.last_snapshot + self.min_gap_s)
        return self.due

    def take_if_due(self, now: float) -> Optional[list]:
        """The events of a snapshot to take now, or None if none is due."""
        if self.due is None or now < self.due:
            return None
        self.last_snapshot = now
        self.due = None
        events, self.pending = self.pending, []
        return events


class DiagnosticsWatcher:
    """Turn /diagnostics statuses into events when they *enter* a level.

    A status that stays at ERROR is published every second; only the
    transition into ``min_level`` or above is an event.
    """

    def __init__(self, min_level: int = 2, ignore_name_prefixes: Sequence[str] = ()):
        """``min_level``: 1 WARN, 2 ERROR, 3 STALE."""
        self.min_level = min_level
        self.ignore_name_prefixes = tuple(p for p in ignore_name_prefixes if p)
        self.levels: dict = {}

    def update(self, name: str, level: int, message: str) -> Optional[Event]:
        """Return an event when ``name`` rises to ``min_level`` or above."""
        if name.startswith(self.ignore_name_prefixes):
            return None
        previous = self.levels.get(name, 0)
        self.levels[name] = level
        if level >= self.min_level > previous:
            label = {1: 'WARN', 2: 'ERROR', 3: 'STALE'}.get(level, str(level))
            return Event(kind='diagnostics', summary=f'{name}: {label} {message}'.strip(),
                         severity=1 if level == 1 else 2, source=name,
                         details={'level': level})
        return None
