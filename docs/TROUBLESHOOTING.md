# Troubleshooting

| Symptom | Likely cause | What to do |
|---|---|---|
| Launch stops: "no --snapshot-mode" | ROS not sourced in the launching shell, or rosbag2 older than Jazzy | Source ROS; check `ros2 bag record --help` |
| Launch stops: "needs at least one topic" | `ring_topics` empty | Set it |
| Recorder exits at once; launch log says the folder exists | `output` already exists | Use a new folder per run |
| "event snapshot skipped: /bag_ring/snapshot is not available" | Recorder not running, or a different node name | `ros2 node list`; on old rosbag2 it is `/rosbag2_recorder` (the launch file handles that; check if you started the nodes yourself) |
| Snapshot `"ok": true` but a topic is missing from the event bag | QoS mismatch (best-effort or transient-local publisher), or the topic name is wrong | `ros2 topic info -v <topic>`; give the recorder the same QoS overrides as your main recorder |
| Event bags shorter than `ring_s` | Old rosbag2: `max_cache_size` too small for the topics' rate. New rosbag2: the cap was hit | Raise `max_cache_size` to rate × seconds × 1.5 |
| Event bags hold nothing before the event | `post_event_s` ≥ `ring_s` (the node warns at startup) | Shorter `post_event_s` or a longer ring |
| No `/tf_static` in later event bags | rosbag2 without `--repeat-transient-local` (warned at launch) | Keep `/tf_static` in the main bag and combine them, or upgrade |
| Memory grows | The ring itself (rate × `ring_s`) | Fewer or compressed topics, shorter ring |
| Main recording drops messages since adding the ring | Two recorders subscribing to heavy topics on a loaded PC | Check CPU; keep raw images out of both, record compressed |
| Too many event bags | A noisy event source | `min_severity`, `ignore_kind_prefixes`, `diagnostics_ignore_prefixes`, or a longer `min_snapshot_gap_s` |
| Stills topic silent | The camera stopped (frames are never repeated), the wrong `image_type`, or a QoS mismatch | `ros2 topic hz` on the input; `image_type: raw` for `sensor_msgs/Image` |
