# Copyright 2026 Wimble Robotics
# SPDX-License-Identifier: Apache-2.0
"""Snapshot timing, trigger parsing and diagnostics edges."""

import math
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wr_event_bag.scheduler import (  # noqa: E402
    DiagnosticsWatcher, Event, parse_severity, parse_trigger, SnapshotScheduler)


def test_snapshot_is_taken_post_event_s_after_the_event():
    scheduler = SnapshotScheduler(post_event_s=5.0, min_gap_s=8.0)
    assert scheduler.add(100.0, Event('stall'), wall=1.0) == pytest.approx(105.0)
    assert scheduler.take_if_due(104.9) is None
    events = scheduler.take_if_due(105.0)
    assert [e['kind'] for e in events] == ['stall']
    assert scheduler.take_if_due(200.0) is None      # nothing pending any more


def test_a_burst_of_events_shares_one_snapshot():
    scheduler = SnapshotScheduler(post_event_s=5.0, min_gap_s=8.0)
    scheduler.add(100.0, Event('stall'), wall=1.0)
    assert scheduler.add(101.0, Event('shock'), wall=2.0) == pytest.approx(105.0)
    assert scheduler.add(104.5, Event('current'), wall=3.0) == pytest.approx(105.0)
    events = scheduler.take_if_due(105.0)
    assert [e['kind'] for e in events] == ['stall', 'shock', 'current']


def test_snapshots_keep_the_minimum_gap():
    scheduler = SnapshotScheduler(post_event_s=5.0, min_gap_s=8.0)
    scheduler.add(100.0, Event('a'), wall=0.0)
    scheduler.take_if_due(105.0)
    # 1 s later: post-event says 107, the gap says 113.
    assert scheduler.add(102.0, Event('b'), wall=0.0) == pytest.approx(113.0)
    assert scheduler.take_if_due(112.0) is None
    assert scheduler.take_if_due(113.0)[0]['kind'] == 'b'


def test_filters_by_severity_and_kind_prefix():
    scheduler = SnapshotScheduler(min_severity=2, ignore_kind_prefixes=['wifi_', ''])
    assert scheduler.add(0.0, Event('stall', severity=1), wall=0.0) is None
    assert scheduler.add(0.0, Event('wifi_drop', severity=3), wall=0.0) is None
    assert scheduler.add(0.0, Event('stall', severity=2), wall=0.0) is not None
    assert len(scheduler.pending) == 1


def test_event_record_names_the_severity_and_keeps_details():
    record = Event('tilt', 'tilted 12 deg', 3, 'imu', {'deg': 12}).as_dict(5.0, 7.0)
    assert record == {'stamp': 5.0, 'wall': 7.0, 'severity': 'CRITICAL', 'kind': 'tilt',
                      'summary': 'tilted 12 deg', 'source': 'imu', 'details': {'deg': 12}}


@pytest.mark.parametrize('value, expected', [
    (2, 2), ('3', 3), ('alert', 2), ('WARN', 1), ('error', 2), ('critical', 3),
    ('nonsense', 1), (None, 1), (True, 1), (math.nan, 1)])
def test_parse_severity(value, expected):
    assert parse_severity(value) == expected


def test_trigger_json_and_plain_text():
    event = parse_trigger('{"kind": "bump", "summary": "hit a chair", "severity": "alert",'
                          ' "source": "bumper", "x": 1.5}')
    assert (event.kind, event.summary, event.severity, event.source) == (
        'bump', 'hit a chair', 2, 'bumper')
    assert event.details == {'x': 1.5}
    plain = parse_trigger('  door would not open ')
    assert (plain.kind, plain.summary, plain.severity) == ('manual', 'door would not open', 1)
    assert parse_trigger('[1, 2]').kind == 'manual'


def test_diagnostics_trigger_only_on_entering_the_level():
    watcher = DiagnosticsWatcher(min_level=2, ignore_name_prefixes=['wifi'])
    assert watcher.update('motor', 0, 'ok') is None
    event = watcher.update('motor', 2, 'over temperature')
    assert event.kind == 'diagnostics' and event.severity == 2
    assert 'motor: ERROR over temperature' in event.summary
    assert watcher.update('motor', 2, 'over temperature') is None   # still ERROR
    assert watcher.update('motor', 3, 'stale') is None              # still >= ERROR
    assert watcher.update('motor', 0, 'ok') is None
    assert watcher.update('motor', 2, 'again') is not None          # a new episode
    assert watcher.update('wifi: link', 2, 'weak') is None
    assert DiagnosticsWatcher(min_level=1).update('x', 1, '').severity == 1
