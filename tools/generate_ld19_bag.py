#!/usr/bin/env python3
"""Write a deterministic LD19-like LaserScan rosbag2 (mcap).

Run inside the pinned ``ros:lyrical`` image so the CDR encoding matches CI::

    image=$(awk '/^FROM / { print $2; exit }' docker/Dockerfile)
    docker run --rm -v "$PWD":/ws -w /ws "$image" \\
      python3 tools/generate_ld19_bag.py

The bag is a few seconds of ``sensor_msgs/LaserScan`` on ``/scan``:
``frame_id`` ``laser_frame``, 10 Hz, ranges in 0.02–12 m, 450 points per
revolution. Output is ``ros2_ws/src/nomad_bringup/bags/ld19_synth`` and must
stay under 1 MB. Nothing in the message contents depends on the wall clock.
"""

from __future__ import annotations

import math
from pathlib import Path
import shutil
import sys

from rclpy.serialization import serialize_message
import rosbag2_py
from sensor_msgs.msg import LaserScan

TOPIC = '/scan'
FRAME = 'laser_frame'
POINTS = 450
RATE_HZ = 10.0
DURATION_SEC = 3.0
RANGE_MIN = 0.02
RANGE_MAX = 12.0
# Fixed epoch so a second run does not depend on when it is generated.
STAMP0_NS = 1_700_000_000 * 1_000_000_000
MAX_BYTES = 1_000_000

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'ros2_ws' / 'src' / 'nomad_bringup' / 'bags' / 'ld19_synth'


def ranges_for(scan_index: int) -> list[float]:
    """Return one revolution inside the LD19 range window."""
    values: list[float] = []
    phase = scan_index * 0.01
    for i in range(POINTS):
        angle = -math.pi + (2.0 * math.pi * i / POINTS)
        value = 2.0 + 1.2 * math.cos(angle) + 0.15 * math.sin(2.0 * angle + phase)
        if not RANGE_MIN <= value <= RANGE_MAX:
            raise RuntimeError(f'range {value} left [{RANGE_MIN}, {RANGE_MAX}]')
        values.append(value)
    return values


def build_scan(scan_index: int, stamp_ns: int) -> LaserScan:
    """Build one synthetic scan at ``stamp_ns``."""
    msg = LaserScan()
    msg.header.frame_id = FRAME
    msg.header.stamp.sec = int(stamp_ns // 1_000_000_000)
    msg.header.stamp.nanosec = int(stamp_ns % 1_000_000_000)
    increment = 2.0 * math.pi / POINTS
    msg.angle_min = -math.pi
    msg.angle_max = msg.angle_min + increment * (POINTS - 1)
    msg.angle_increment = increment
    msg.scan_time = 1.0 / RATE_HZ
    # N bins have N-1 intervals, matching the live driver contract.
    msg.time_increment = msg.scan_time / (POINTS - 1)
    msg.range_min = RANGE_MIN
    msg.range_max = RANGE_MAX
    msg.ranges = ranges_for(scan_index)
    msg.intensities = [float(i % 50) for i in range(POINTS)]
    return msg


def write_bag(destination: Path) -> None:
    """Replace ``destination`` with the synthetic mcap bag."""
    if destination.exists():
        shutil.rmtree(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    writer = rosbag2_py.SequentialWriter()
    writer.open(
        rosbag2_py.StorageOptions(uri=str(destination), storage_id='mcap'),
        rosbag2_py.ConverterOptions(
            input_serialization_format='cdr',
            output_serialization_format='cdr',
        ),
    )
    writer.create_topic(
        rosbag2_py.TopicMetadata(
            id=0,
            name=TOPIC,
            type='sensor_msgs/msg/LaserScan',
            serialization_format='cdr',
        )
    )
    count = int(DURATION_SEC * RATE_HZ)
    period_ns = int(1_000_000_000 / RATE_HZ)
    for index in range(count):
        stamp_ns = STAMP0_NS + index * period_ns
        payload = serialize_message(build_scan(index, stamp_ns))
        writer.write(TOPIC, payload, stamp_ns)
    writer.close()

    produced = list(destination.glob('*.mcap'))
    if len(produced) != 1:
        raise RuntimeError(f'expected one mcap in {destination}, found {produced}')
    # rosbag2 puts the wall clock in the default file name. The scan bytes do
    # not. Keep a stable name so regeneration does not churn the git path.
    stable = destination / 'ld19_synth.mcap'
    produced[0].replace(stable)
    metadata_path = destination / 'metadata.yaml'
    metadata = metadata_path.read_text(encoding='utf-8')
    metadata_path.write_text(metadata.replace(produced[0].name, stable.name), encoding='utf-8')
    size = stable.stat().st_size
    if size >= MAX_BYTES:
        raise RuntimeError(f'{stable.name} is {size} bytes, limit is {MAX_BYTES}')
    print(f'wrote {count} scans to {stable} ({size} bytes)')


def main() -> int:
    """Write the bag under the bringup package and return 0."""
    write_bag(OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())
