#!/usr/bin/env python3
# Copyright 2026 Wimble Robotics
# SPDX-License-Identifier: Apache-2.0
"""Raise an event-bag event from your own node: here, when a bumper is pressed.

Any node can do this: publish a JSON object on /event_bag/trigger. The
snapshot is written ``post_event_s`` later and covers the seconds around it.

    python3 trigger_example.py          # needs a std_msgs/Bool on /bumper
"""

import json

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import Bool, String


class BumperEvents(Node):
    """Publish an event on each bumper press."""

    def __init__(self) -> None:
        """Wire the bumper input and the trigger output."""
        super().__init__('bumper_events')
        self.trigger = self.create_publisher(String, '/event_bag/trigger', 10)
        self.pressed = False
        self.create_subscription(Bool, '/bumper', self.on_bumper, 10)

    def on_bumper(self, msg: Bool) -> None:
        """Raise one event per press, not one per message."""
        if msg.data and not self.pressed:
            self.trigger.publish(String(data=json.dumps({
                'kind': 'bumper', 'summary': 'front bumper pressed',
                'severity': 'alert', 'source': self.get_name()})))
        self.pressed = msg.data


def main() -> None:
    """Run the example node."""
    rclpy.init()
    node = BumperEvents()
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
