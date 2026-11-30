# Copyright 2026 Wimble Robotics
# SPDX-License-Identifier: Apache-2.0
"""Ask the ring-buffer recorder to write its cache around interesting events.

The ring recorder (``ros2 bag record --snapshot-mode``, started by
``event_bag.launch.py``) keeps the last ``ring_s`` seconds of its topics in
memory. This node calls its ``<recorder>/snapshot`` service ``post_event_s``
after an event, so the event bag holds the seconds before and after it.

Events come from:

* ``trigger_topic`` (``std_msgs/String``): a JSON object
  ``{"kind": ..., "summary": ..., "severity": 0-3 or a name, "source": ...}``
  or plain text (the summary). Any node can publish one;
* the ``save_service`` (``std_srvs/Trigger``): "save now", e.g. from a
  button or the command line;
* optionally ``/diagnostics``: a status rising to ``diagnostics_min_level``.

Each snapshot is announced on ``snapshot_topic`` and appended to
``events_log`` (JSON lines), listing the events it covers.
"""

import json
from pathlib import Path
import time

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

from wr_event_bag.scheduler import DiagnosticsWatcher, Event, parse_trigger, SnapshotScheduler


def level_value(level) -> int:
    """DiagnosticStatus.level as an int (rclpy delivers the byte field as bytes)."""
    return level[0] if isinstance(level, (bytes, bytearray)) else int(level)


def main():  # noqa: C901 - one node wiring function
    """Run the event_snapshot node."""
    from diagnostic_msgs.msg import DiagnosticArray
    from rcl_interfaces.msg import ParameterDescriptor, ParameterType
    from rosbag2_interfaces.srv import Snapshot
    from std_msgs.msg import String
    from std_srvs.srv import Trigger

    class EventSnapshot(Node):
        """Schedule ring-buffer snapshots from events."""

        def __init__(self):
            super().__init__('event_snapshot')
            p = self.declare_parameter
            strings = ParameterDescriptor(type=ParameterType.PARAMETER_STRING_ARRAY)
            self.recorder = str(p('recorder', '/bag_ring').value).rstrip('/')
            self.ring_s = float(p('ring_s', 15.0).value)
            self.scheduler = SnapshotScheduler(
                post_event_s=float(p('post_event_s', 5.0).value),
                min_gap_s=float(p('min_snapshot_gap_s', 8.0).value),
                min_severity=int(p('min_severity', 0).value),
                ignore_kind_prefixes=list(p('ignore_kind_prefixes', [], strings).value or []))
            events_log = str(p('events_log', '').value)
            self.events_log = Path(events_log).expanduser() if events_log else None
            level = int(p('diagnostics_min_level', -1).value)
            self.diagnostics = None if level < 0 else DiagnosticsWatcher(
                level, list(p('diagnostics_ignore_prefixes', [], strings).value or []))
            if self.scheduler.post_event_s >= self.ring_s:
                self.get_logger().warning(
                    f'post_event_s ({self.scheduler.post_event_s:g} s) is not shorter than the '
                    f'ring ({self.ring_s:g} s): event bags will hold nothing before the event')

            self.create_subscription(String, p('trigger_topic', '/event_bag/trigger').value,
                                     self._on_trigger, 20)
            self.create_service(Trigger, p('save_service', '/event_bag/save').value,
                                self._on_save)
            if self.diagnostics is not None:
                self.create_subscription(DiagnosticArray,
                                         p('diagnostics_topic', '/diagnostics').value,
                                         self._on_diagnostics, 20)
            self.snapshot_pub = self.create_publisher(
                String, p('snapshot_topic', '/event_bag/snapshots').value, 10)
            self.snapshot_client = self.create_client(Snapshot, f'{self.recorder}/snapshot')
            self.create_timer(0.1, self._tick)

        def _now(self):
            return self.get_clock().now().nanoseconds * 1e-9

        def add(self, event: Event):
            """Schedule a snapshot for this event (if it passes the filter)."""
            due = self.scheduler.add(self._now(), event, time.time())
            if due is not None:
                self.get_logger().info(
                    f'event {event.kind}: {event.summary!r}; snapshot in '
                    f'{max(0.0, due - self._now()):.1f} s')
            return due

        def _on_trigger(self, msg):
            self.add(parse_trigger(msg.data))

        def _on_save(self, _request, response):
            due = self.add(Event(kind='manual', summary='save requested', severity=3,
                                 source='save_service'))
            response.success = due is not None
            response.message = (f'snapshot in {max(0.0, due - self._now()):.1f} s'
                                if due is not None else 'filtered out (min_severity)')
            return response

        def _on_diagnostics(self, msg):
            for status in msg.status:
                event = self.diagnostics.update(status.name, level_value(status.level),
                                                status.message)
                if event is not None:
                    self.add(event)

        def _tick(self):
            events = self.scheduler.take_if_due(self._now())
            if events is None:
                return
            record = {'snapshot_wall': round(time.time(), 3), 'events': events}
            if not self.snapshot_client.service_is_ready():
                record['ok'] = False
                record['error'] = f'{self.recorder}/snapshot not available'
                self.get_logger().warning(
                    f'event snapshot skipped: {self.recorder}/snapshot is not available '
                    '(is the ring recorder running?)', throttle_duration_sec=60.0)
                self._report(record)
                return
            future = self.snapshot_client.call_async(Snapshot.Request())
            future.add_done_callback(lambda done, r=record: self._on_written(done, r))

        def _on_written(self, future, record):
            error = future.exception()
            ok = error is None and bool(getattr(future.result(), 'success', True))
            record['ok'] = ok
            if ok:
                self.get_logger().info(f"event snapshot written ({len(record['events'])} "
                                       'event(s))')
            else:
                record['error'] = str(error) if error else 'recorder reported failure'
                self.get_logger().error(f"event snapshot failed: {record['error']}")
            self._report(record)

        def _report(self, record):
            self.snapshot_pub.publish(String(data=json.dumps(record)))
            if self.events_log is None:
                return
            try:
                self.events_log.parent.mkdir(parents=True, exist_ok=True)
                with self.events_log.open('a') as stream:
                    stream.write(json.dumps(record) + '\n')
            except OSError as exc:
                self.get_logger().warning(f'cannot write {self.events_log}: {exc}')

    rclpy.init()
    node = EventSnapshot()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
