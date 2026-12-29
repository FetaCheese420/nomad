#!/usr/bin/env python3

# Copyright 2026 FetaCheese420
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL
# THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.


"""Description, motor driver, and optional LD19 and slam_toolbox."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    EmitEvent,
    IncludeLaunchDescription,
    LogInfo,
    RegisterEventHandler,
)
from launch.conditions import IfCondition
from launch.events import matches_action
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import LifecycleNode, Node
from launch_ros.event_handlers import OnStateTransition
from launch_ros.events.lifecycle import ChangeState
from launch_ros.parameter_descriptions import ParameterValue
from lifecycle_msgs.msg import Transition


def make_configure_then_activate_handlers(
    lifecycle_node: LifecycleNode,
    *,
    log_name: str,
    condition: IfCondition | None = None,
) -> tuple[RegisterEventHandler, EmitEvent]:
    """Configure a lifecycle node, then activate it after configuring -> inactive."""
    activate = RegisterEventHandler(
        OnStateTransition(
            target_lifecycle_node=lifecycle_node,
            start_state='configuring',
            goal_state='inactive',
            entities=[
                LogInfo(msg=f'[LifecycleLaunch] {log_name} is activating.'),
                EmitEvent(
                    event=ChangeState(
                        lifecycle_node_matcher=matches_action(lifecycle_node),
                        transition_id=Transition.TRANSITION_ACTIVATE,
                    )
                ),
            ],
        ),
        condition=condition,
    )
    configure = EmitEvent(
        event=ChangeState(
            lifecycle_node_matcher=matches_action(lifecycle_node),
            transition_id=Transition.TRANSITION_CONFIGURE,
        ),
        condition=condition,
    )
    return activate, configure


def generate_launch_description() -> LaunchDescription:
    bringup = get_package_share_directory('nomad_bringup')
    description = get_package_share_directory('nomad_description')
    dry_run = LaunchConfiguration('dry_run')
    use_lidar = LaunchConfiguration('use_lidar')
    use_slam = LaunchConfiguration('use_slam')
    use_health = LaunchConfiguration('use_health')
    use_dashboard = LaunchConfiguration('use_dashboard')
    dashboard_port = LaunchConfiguration('dashboard_port')
    dashboard_bind = LaunchConfiguration('dashboard_bind')
    dashboard_origins = LaunchConfiguration('dashboard_origins')
    use_sim_time = LaunchConfiguration('use_sim_time')
    laser_yaw = LaunchConfiguration('laser_yaw')
    use_sim_time_bool = ParameterValue(use_sim_time, value_type=bool)

    slam_node = LifecycleNode(
        package='slam_toolbox',
        executable='async_slam_toolbox_node',
        name='slam_toolbox',
        namespace='',
        output='screen',
        condition=IfCondition(use_slam),
        parameters=[
            os.path.join(bringup, 'config', 'slam_toolbox.yaml'),
            {
                'use_lifecycle_manager': False,
                'use_sim_time': use_sim_time_bool,
            },
        ],
    )

    activate_slam, configure_slam = make_configure_then_activate_handlers(
        slam_node,
        log_name='slam_toolbox',
        condition=IfCondition(use_slam),
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                'dry_run',
                default_value='true',
                description='Log motor outputs and do not open PWM hardware.',
            ),
            DeclareLaunchArgument(
                'use_lidar',
                default_value='true',
                description='Start the nomad_ld19_driver node on /dev/ld19.',
            ),
            DeclareLaunchArgument(
                'use_slam',
                default_value='false',
                description='Start slam_toolbox. Needs a publisher of odom to base_footprint.',
            ),
            DeclareLaunchArgument(
                'use_health',
                default_value='true',
                description='Start nomad_health to publish /diagnostics at 1 Hz.',
            ),
            DeclareLaunchArgument(
                'use_dashboard',
                default_value='false',
                description='Start the self-made NOMAD dashboard on HTTP and WebSocket.',
            ),
            DeclareLaunchArgument(
                'dashboard_port',
                default_value='8787',
                description='Dashboard HTTP port. LAN or Tailscale only; do not port-forward.',
            ),
            DeclareLaunchArgument(
                'dashboard_bind',
                default_value='0.0.0.0',  # noqa: S104
                description='Dashboard bind address. 0.0.0.0 lets a Mac and a phone connect.',
            ),
            DeclareLaunchArgument(
                'dashboard_origins',
                default_value='',
                description=(
                    'Comma-separated extra WebSocket origins, for example '
                    'http://<tailnet-host>:8787. nomad.local and this host are already allowed.'
                ),
            ),
            DeclareLaunchArgument(
                'use_sim_time',
                default_value='false',
                description='Use simulation (/clock) time.',
            ),
            DeclareLaunchArgument(
                'laser_yaw',
                default_value='0.0',
                description='Yaw offset (radians) from base_link to laser_frame.',
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    os.path.join(description, 'launch', 'description.launch.py')
                ),
                launch_arguments={
                    'use_sim_time': use_sim_time,
                    'laser_yaw': laser_yaw,
                }.items(),
            ),
            Node(
                package='nomad_motor_driver',
                executable='nomad_motor_driver',
                name='nomad_motor_driver',
                output='screen',
                parameters=[
                    os.path.join(bringup, 'config', 'motor_driver.yaml'),
                    {
                        'dry_run': ParameterValue(dry_run, value_type=bool),
                        'use_sim_time': use_sim_time_bool,
                    },
                ],
            ),
            Node(
                package='nomad_ld19_driver',
                executable='ld19_node',
                name='nomad_ld19_driver',
                output='screen',
                condition=IfCondition(use_lidar),
                parameters=[
                    os.path.join(bringup, 'config', 'ld19.yaml'),
                    {'use_sim_time': use_sim_time_bool},
                ],
            ),
            Node(
                package='nomad_bringup',
                executable='nomad_health',
                name='nomad_health',
                output='screen',
                condition=IfCondition(use_health),
                parameters=[
                    {
                        'use_slam': ParameterValue(use_slam, value_type=bool),
                        'use_sim_time': use_sim_time_bool,
                    },
                ],
            ),
            Node(
                package='nomad_dashboard',
                executable='nomad_dashboard',
                name='nomad_dashboard',
                output='screen',
                condition=IfCondition(use_dashboard),
                parameters=[
                    {
                        'bind': dashboard_bind,
                        'port': ParameterValue(dashboard_port, value_type=int),
                        'origins': dashboard_origins,
                        'use_sim_time': use_sim_time_bool,
                    },
                ],
            ),
            slam_node,
            activate_slam,
            configure_slam,
        ]
    )
