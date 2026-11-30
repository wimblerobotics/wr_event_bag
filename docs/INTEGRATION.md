# Adding event bags to your robot

- [1. Decide what goes where](#1-decide-what-goes-where)
- [2. Size the ring](#2-size-the-ring)
- [3. Launch it](#3-launch-it)
- [4. Raise events](#4-raise-events)
- [5. Read an event bag](#5-read-an-event-bag)
- [6. Check that it works](#6-check-that-it-works)

## 1. Decide what goes where

A robot usually wants two recordings:

| Recording | Holds | Written |
|---|---|---|
| **Main bag** (your existing `ros2 bag record`) | Everything small that explains a run: TF, odometry, IMU, scans, AMCL, plans, velocity commands, diagnostics, `/rosout`, and the **stills** | All the time |
| **Event ring** (this package) | The heavy topics: compressed camera images, depth images, point clouds, and costmap update streams | Only around events |

Measure before you split. `ros2 bag info` on a few minutes of a full recording shows each
topic's size. On Titania, on 2026-11-23:

| Topics | Share of 29 GB/h |
|---|---|
| Two OAK-D cameras (RGB, depth, point clouds) | 26 GB/h |
| Costmaps (all layers and update streams) | 2.3 GB/h |
| Everything else | 1.4 GB/h |

Put a topic in **both** recordings if you want it in the main bag and also in every event
bag: TF, `/tf_static` and odometry make an event bag readable on its own.

## 2. Size the ring

The ring lives in memory. It needs about

```text
bytes per second of the ring topics × ring_s
```

`ros2 topic bw <topic>` gives each topic's rate. Titania's cameras were about 7 MB/s, so
15 s is about 110 MB, matching its 110-130 MB event bags.

- **New rosbag2** (`ros2 bag record --help` lists `--max-cache-duration`): the ring holds
  `ring_s` seconds. `max_cache_size` is only a safety cap; keep it well above the
  expected size (default 800 MB).
- **Older rosbag2**: the ring holds whatever fits in `max_cache_size` bytes. Set it to
  your rate × `ring_s`, plus a margin. The launch file logs a warning that says so.

Choose `ring_s` and `post_event_s` together. The bag holds `ring_s − post_event_s`
seconds before the event and `post_event_s` after. With 15 and 5 that is 10 s before and
5 s after, which has been about right for bumps and stalls. Use a longer ring if your
events are slow to notice; a localization failure is often detected a few seconds after
its cause.

## 3. Launch it

From the command line, as in the README, or from your bringup:

```python
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare

RING_TOPICS = [
    '/camera/color/image_raw/compressed',
    '/camera/depth/image_raw/compressedDepth',
    '/camera/depth/points',
    '/local_costmap/costmap_updates',
    '/tf', '/tf_static', '/odom',
]

event_bag = IncludeLaunchDescription(
    PythonLaunchDescriptionSource(PathJoinSubstitution([
        FindPackageShare('wr_event_bag'), 'launch', 'event_bag.launch.py'])),
    launch_arguments={
        'ring_topics': ' '.join(RING_TOPICS),
        'output': '/home/robot/bags/run_20261130_events',   # next to the main bag
        'stills_topics': '/camera/color/image_raw/compressed',
        'qos_overrides': '/path/to/rosbag_qos.yaml',        # if your recorder uses one
    }.items(),
)
```

Then add the stills (`/stills/...`) to your **main** recorder's topic list, and take the
heavy topics out of it.

Notes:

- `output` must not exist; rosbag2 refuses to reuse a bag folder. Name it after the run:
  Titania uses `<main bag>_events`.
- Images: record the **compressed** topics (`.../compressed`, `.../compressedDepth`). A
  raw 640×400 RGB stream is about 11 MB/s at 15 fps; JPEG is a tenth of that.
- QoS: if a topic is published best-effort, or transient-local, and the recorder does not
  match it, nothing is recorded. Use the same `--qos-profile-overrides-path` file as your
  main recorder.
- `repeat_transient_local` (default `/tf_static /robot_description /map`) repeats latched
  topics into every snapshot, so each event bag has its static transforms. This needs a
  rosbag2 that supports it.
- Several rings (for example cameras for 15 s, and something slow for 60 s) are several
  launches with different `recorder_name`, `output`, and `trigger_topic`/`save_service`.

## 4. Raise events

There are three sources, all optional.

**Topic** `/event_bag/trigger` (`std_msgs/String`), from any node. A JSON object (`kind`,
`summary`, `severity`, `source`, plus any extra keys you want logged), or plain text.

Python:

```python
import json
from std_msgs.msg import String

self.event_pub = self.create_publisher(String, '/event_bag/trigger', 10)
...
self.event_pub.publish(String(data=json.dumps({
    'kind': 'plan_failed', 'summary': f'no path to {goal_name}', 'severity': 'warn'})))
```

C++:

```cpp
auto pub = create_publisher<std_msgs::msg::String>("/event_bag/trigger", 10);
std_msgs::msg::String msg;
msg.data = R"({"kind": "stall", "summary": "left wheel stalled", "severity": "alert"})";
pub->publish(msg);
```

`examples/trigger_example.py` turns a bumper into events. Publish once per occurrence,
not once per sensor message. Repeated triggers merge into one snapshot anyway, but the
log stays readable.

**Service** `/event_bag/save` (`std_srvs/Trigger`): "save now", for a person (a button,
a chat command, `ros2 service call`). It is logged as a CRITICAL `manual` event.

**Diagnostics** (`diagnostics_min_level`: 1 WARN, 2 ERROR): an event whenever a
`/diagnostics` status *enters* that level. A status that stays in ERROR does not trigger
again; it has to recover first. `diagnostics_ignore_prefixes` skips noisy sources. This
gives event bags for every driver that reports problems, with no code.

Filter with `min_severity` and `ignore_kind_prefixes`. Titania ignores `wifi_` events,
since a camera recording says nothing about Wi-Fi.

## 5. Read an event bag

The event folder holds bag files and `events.jsonl`. Each line is one snapshot:

```json
{"snapshot_wall": 1764387512.4, "ok": true, "events": [
  {"stamp": 1764387507.3, "wall": 1764387507.3, "severity": "ALERT",
   "kind": "stall", "summary": "left wheel stalled", "source": "drive_monitor"}]}
```

`snapshot_wall` is when it was written. Each event's `wall` time is about 5 s earlier.
The same record is published on `/event_bag/snapshots`, for notifiers, dashboards, or
copying the bag off the robot.

```bash
ros2 bag info ~/bags/run_20261130_events
ros2 bag play ~/bags/run_20261130_events --start-offset 10   # or open it in Foxglove / RViz
```

To see one event, play the file whose time range contains the event's `wall` time.

## 6. Check that it works

1. Start everything. The launch log prints the recorder command and any warnings about
   your rosbag2 version.
2. `ros2 service list | grep snapshot` shows `/bag_ring/snapshot` (or
   `/rosbag2_recorder/snapshot` on an old rosbag2).
3. `ros2 service call /event_bag/save std_srvs/srv/Trigger` replies "snapshot in 5.0 s".
4. After 5 s: a new file appears in the event folder, a line in `events.jsonl` with
   `"ok": true`, and a message on `/event_bag/snapshots`.
5. `ros2 bag info` on it shows about `ring_s` seconds of every ring topic, with the
   expected message counts (rate × seconds).
