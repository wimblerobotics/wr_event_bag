# Copyright 2026 Wimble Robotics
# SPDX-License-Identifier: Apache-2.0
"""The ring recorder command adapts to the installed rosbag2."""

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wr_event_bag.recorder_command import (  # noqa: E402
    build_record_command, describe, split_topics)

# Excerpts in the style of `ros2 bag record --help`.
NEW_ROSBAG2 = """
  --topics TOPICS [TOPICS ...]
  --node-name NODE_NAME
  --snapshot-mode       Enable snapshot mode
  --max-cache-size MAX_CACHE_SIZE
  --max-cache-duration MAX_CACHE_DURATION
  --repeat-transient-local REPEAT_TRANSIENT_LOCAL [...]
  --disable-keyboard-controls
"""
OLD_ROSBAG2 = """
  --snapshot-mode       Enable snapshot mode
  --max-cache-size MAX_CACHE_SIZE
"""
TOPICS = ['/camera/image_raw/compressed', '/tf']


def test_new_rosbag2_bounds_the_ring_by_time():
    command = build_record_command(NEW_ROSBAG2, '/bags/ev', TOPICS, 15, 800000000,
                                   repeat_transient_local=['/tf_static'],
                                   qos_overrides='/q.yaml', storage_preset='zstd_fast')
    cmd = command.cmd
    assert cmd[:5] == ['ros2', 'bag', 'record', '-o', '/bags/ev']
    assert cmd[cmd.index('--max-cache-size') + 1] == '800000000'
    assert cmd[cmd.index('--max-cache-duration') + 1] == '15'
    assert cmd[cmd.index('--node-name') + 1] == 'bag_ring'
    assert cmd[cmd.index('--repeat-transient-local') + 1] == '/tf_static'
    assert cmd[cmd.index('--qos-profile-overrides-path') + 1] == '/q.yaml'
    assert cmd[cmd.index('--storage-preset-profile') + 1] == 'zstd_fast'
    assert cmd[-3:] == ['--topics', *TOPICS]
    assert '--disable-keyboard-controls' in cmd and '--include-hidden-topics' in cmd
    assert command.node_name == '/bag_ring'
    assert command.warnings == []


def test_old_rosbag2_falls_back_and_says_so():
    command = build_record_command(OLD_ROSBAG2, '/bags/ev', TOPICS, 15, 800000000,
                                   repeat_transient_local=['/tf_static'])
    assert '--max-cache-duration' not in command.cmd
    assert '--node-name' not in command.cmd
    assert '--repeat-transient-local' not in command.cmd
    assert command.cmd[-2:] == TOPICS and '--topics' not in command.cmd
    assert command.node_name == '/rosbag2_recorder'
    text = ' '.join(command.warnings)
    assert 'max-cache-duration' in text and 'node-name' in text and 'transient' in text


def test_missing_snapshot_mode_or_topics_is_an_error():
    with pytest.raises(RuntimeError):
        build_record_command('', '/b', TOPICS, 15, 1)
    with pytest.raises(ValueError):
        build_record_command(NEW_ROSBAG2, '/b', [], 15, 1)


def test_split_topics_and_describe():
    assert split_topics(' /a, /b  /c,,') == ['/a', '/b', '/c']
    command = build_record_command(NEW_ROSBAG2, '/bags/my events', ['/a'], 2.5, 10)
    assert "'/bags/my events'" in describe(command)
    assert command.cmd[command.cmd.index('--max-cache-duration') + 1] == '2.5'
