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
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    bringup = get_package_share_directory('nomad_bringup')
    description = get_package_share_directory('nomad_description')
    dry_run = LaunchConfiguration('dry_run')
    use_lidar = LaunchConfiguration('use_lidar')
    use_slam = LaunchConfiguration('use_slam')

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
                description='Start the LD19 driver. Requires ldlidar_stl_ros2.',
            ),
            DeclareLaunchArgument(
                'use_slam',
                default_value='false',
                description='Start slam_toolbox. Needs a publisher of odom to base_footprint.',
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    os.path.join(description, 'launch', 'description.launch.py')
                )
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
                    },
                ],
            ),
            Node(
                package='ldlidar_stl_ros2',
                executable='ldlidar_stl_ros2_node',
                name='LD19',
                output='screen',
                condition=IfCondition(use_lidar),
                parameters=[os.path.join(bringup, 'config', 'ld19.yaml')],
            ),
            Node(
                package='slam_toolbox',
                executable='async_slam_toolbox_node',
                name='slam_toolbox',
                output='screen',
                condition=IfCondition(use_slam),
                parameters=[os.path.join(bringup, 'config', 'slam_toolbox.yaml')],
            ),
        ]
    )
