#!/usr/bin/env python3
"""Validate ROS 2 parameter YAML, declared names/types, and Phase-1 motor bounds."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import math
from pathlib import Path
import re
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / 'ros2_ws' / 'src' / 'nomad_bringup' / 'config'
URDF_PATH = ROOT / 'ros2_ws' / 'src' / 'nomad_description' / 'urdf' / 'nomad.urdf.xacro'
BRINGUP_LAUNCH = ROOT / 'ros2_ws' / 'src' / 'nomad_bringup' / 'launch' / 'bringup.launch.py'
DESCRIPTION_LAUNCH = (
    ROOT / 'ros2_ws' / 'src' / 'nomad_description' / 'launch' / 'description.launch.py'
)

HARD_MAX_DUTY_CYCLE = 0.50
HARD_MAX_DUTY_DELTA_PER_SEC = 0.50
HARD_MAX_CMD_VEL_TIMEOUT_SEC = 0.5
MIN_PWM_HZ = 1
MAX_PWM_HZ = 20_000
RP1_PWM_CHANNELS = frozenset({0, 1, 2, 3})
MOTOR_PWM_KEYS = ('pwm_m1a', 'pwm_m1b', 'pwm_m2a', 'pwm_m2b')

EXPECTED_FRAMES = {
    'base_footprint': 'base_footprint',
    'base_link': 'base_link',
    'laser_frame': 'laser_frame',
    'odom': 'odom',
    'map': 'map',
}
EXPECTED_SCAN_TOPIC = '/scan'
EXPECTED_SCAN_BINS = 450
EXPECTED_CMD_VEL_TOPIC = '/cmd_vel'

# Declared names and accepted YAML types. ROS 2 treats an int as a valid double.
_BOOL = frozenset({'bool'})
_INT = frozenset({'int'})
_FLOAT = frozenset({'float'})
_STR = frozenset({'str'})

MOTOR_SCHEMA: dict[str, frozenset[str]] = {
    'use_sim_time': _BOOL,
    'dry_run': _BOOL,
    'control_rate_hz': _FLOAT,
    'max_duty_cycle': _FLOAT,
    'allow_full_duty_for_6v_rail': _BOOL,
    'max_duty_delta_per_sec': _FLOAT,
    'cmd_vel_timeout_sec': _FLOAT,
    'pwm_hz': _INT,
    'pwm_chip': _INT,
    'pwm_m1a': _INT,
    'pwm_m1b': _INT,
    'pwm_m2a': _INT,
    'pwm_m2b': _INT,
    'invert_left': _BOOL,
    'invert_right': _BOOL,
}

LD19_SCHEMA: dict[str, frozenset[str]] = {
    'use_sim_time': _BOOL,
    'port_name': _STR,
    'baudrate': _INT,
    'frame_id': _STR,
    'topic_name': _STR,
    'scan_bins': _INT,
    'range_min': _FLOAT,
    'range_max': _FLOAT,
    'counterclockwise': _BOOL,
    'enable_angle_crop': _BOOL,
    'angle_crop_min_deg': _FLOAT,
    'angle_crop_max_deg': _FLOAT,
    'serial_timeout_ms': _INT,
}

# Names declared by slam_toolbox plus the launch-injected lifecycle flag.
SLAM_SCHEMA: dict[str, frozenset[str]] = {
    'use_sim_time': _BOOL,
    'use_lifecycle_manager': _BOOL,
    'solver_plugin': _STR,
    'ceres_linear_solver': _STR,
    'ceres_preconditioner': _STR,
    'ceres_trust_strategy': _STR,
    'ceres_dogleg_type': _STR,
    'ceres_loss_function': _STR,
    'odom_frame': _STR,
    'map_frame': _STR,
    'base_frame': _STR,
    'scan_topic': _STR,
    'map_name': _STR,
    'use_map_saver': _BOOL,
    'mode': _STR,
    'map_file_name': _STR,
    'map_start_pose': frozenset({'list'}),
    'map_start_at_dock': _BOOL,
    'debug_logging': _BOOL,
    'throttle_scans': _INT,
    'transform_publish_period': _FLOAT,
    'map_update_interval': _FLOAT,
    'resolution': _FLOAT,
    'restamp_tf': _BOOL,
    'min_laser_range': _FLOAT,
    'max_laser_range': _FLOAT,
    'minimum_time_interval': _FLOAT,
    'transform_timeout': _FLOAT,
    'tf_buffer_duration': _FLOAT,
    'stack_size_to_use': _INT,
    'enable_interactive_mode': _BOOL,
    'use_scan_matching': _BOOL,
    'use_scan_barycenter': _BOOL,
    'minimum_travel_distance': _FLOAT,
    'minimum_travel_heading': _FLOAT,
    'check_min_dist_and_heading_precisely': _BOOL,
    'scan_buffer_size': _INT,
    'scan_buffer_maximum_scan_distance': _FLOAT,
    'link_match_minimum_response_fine': _FLOAT,
    'link_scan_maximum_distance': _FLOAT,
    'loop_search_maximum_distance': _FLOAT,
    'do_loop_closing': _BOOL,
    'loop_match_minimum_chain_size': _INT,
    'loop_match_maximum_variance_coarse': _FLOAT,
    'loop_match_minimum_response_coarse': _FLOAT,
    'loop_match_minimum_response_fine': _FLOAT,
    'correlation_search_space_dimension': _FLOAT,
    'correlation_search_space_resolution': _FLOAT,
    'correlation_search_space_smear_deviation': _FLOAT,
    'loop_search_space_dimension': _FLOAT,
    'loop_search_space_resolution': _FLOAT,
    'loop_search_space_smear_deviation': _FLOAT,
    'distance_variance_penalty': _FLOAT,
    'angle_variance_penalty': _FLOAT,
    'fine_search_angle_offset': _FLOAT,
    'coarse_search_angle_offset': _FLOAT,
    'coarse_angle_resolution': _FLOAT,
    'minimum_angle_penalty': _FLOAT,
    'minimum_distance_penalty': _FLOAT,
    'use_response_expansion': _BOOL,
    'min_pass_through': _INT,
    'occupancy_threshold': _FLOAT,
    'paused_new_measurements': _BOOL,
}

FILE_SCHEMAS: dict[str, tuple[str, dict[str, frozenset[str]]]] = {
    'motor_driver.yaml': ('nomad_motor_driver', MOTOR_SCHEMA),
    'ld19.yaml': ('nomad_ld19_driver', LD19_SCHEMA),
    'slam_toolbox.yaml': ('slam_toolbox', SLAM_SCHEMA),
}

LINK_RE = re.compile(r'<link\s+name="([^"]+)"')


@dataclass(frozen=True)
class Issue:
    """One validator finding."""

    path: Path
    line: int
    reason: str


def _yaml_type(value: object) -> str:
    if isinstance(value, bool):
        return 'bool'
    if isinstance(value, int):
        return 'int'
    if isinstance(value, float):
        return 'float'
    if isinstance(value, str):
        return 'str'
    if isinstance(value, list):
        return 'list'
    return type(value).__name__


def _type_ok(value: object, allowed: frozenset[str]) -> bool:
    kind = _yaml_type(value)
    if kind in allowed:
        return True
    return kind == 'int' and 'float' in allowed


def _as_float(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number):
        return None
    return number


def load_yaml(path: Path) -> tuple[object | None, Issue | None]:
    """Load one YAML file, returning a parse issue instead of raising."""
    try:
        data = yaml.safe_load(path.read_text(encoding='utf-8'))
    except yaml.YAMLError as exc:
        mark = getattr(exc, 'problem_mark', None)
        line = (mark.line + 1) if mark is not None else 1
        reason = getattr(exc, 'problem', None) or str(exc).splitlines()[0]
        return None, Issue(path, line, reason)
    except OSError as exc:
        return None, Issue(path, 1, str(exc))
    return data, None


def validate_ros_params(path: Path, data: object) -> tuple[str | None, dict | None, list[Issue]]:
    """Require ``<node_name>: ros__parameters:`` and return that mapping."""
    issues: list[Issue] = []
    if not isinstance(data, dict):
        return None, None, [Issue(path, 1, f'expected a mapping, got {type(data).__name__}')]
    if len(data) != 1:
        issues.append(
            Issue(path, 1, 'ROS 2 parameter files must contain exactly one node name key')
        )
        return None, None, issues
    node_name, body = next(iter(data.items()))
    if not isinstance(node_name, str) or not node_name:
        issues.append(Issue(path, 1, 'node name must be a non-empty string'))
        return None, None, issues
    if not isinstance(body, dict) or 'ros__parameters' not in body:
        issues.append(Issue(path, 1, f'{node_name} must contain a ros__parameters mapping'))
        return node_name, None, issues
    extra = sorted(key for key in body if key != 'ros__parameters')
    if extra:
        issues.append(
            Issue(path, 1, f'{node_name} has unexpected keys besides ros__parameters: {extra}')
        )
    params = body['ros__parameters']
    if not isinstance(params, dict):
        issues.append(Issue(path, 1, f'{node_name}.ros__parameters must be a mapping'))
        return node_name, None, issues
    return node_name, params, issues


def validate_schema(
    path: Path,
    node_name: str,
    params: Mapping[str, object],
    expected_node: str,
    schema: Mapping[str, frozenset[str]],
) -> list[Issue]:
    """Reject a wrong node name, unknown keys, missing required keys, and bad types."""
    issues: list[Issue] = []
    if node_name != expected_node:
        issues.append(Issue(path, 1, f'expected node name {expected_node!r}, got {node_name!r}'))
    unknown = sorted(key for key in params if key not in schema)
    for key in unknown:
        issues.append(Issue(path, 1, f'unknown parameter {key!r} for {expected_node}'))
    for key, allowed in schema.items():
        if key not in params:
            continue
        value = params[key]
        if not _type_ok(value, allowed):
            issues.append(
                Issue(
                    path,
                    1,
                    f'{key} must be {"/".join(sorted(allowed))}, got {_yaml_type(value)}',
                )
            )
    return issues


def validate_motor_safety(path: Path, params: Mapping[str, object]) -> list[Issue]:
    """Enforce Phase-1 dry-run, duty, slew, watchdog, and RP1 PWM bounds."""
    issues: list[Issue] = []
    required = (
        'dry_run',
        'max_duty_cycle',
        'max_duty_delta_per_sec',
        'cmd_vel_timeout_sec',
        'pwm_hz',
        'pwm_chip',
        *MOTOR_PWM_KEYS,
        'allow_full_duty_for_6v_rail',
    )
    for key in required:
        if key not in params:
            issues.append(Issue(path, 1, f'motor_driver.yaml is missing required parameter {key}'))

    if params.get('dry_run') is not True:
        issues.append(Issue(path, 1, 'dry_run must be true for Phase 1'))
    if params.get('allow_full_duty_for_6v_rail') is not False:
        issues.append(Issue(path, 1, 'allow_full_duty_for_6v_rail must be false on a raw 3S pack'))

    max_duty = _as_float(params.get('max_duty_cycle'))
    if max_duty is None or not 0.0 < max_duty <= HARD_MAX_DUTY_CYCLE:
        issues.append(
            Issue(
                path,
                1,
                f'max_duty_cycle must be in (0, {HARD_MAX_DUTY_CYCLE:.2f}], '
                f'got {params.get("max_duty_cycle")!r}',
            )
        )

    slew = _as_float(params.get('max_duty_delta_per_sec'))
    if slew is None or not 0.0 < slew <= HARD_MAX_DUTY_DELTA_PER_SEC:
        issues.append(
            Issue(
                path,
                1,
                'max_duty_delta_per_sec must be in '
                f'(0, {HARD_MAX_DUTY_DELTA_PER_SEC:.2f}], '
                f'got {params.get("max_duty_delta_per_sec")!r}',
            )
        )

    timeout = _as_float(params.get('cmd_vel_timeout_sec'))
    if timeout is None or not 0.0 < timeout <= HARD_MAX_CMD_VEL_TIMEOUT_SEC:
        issues.append(
            Issue(
                path,
                1,
                'cmd_vel_timeout_sec must be in '
                f'(0, {HARD_MAX_CMD_VEL_TIMEOUT_SEC}], '
                f'got {params.get("cmd_vel_timeout_sec")!r}',
            )
        )

    pwm_hz = params.get('pwm_hz')
    if isinstance(pwm_hz, bool) or not isinstance(pwm_hz, int):
        issues.append(Issue(path, 1, f'pwm_hz must be an int, got {pwm_hz!r}'))
    elif not MIN_PWM_HZ <= pwm_hz <= MAX_PWM_HZ:
        issues.append(
            Issue(
                path,
                1,
                f'pwm_hz must be in [{MIN_PWM_HZ}, {MAX_PWM_HZ}] for RP1 hardware PWM, '
                f'got {pwm_hz}',
            )
        )

    pwm_chip = params.get('pwm_chip')
    if isinstance(pwm_chip, bool) or not isinstance(pwm_chip, int) or pwm_chip < -1:
        issues.append(
            Issue(path, 1, f'pwm_chip must be -1 (auto-detect) or >= 0, got {pwm_chip!r}')
        )

    channels: list[int] = []
    unset = 0
    for key in MOTOR_PWM_KEYS:
        value = params.get(key)
        if isinstance(value, bool) or not isinstance(value, int):
            issues.append(Issue(path, 1, f'{key} must be an int, got {value!r}'))
            continue
        if value == -1:
            unset += 1
            continue
        if value not in RP1_PWM_CHANNELS:
            issues.append(
                Issue(path, 1, f'{key} must be -1 or an RP1 PWM0 channel in 0..3, got {value}')
            )
            continue
        channels.append(value)
    if unset not in (0, 4):
        issues.append(
            Issue(path, 1, 'pwm_m1a..pwm_m2b must be either all unset (-1) or all assigned')
        )
    if channels and len(set(channels)) != len(channels):
        issues.append(Issue(path, 1, f'duplicate RP1 PWM channel indices: {channels}'))
    if channels and len(channels) == 4 and set(channels) != RP1_PWM_CHANNELS:
        issues.append(
            Issue(path, 1, f'assigned PWM channels must be a permutation of 0..3, got {channels}')
        )
    return issues


def _urdf_links(path: Path) -> set[str]:
    text = path.read_text(encoding='utf-8')
    return set(LINK_RE.findall(text))


def validate_cross_file(
    loaded: Mapping[str, Mapping[str, object]],
    *,
    urdf_path: Path = URDF_PATH,
    bringup_launch: Path = BRINGUP_LAUNCH,
    description_launch: Path = DESCRIPTION_LAUNCH,
) -> list[Issue]:
    """Check frames and topics against the URDF and launch files."""
    issues: list[Issue] = []
    if not urdf_path.is_file():
        issues.append(Issue(urdf_path, 1, 'URDF xacro is missing'))
        return issues
    links = _urdf_links(urdf_path)
    for frame in ('base_footprint', 'base_link', 'laser_frame'):
        if frame not in links:
            issues.append(Issue(urdf_path, 1, f'URDF is missing link {frame}'))

    ld19 = loaded.get('ld19.yaml', {})
    slam = loaded.get('slam_toolbox.yaml', {})
    if ld19.get('frame_id') != EXPECTED_FRAMES['laser_frame']:
        issues.append(
            Issue(
                CONFIG_DIR / 'ld19.yaml',
                1,
                f'frame_id must be laser_frame, got {ld19.get("frame_id")!r}',
            )
        )
    topic_name = ld19.get('topic_name')
    resolved_scan = (
        topic_name
        if isinstance(topic_name, str) and topic_name.startswith('/')
        else (f'/{topic_name}' if isinstance(topic_name, str) else None)
    )
    if resolved_scan != EXPECTED_SCAN_TOPIC:
        issues.append(
            Issue(
                CONFIG_DIR / 'ld19.yaml',
                1,
                f'topic_name must resolve to {EXPECTED_SCAN_TOPIC}, got {topic_name!r}',
            )
        )

    expected_slam = {
        'base_frame': EXPECTED_FRAMES['base_footprint'],
        'odom_frame': EXPECTED_FRAMES['odom'],
        'map_frame': EXPECTED_FRAMES['map'],
        'scan_topic': EXPECTED_SCAN_TOPIC,
    }
    for key, expected in expected_slam.items():
        if slam.get(key) != expected:
            issues.append(
                Issue(
                    CONFIG_DIR / 'slam_toolbox.yaml',
                    1,
                    f'{key} must be {expected!r}, got {slam.get(key)!r}',
                )
            )

    if bringup_launch.is_file():
        launch_text = bringup_launch.read_text(encoding='utf-8')
        if "executable='nomad_motor_driver'" not in launch_text:
            issues.append(Issue(bringup_launch, 1, 'bringup launch must start nomad_motor_driver'))
        motor_src = (
            ROOT
            / 'ros2_ws'
            / 'src'
            / 'nomad_motor_driver'
            / 'nomad_motor_driver'
            / 'motor_node.py'
        )
        motor_text = motor_src.read_text(encoding='utf-8') if motor_src.is_file() else ''
        if "'cmd_vel'" not in motor_text and '"cmd_vel"' not in motor_text:
            issues.append(
                Issue(
                    motor_src,
                    1,
                    f'motor driver must subscribe to {EXPECTED_CMD_VEL_TOPIC}',
                )
            )
        if 'slam_toolbox.yaml' not in launch_text:
            issues.append(Issue(bringup_launch, 1, 'bringup launch must load slam_toolbox.yaml'))
        if 'ld19.yaml' not in launch_text:
            issues.append(Issue(bringup_launch, 1, 'bringup launch must load ld19.yaml'))
        if 'motor_driver.yaml' not in launch_text:
            issues.append(Issue(bringup_launch, 1, 'bringup launch must load motor_driver.yaml'))
    else:
        issues.append(Issue(bringup_launch, 1, 'bringup launch file is missing'))

    if description_launch.is_file():
        description_text = description_launch.read_text(encoding='utf-8')
        if 'nomad.urdf.xacro' not in description_text:
            issues.append(
                Issue(description_launch, 1, 'description launch must load nomad.urdf.xacro')
            )
    else:
        issues.append(Issue(description_launch, 1, 'description launch file is missing'))
    return issues


def validate_path(path: Path) -> tuple[dict[str, object] | None, list[Issue]]:
    """Validate one parameter file. Return loaded params when the structure is usable."""
    data, parse_issue = load_yaml(path)
    if parse_issue is not None:
        return None, [parse_issue]
    node_name, params, issues = validate_ros_params(path, data)
    if params is None or node_name is None:
        return None, issues
    schema_entry = FILE_SCHEMAS.get(path.name)
    if schema_entry is None:
        issues.append(
            Issue(
                path,
                1,
                f'no declared-parameter schema for {path.name}; '
                'expected motor_driver.yaml, ld19.yaml, or slam_toolbox.yaml',
            )
        )
        return params, issues
    expected_node, schema = schema_entry
    issues.extend(validate_schema(path, node_name, params, expected_node, schema))
    if path.name == 'motor_driver.yaml':
        issues.extend(validate_motor_safety(path, params))
    if path.name == 'ld19.yaml':
        for key in LD19_SCHEMA:
            if key not in params:
                issues.append(Issue(path, 1, f'ld19.yaml is missing required parameter {key}'))
        scan_bins = params.get('scan_bins')
        if scan_bins is not None and scan_bins != EXPECTED_SCAN_BINS:
            issues.append(
                Issue(
                    path,
                    1,
                    f'scan_bins must be {EXPECTED_SCAN_BINS}, got {scan_bins!r}',
                )
            )
    if path.name == 'slam_toolbox.yaml':
        for key in ('odom_frame', 'map_frame', 'base_frame', 'scan_topic'):
            if key not in params:
                issues.append(
                    Issue(path, 1, f'slam_toolbox.yaml is missing required parameter {key}')
                )
    return params, issues


def check_paths(paths: list[Path], *, cross_file: bool = True) -> list[Issue]:
    """Validate every path and, when requested, cross-file frame/topic consistency."""
    issues: list[Issue] = []
    loaded: dict[str, Mapping[str, object]] = {}
    for path in paths:
        params, file_issues = validate_path(path)
        issues.extend(file_issues)
        if params is not None:
            loaded[path.name] = params
    if cross_file and {'motor_driver.yaml', 'ld19.yaml', 'slam_toolbox.yaml'} <= set(loaded):
        issues.extend(validate_cross_file(loaded))
    return issues


def _report(issue: Issue) -> None:
    print(f'{issue.path}:{issue.line}: {issue.reason}', file=sys.stderr)
    print(f'::error file={issue.path},line={issue.line},title=params::{issue.reason}')


def main(argv: list[str]) -> int:
    """Return 0 when every path is a valid ROS 2 parameter file."""
    paths = [Path(raw) for raw in argv]
    issues = check_paths(paths, cross_file=True)
    for issue in issues:
        _report(issue)
    return 1 if issues else 0


if __name__ == '__main__':
    roots = sys.argv[1:] or [str(CONFIG_DIR)]
    resolved: list[str] = []
    for root in roots:
        candidate = Path(root)
        if candidate.is_dir():
            resolved.extend(str(path) for path in sorted(candidate.glob('*.yaml')))
        else:
            resolved.append(str(candidate))
    if not resolved:
        print('::error title=params::no parameter YAML files found', file=sys.stderr)
        sys.exit(1)
    sys.exit(main(resolved))
