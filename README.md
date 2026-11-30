# wr_event_bag

**Record everything, keep only what matters.** Camera streams and point clouds are the
bulk of a robot's bag files, and most of those hours show nothing interesting. This
package keeps the heavy topics in a **memory ring buffer** (rosbag2 snapshot mode) that
always holds the last 15 seconds. It writes them to disk only around an **event**: a
bump, a stall, a failed plan, an operator pressing "save". Each event bag holds about 10 s
before the event and 5 s after.

The package has two nodes and a launch file:

| Piece | What it does |
|---|---|
| `event_bag.launch.py` | Starts the ring recorder (`ros2 bag record --snapshot-mode`), with the command built for whichever rosbag2 you have installed |
| `event_snapshot` | Takes events from a topic, a service, or `/diagnostics`. It calls the recorder's snapshot service a few seconds later, merges bursts of events into one bag, and logs every snapshot |
| `camera_stills` | Optional. Republishes one frame per camera every 10 s for your *main* bag, so it keeps a visual timeline without the video's size |

From Wimble Robotics' Titania house-patrol robot: moving the cameras from the main bag to
the ring cut the main bag from **29 GB/h to 1.4 GB/h**. Each event bag was 110-130 MB,
holding 225 frames per camera from 10 s before to 5 s after the incident.

## Quick start

```bash
cd ~/ros2_ws/src
git clone https://github.com/wimblerobotics/wr_event_bag.git
cd ~/ros2_ws
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install --packages-select wr_event_bag
source install/setup.bash

ros2 launch wr_event_bag event_bag.launch.py \
    ring_topics:="/camera/image_raw/compressed /camera/depth/points /tf /tf_static" \
    stills_topics:="/camera/image_raw/compressed"

# Something interesting happened:
ros2 topic pub --once /event_bag/trigger std_msgs/msg/String \
    "{data: '{\"kind\": \"test\", \"summary\": \"hello\"}'}"
# or
ros2 service call /event_bag/save std_srvs/srv/Trigger
```

Five seconds later, `~/bags/events_<date>_<time>/` holds a new bag file covering the
event, and `events.jsonl` in the same folder says which event it was for.

## Raising events from your code

Publish a JSON object on `/event_bag/trigger` (`std_msgs/String`):

```json
{"kind": "stall", "summary": "left wheel stalled 2.1 s", "severity": "alert", "source": "drive_monitor"}
```

Every key is optional. `severity` is 0-3, or one of `info`, `warn`, `alert`, `critical`.
Extra keys are kept in the log. Plain text also works, and becomes the summary. Set
`diagnostics_min_level: 2` and every `/diagnostics` status that *enters* ERROR raises an
event too, with no code at all. [docs/INTEGRATION.md](docs/INTEGRATION.md) has Python
and C++ examples.

## Documentation

| Document | Contents |
|---|---|
| [docs/INTEGRATION.md](docs/INTEGRATION.md) | Choosing topics, sizing memory, running beside your main recorder, raising events, reading event bags |
| [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) | rosbag2 snapshot mode, event timing, rosbag2 version differences |
| [docs/PARAMETERS.md](docs/PARAMETERS.md) | Launch arguments and node parameters |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Empty or missing event bags, memory, dropped frames |

## Requirements

- ROS 2 with rosbag2 snapshot mode (Jazzy or newer). The time-bounded ring
  (`--max-cache-duration`) needs a recent rosbag2. On older ones the ring is bounded by
  memory size instead, and the launch file tells you so.
- Python 3; no packages beyond ROS.

## Tests

```bash
colcon test --packages-select wr_event_bag && colcon test-result --verbose
```

They cover the snapshot timing (post-event delay, merged bursts, minimum gap), trigger
parsing, diagnostics edges, the stills buffer, and the recorder command for old and new
rosbag2.

## License

Apache-2.0. Copyright 2026 Wimble Robotics. Issues and pull requests are welcome on GitHub.
