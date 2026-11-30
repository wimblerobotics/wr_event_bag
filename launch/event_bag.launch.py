# Copyright 2026 Wimble Robotics
# SPDX-License-Identifier: Apache-2.0
"""Start the event ring buffer: a snapshot-mode recorder, event_snapshot, camera stills.

Launch arguments:
    ring_topics: topics kept in the ring, separated by spaces or commas
        (required), e.g. "/camera/image_raw/compressed /scan /tf /tf_static".
    output: event bag directory; must not exist yet. Default
        ~/bags/events_<date>_<time>. Every snapshot adds a file to it.
    ring_s: seconds the ring holds (default 15). Only enforced by rosbag2
        releases with --max-cache-duration; otherwise max_cache_size decides.
    max_cache_size: ring memory limit in bytes (default 800000000).
    recorder_name: the recorder's node name (default bag_ring).
    qos_overrides: optional rosbag2 QoS override YAML for the ring topics.
    repeat_transient_local: latched topics repeated into every snapshot, where
        rosbag2 supports it (default "/tf_static /robot_description /map").
    storage_preset: optional rosbag2 storage preset, e.g. zstd_fast.
    params_file: parameters for event_snapshot and camera_stills (default:
        the package's config/event_bag.yaml).
    stills_topics: camera topics to republish as stills for the main bag,
        separated by spaces or commas ('' = no camera_stills node).
    stills_period_s: seconds between stills (default 10).
    use_sim_time: use the /clock topic.
"""

from datetime import datetime
import os
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, LogInfo, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

from wr_event_bag.recorder_command import (build_record_command, describe, record_help,
                                           split_topics)


def _arg(context, name: str) -> str:
    return context.perform_substitution(LaunchConfiguration(name))


def _setup(context):
    topics = split_topics(_arg(context, 'ring_topics'))
    output = _arg(context, 'output') or os.path.join(
        '~', 'bags', datetime.now().strftime('events_%Y%m%d_%H%M%S'))
    output = os.path.expanduser(output)
    ring_s = float(_arg(context, 'ring_s'))
    sim_time = _arg(context, 'use_sim_time').lower() in ('true', '1')
    command = build_record_command(
        record_help(), output, topics, ring_s, int(_arg(context, 'max_cache_size')),
        node_name=_arg(context, 'recorder_name'),
        qos_overrides=_arg(context, 'qos_overrides'),
        repeat_transient_local=split_topics(_arg(context, 'repeat_transient_local')),
        storage_preset=_arg(context, 'storage_preset'))
    if sim_time:
        command.cmd.append('--use-sim-time')
    actions = [LogInfo(msg=f'[event_bag] {warning}') for warning in command.warnings]
    actions.append(LogInfo(msg=f'[event_bag] ring recorder: {describe(command)}'))
    actions.append(ExecuteProcess(cmd=command.cmd, output='log'))
    params = [_arg(context, 'params_file'),
              {'recorder': command.node_name, 'ring_s': ring_s,
               'events_log': os.path.join(output, 'events.jsonl'),
               'use_sim_time': sim_time}]
    actions.append(Node(package='wr_event_bag', executable='event_snapshot',
                        name='event_snapshot', output='screen', parameters=params))
    stills = split_topics(_arg(context, 'stills_topics'))
    if stills:
        actions.append(Node(
            package='wr_event_bag', executable='camera_stills', name='camera_stills',
            output='screen',
            parameters=[_arg(context, 'params_file'),
                        {'topics': stills, 'period_s': float(_arg(context, 'stills_period_s')),
                         'use_sim_time': sim_time}]))
    return actions


def generate_launch_description() -> LaunchDescription:
    """Build the launch description."""
    share = Path(get_package_share_directory('wr_event_bag'))
    args = [
        ('ring_topics', '', 'Topics kept in the ring (spaces or commas)'),
        ('output', '', 'Event bag directory (default ~/bags/events_<date>_<time>)'),
        ('ring_s', '15', 'Seconds kept in the ring'),
        ('max_cache_size', '800000000', 'Ring memory limit, bytes'),
        ('recorder_name', 'bag_ring', 'Ring recorder node name'),
        ('qos_overrides', '', 'rosbag2 QoS override YAML (optional)'),
        ('repeat_transient_local', '/tf_static /robot_description /map',
         'Latched topics repeated in every snapshot (if supported)'),
        ('storage_preset', '', 'rosbag2 storage preset, e.g. zstd_fast (optional)'),
        ('params_file', str(share / 'config' / 'event_bag.yaml'), 'Node parameters'),
        ('stills_topics', '', 'Camera topics to republish as stills (optional)'),
        ('stills_period_s', '10', 'Seconds between stills'),
        ('use_sim_time', 'false', 'Use simulation time'),
    ]
    return LaunchDescription(
        [DeclareLaunchArgument(name, default_value=default, description=text)
         for name, default, text in args] + [OpaqueFunction(function=_setup)])
