# Changelog

## 1.0.0 (2026-11-30)

First release, extracted from the Titania robot (`wimblerobotics/titania` at `ec915ba`):
the event ring recorder in `titania_bringup/launch/titania_launch.py`, the snapshot
part of `titania_bringup/incident_monitor.py`, and `camera_stills.py`.

Changes from the Titania version:

- Events come from a JSON trigger topic, a save service, or `/diagnostics` level
  changes, instead of `titania_interfaces/Incident`. Titania's incident detectors
  and its pause of the main bag on the dock stay in Titania.
- The ring recorder's command adapts to the installed rosbag2
  (`--max-cache-duration`, `--node-name`, `--repeat-transient-local`, `--topics`).
- Snapshot timing moved to a ROS-free `SnapshotScheduler` with tests. Snapshot
  results are published on `/event_bag/snapshots` and logged with an `ok` flag.
- `camera_stills` has no default topics, a configurable output prefix, and raw
  `sensor_msgs/Image` support.
- Launch file, configuration, examples and documentation.
