# Copyright 2026 Wimble Robotics
# SPDX-License-Identifier: Apache-2.0
"""Build the ``ros2 bag record --snapshot-mode`` command for the ring buffer.

rosbag2's command line changes between ROS 2 releases. ``--max-cache-duration``
(a ring bounded by time) is recent; older releases bound the ring only by
``--max-cache-size`` (bytes). ``--node-name``, ``--topics`` and
``--repeat-transient-local`` also come and go. The command is built from the
installed ``ros2 bag record --help`` text, leaving out what it does not
support and saying so.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import shlex
import subprocess
from typing import Sequence

DEFAULT_NODE_NAME = 'rosbag2_recorder'   # rosbag2's own name without --node-name


@dataclass
class RecorderCommand:
    """The command line, the recorder node name it gives, and any warnings."""

    cmd: list
    node_name: str
    warnings: list = field(default_factory=list)


def split_topics(text: str) -> list:
    """Topics from a launch argument: separated by spaces and/or commas."""
    return [t for t in text.replace(',', ' ').split() if t]


def record_help() -> str:
    """The installed ``ros2 bag record --help`` text ('' if it cannot run)."""
    try:
        result = subprocess.run(['ros2', 'bag', 'record', '--help'], capture_output=True,
                                text=True, timeout=30, check=False)
    except (OSError, subprocess.SubprocessError):
        return ''
    return result.stdout + result.stderr


def build_record_command(help_text: str, output: str, topics: Sequence[str],
                         ring_s: float, max_cache_bytes: int,
                         node_name: str = 'bag_ring', qos_overrides: str = '',
                         repeat_transient_local: Sequence[str] = (),
                         include_hidden_topics: bool = True,
                         storage_preset: str = '') -> RecorderCommand:
    """Return the ring recorder's command for the rosbag2 described by ``help_text``."""
    if not topics:
        raise ValueError('the ring buffer needs at least one topic (ring_topics)')
    if '--snapshot-mode' not in help_text:
        raise RuntimeError('this rosbag2 has no --snapshot-mode (ROS 2 Jazzy or newer needed); '
                           'is ROS sourced?')

    def supported(flag: str) -> bool:
        return f'{flag} ' in help_text or f'{flag}\n' in help_text or f'{flag},' in help_text

    warnings = []
    cmd = ['ros2', 'bag', 'record', '-o', output, '--snapshot-mode',
           '--max-cache-size', str(int(max_cache_bytes))]
    if supported('--max-cache-duration'):
        cmd += ['--max-cache-duration', f'{float(ring_s):g}']
    else:
        warnings.append(
            f'this rosbag2 has no --max-cache-duration: the ring holds what fits in '
            f'max_cache_size ({max_cache_bytes} bytes), not {ring_s:g} s. Size it as '
            'bytes per second of the ring topics x seconds (see docs/HOW_IT_WORKS.md)')
    effective_name = DEFAULT_NODE_NAME
    if supported('--node-name'):
        cmd += ['--node-name', node_name]
        effective_name = node_name
    else:
        warnings.append(f'this rosbag2 has no --node-name; the recorder is '
                        f'/{DEFAULT_NODE_NAME}')
    if supported('--disable-keyboard-controls'):
        cmd.append('--disable-keyboard-controls')
    if include_hidden_topics:
        cmd.append('--include-hidden-topics')
    if qos_overrides:
        cmd += ['--qos-profile-overrides-path', qos_overrides]
    if storage_preset:
        cmd += ['--storage-preset-profile', storage_preset]
    if repeat_transient_local:
        if supported('--repeat-transient-local'):
            cmd += ['--repeat-transient-local', *repeat_transient_local]
        else:
            warnings.append('this rosbag2 has no --repeat-transient-local: latched topics '
                            '(/tf_static, /map) may be missing from event bags')
    if supported('--topics'):
        cmd += ['--topics', *topics]
    else:
        cmd += list(topics)
    return RecorderCommand(cmd, '/' + effective_name.lstrip('/'), warnings)


def describe(command: RecorderCommand) -> str:
    """The command as one shell-quoted line, for logs."""
    return ' '.join(shlex.quote(part) for part in command.cmd)
