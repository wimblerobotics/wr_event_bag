# Parameters

## Launch arguments (`event_bag.launch.py`)

| Argument | Default | Meaning |
|---|---|---|
| `ring_topics` | (required) | Topics kept in the ring, separated by spaces or commas |
| `output` | `~/bags/events_<date>_<time>` | Event bag folder. It must not exist yet |
| `ring_s` | `15` | Seconds the ring holds (time-bounded only on rosbag2 with `--max-cache-duration`) |
| `max_cache_size` | `800000000` | Ring memory limit in bytes: a cap on new rosbag2, *the* bound on old |
| `recorder_name` | `bag_ring` | Recorder node name; its service is `/<name>/snapshot` |
| `qos_overrides` | `''` | rosbag2 QoS override YAML for the ring topics |
| `repeat_transient_local` | `/tf_static /robot_description /map` | Latched topics repeated in every snapshot (if supported) |
| `storage_preset` | `''` | rosbag2 storage preset, e.g. `zstd_fast` |
| `params_file` | package `config/event_bag.yaml` | Parameters for both nodes |
| `stills_topics` | `''` | Camera topics for `camera_stills`; empty = do not start it |
| `stills_period_s` | `10` | Seconds between stills |
| `use_sim_time` | `false` | Simulation clock (also passed to the recorder) |

## `event_snapshot`

| Parameter | Default | Meaning |
|---|---|---|
| `recorder` | `/bag_ring` | Recorder node (set by the launch file) |
| `ring_s` | `15.0` | Ring length; only used to warn when `post_event_s` is too long |
| `post_event_s` | `5.0` | Snapshot this long after the first event of a batch |
| `min_snapshot_gap_s` | `8.0` | Minimum time between snapshots |
| `min_severity` | `0` | Ignore events below this (0 INFO, 1 WARN, 2 ALERT, 3 CRITICAL) |
| `ignore_kind_prefixes` | `[]` | Ignore events whose `kind` starts with one of these |
| `events_log` | `''` | JSON-lines log of snapshots (the launch file sets `<output>/events.jsonl`) |
| `trigger_topic` | `/event_bag/trigger` | `std_msgs/String` events |
| `save_service` | `/event_bag/save` | `std_srvs/Trigger` "save now" |
| `snapshot_topic` | `/event_bag/snapshots` | `std_msgs/String` record of each snapshot |
| `diagnostics_min_level` | `-1` | `-1` off; otherwise raise an event when a status enters this level (1 WARN, 2 ERROR, 3 STALE) |
| `diagnostics_topic` | `/diagnostics` | Diagnostics input |
| `diagnostics_ignore_prefixes` | `[]` | Status names to ignore |

## `camera_stills`

| Parameter | Default | Meaning |
|---|---|---|
| `topics` | `[]` | Input image topics (set by the launch file's `stills_topics`) |
| `period_s` | `10.0` | Seconds between stills |
| `output_prefix` | `/stills` | Output namespace: `/stills/<topic with / as _>` |
| `image_type` | `compressed` | `compressed` (`sensor_msgs/CompressedImage`) or `raw` (`sensor_msgs/Image`) |
