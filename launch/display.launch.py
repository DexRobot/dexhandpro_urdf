"""Display one DexHand021pro hand in RViz 2.

Usage:
    ros2 launch 021pro_Ass_urdf display.launch.py                 # left hand
    ros2 launch 021pro_Ass_urdf display.launch.py side:=right     # right hand
    ros2 launch 021pro_Ass_urdf display.launch.py gui:=false      # no joint sliders

The URDF is read from the package share directory, so the package has to be
discoverable through the ament index (see README, "URDF Usage").
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    OpaqueFunction,
    RegisterEventHandler,
    Shutdown,
)
from launch.conditions import IfCondition
from launch.event_handlers import OnProcessExit
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

SIDES = ('left', 'right')


def launch_setup(context, *args, **kwargs):
    side = context.launch_configurations['side']
    if side not in SIDES:
        raise RuntimeError(
            "invalid 'side' argument: {!r} (expected one of {})".format(side, SIDES))

    share = get_package_share_directory('021pro_Ass_urdf')
    urdf_path = os.path.join(share, 'urdf', 'DexHand021pro_urdf_{}.urdf'.format(side))
    with open(urdf_path, 'r') as handle:
        robot_description = handle.read()

    rviz_config = context.launch_configurations['rviz_config'] or os.path.join(
        share, 'config', 'display.rviz')

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[{'robot_description': robot_description}],
    )
    joint_state_publisher_gui = Node(
        package='joint_state_publisher_gui',
        executable='joint_state_publisher_gui',
        name='joint_state_publisher_gui',
        condition=IfCondition(LaunchConfiguration('gui')),
    )
    rviz = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        output='screen',
        arguments=['-d', rviz_config],
    )

    # Without these, closing the RViz window leaves robot_state_publisher alive.
    # It then keeps publishing /robot_description into the next launch, which
    # gives the topic two publishers and lets RViz display the other hand than
    # the one that was asked for.
    return [
        robot_state_publisher,
        joint_state_publisher_gui,
        rviz,
        RegisterEventHandler(OnProcessExit(
            target_action=rviz,
            on_exit=[Shutdown(reason='rviz2 exited')])),
        RegisterEventHandler(OnProcessExit(
            target_action=robot_state_publisher,
            on_exit=[Shutdown(reason='robot_state_publisher exited')])),
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'side', default_value='left',
            description='which hand to display: left or right'),
        DeclareLaunchArgument(
            'gui', default_value='true',
            description='start joint_state_publisher_gui (joint sliders)'),
        DeclareLaunchArgument(
            'rviz_config', default_value='',
            description='override the RViz config file'),
        OpaqueFunction(function=launch_setup),
    ])
