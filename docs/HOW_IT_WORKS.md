# How it works

## The ring: rosbag2 snapshot mode

`ros2 bag record --snapshot-mode` subscribes to its topics like any recorder, but keeps
the messages in a circular buffer in memory instead of writing them. When its `snapshot`
service (`rosbag2_interfaces/srv/Snapshot`, at `/<recorder node>/snapshot`) is called, it
writes the whole buffer to the bag. Each snapshot is a separate file in the bag folder.
Between snapshots nothing reaches the disk, so recording heavy topics costs memory and a
little CPU, but no storage.

The buffer is bounded by:

- `--max-cache-size` (bytes), in every rosbag2 with snapshot mode; and
- `--max-cache-duration` (seconds), in recent rosbag2 only. It is in Rolling's
  changelog, not in Jazzy's or Kilted's.

`event_bag.launch.py` runs `ros2 bag record --help`, and builds the command from what the
installed rosbag2 offers (`recorder_command.py`):

| Feature | When it is missing |
|---|---|
| `--max-cache-duration` | The ring is bounded by `max_cache_size` only. Size it as rate × seconds (warning logged) |
| `--node-name` | The recorder is `/rosbag2_recorder`. `event_snapshot` is pointed there automatically |
| `--repeat-transient-local` | Latched topics are only in the first snapshot (warning logged) |
| `--topics` | Topics are passed positionally |
| `--snapshot-mode` | The launch stops with an error (ROS 2 Jazzy or newer needed) |

## Timing: before and after the event

Events are noticed when they happen, but the interesting part is often what led to them,
and what happened just after. So the snapshot is not taken at once:

```text
         ring_s (15 s)
  |<------------------------------>|
  |      10 s before     | 5 s after|
  ---------------------- E ---------S-->  time
                         event      snapshot = event + post_event_s
```

`SnapshotScheduler` (`scheduler.py`, no ROS) implements this:

- An event at time *t* schedules a snapshot at `max(t + post_event_s, last snapshot +
  min_snapshot_gap_s)`, unless one is already scheduled.
- Events that arrive before the scheduled snapshot join it. A wheel stall is often also
  an IMU shock and a current spike: that gives one bag listing three events, not three
  overlapping bags.
- Snapshots are at least `min_snapshot_gap_s` (8 s) apart. A storm of events cannot keep
  the disk busy; it gives a bag every 8 s, each covering the 15 s before it.

The defaults are 15 s, 5 s and 8 s. On Titania that gave three event bags in a 6-minute
loop with two door-lip lurches and a docking.

## Event sources

- **Trigger topic.** JSON, or plain text, parsed by `parse_trigger`. Unknown severities
  become WARN. Non-JSON text becomes a `manual` event with that summary.
- **Save service.** A CRITICAL `manual` event. The reply says when the snapshot will be
  taken (after the post-event delay, or later if the minimum gap applies).
- **Diagnostics.** `DiagnosticsWatcher` remembers each status's last level, and raises an
  event only on a rise to `diagnostics_min_level` or above. A driver that sits in ERROR
  and publishes at 1 Hz produces one event, not one per second.

## After a snapshot

`event_snapshot` publishes the record (`snapshot_wall`, `ok`, `events`, and `error` if it
failed) on `/event_bag/snapshots`, and appends it to `events_log`. The launch file puts
that log in the bag folder as `events.jsonl`. If the recorder's service is not available,
the snapshot is reported with `"ok": false` and a warning, at most once a minute.

## Stills

`camera_stills` keeps the newest frame of each input topic, and publishes it every
`period_s` on `/stills/<topic with slashes as underscores>`, unchanged: same message,
same stamp. Frames are cleared after publishing, so a camera that stopped gives no stills
instead of the same old frame forever. The main bag then holds a 10 s visual timeline
for about a hundredth of the video's size (one frame in 150 at 15 fps).

## Cost

- **Memory:** the ring's size (rate × `ring_s`), plus the recorder's normal overhead.
- **CPU:** the recorder stores serialized messages without decoding them, so the cost is
  mostly the subscriptions and copying. On a loaded computer, heavy subscriptions still
  matter: Titania's navigation controller missed its 20 Hz rate when *full* camera
  streams went to the main bag. Measure your own load (`top`, or a load monitor
  recorded in the bag) after adding the ring.
- **Disk:** one ring's worth per snapshot. The minimum gap bounds the rate.
