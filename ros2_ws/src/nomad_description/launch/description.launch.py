#!/usr/bin/env python3
"""Publish NOMAD TF from the xacro."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.substitutions import Command
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    urdf = os.path.join(
        get_package_share_directory("nomad_description"),
        "urdf",
        "nomad.urdf.xacro",
    )
    robot_description = ParameterValue(Command(["xacro ", urdf]), value_type=str)
    return LaunchDescription(
        [
            Node(
                package="robot_state_publisher",
                executable="robot_state_publisher",
                output="screen",
                parameters=[{"robot_description": robot_description}],
            )
        ]
    )
