# Copyright 2026 Wimble Robotics
# SPDX-License-Identifier: Apache-2.0
"""Still topic names and the publish-once frame buffer."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wr_event_bag.camera_stills import LatestFrames, still_topic  # noqa: E402


def test_still_topic_names():
    assert still_topic('/oakd_top/rgb/image_raw/compressed') == (
        '/stills/oakd_top_rgb_image_raw_compressed')
    assert still_topic('camera/image', '/my/stills/') == '/my/stills/camera_image'


def test_each_frame_is_released_once_and_only_the_newest():
    frames = LatestFrames()
    frames.keep('/a', 'a1')
    frames.keep('/a', 'a2')
    frames.keep('/b', 'b1')
    assert sorted(frames.release()) == [('/a', 'a2'), ('/b', 'b1')]
    assert frames.release() == []          # a stopped camera gives no stills
