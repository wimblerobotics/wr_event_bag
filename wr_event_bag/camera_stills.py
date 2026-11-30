# Copyright 2026 Wimble Robotics
# SPDX-License-Identifier: Apache-2.0
"""Republish one frame per camera every ``period_s`` for the main bag.

The full camera streams are the bulk of a bag (on Titania 26 GB/h of 29 GB/h).
With them in the event ring only, the main bag records these stills
instead: the latest frame of each input every ``period_s``, copied unchanged
to ``<output_prefix>/<input topic with slashes as underscores>``. A frame is
never published twice, so a stopped camera produces no stills.
"""


def still_topic(topic: str, prefix: str = '/stills') -> str:
    """'/camera/image_raw/compressed' -> '/stills/camera_image_raw_compressed'."""
    return '/' + prefix.strip('/') + '/' + topic.strip('/').replace('/', '_')


class LatestFrames:
    """The newest frame per topic since the last release (no ROS)."""

    def __init__(self):
        """Start empty."""
        self.latest = {}

    def keep(self, topic: str, msg) -> None:
        """Remember the newest frame of ``topic``."""
        self.latest[topic] = msg

    def release(self) -> list:
        """(topic, frame) pairs to publish now; each frame is released once."""
        frames, self.latest = list(self.latest.items()), {}
        return frames


def main():
    """Run the camera_stills node."""
    from rcl_interfaces.msg import ParameterDescriptor, ParameterType
    import rclpy
    from rclpy.executors import ExternalShutdownException
    from rclpy.node import Node
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import CompressedImage, Image

    class CameraStills(Node):
        """Keep the latest frame of each camera; publish it every period."""

        def __init__(self):
            super().__init__('camera_stills')
            strings = ParameterDescriptor(type=ParameterType.PARAMETER_STRING_ARRAY)
            topics = list(self.declare_parameter('topics', [], strings).value or [])
            period = float(self.declare_parameter('period_s', 10.0).value)
            prefix = str(self.declare_parameter('output_prefix', '/stills').value)
            kind = str(self.declare_parameter('image_type', 'compressed').value)
            if kind not in ('compressed', 'raw'):
                raise ValueError(f"image_type must be 'compressed' or 'raw', not {kind!r}")
            msg_type = CompressedImage if kind == 'compressed' else Image
            if not topics:
                self.get_logger().warning('no topics configured; nothing to republish')
            self.frames = LatestFrames()
            self.pubs = {}
            for topic in topics:
                self.pubs[topic] = self.create_publisher(msg_type, still_topic(topic, prefix), 2)
                self.create_subscription(msg_type, topic,
                                         lambda msg, t=topic: self.frames.keep(t, msg),
                                         qos_profile_sensor_data)
                self.get_logger().info(f'{topic} -> {still_topic(topic, prefix)} every '
                                       f'{period:g} s')
            self.create_timer(period, self._publish)

        def _publish(self):
            for topic, msg in self.frames.release():
                self.pubs[topic].publish(msg)

    rclpy.init()
    node = CameraStills()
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
