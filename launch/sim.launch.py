import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, OpaqueFunction, \
    SetEnvironmentVariable
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def lancer(context):
    def arg(n):
        return LaunchConfiguration(n).perform(context)
    share = get_package_share_directory('smart_traffic')
    monde = os.path.join(share, 'worlds', 'carrefour.sdf')
    gui = arg('gui') == 'true'
    actions = [ExecuteProcess(
        cmd=['gz', 'sim', '-r', '-s', '-v', '2', monde] + ([] if gui else ['--headless-rendering']),
        output='screen')]
    if gui:
        actions.append(ExecuteProcess(cmd=['gz', 'sim', '-g', '-v', '1'], output='screen'))
    actions.append(Node(
        package='ros_gz_bridge', executable='parameter_bridge', output='screen',
        arguments=['/camera/image@sensor_msgs/msg/Image[gz.msgs.Image']))
    actions.append(Node(
        package='tf2_ros', executable='static_transform_publisher', output='log',
        arguments=['--z', '35', '--frame-id', 'world', '--child-frame-id', 'camera']))
    actions.append(Node(package='smart_traffic', executable='poseur', output='screen'))
    params = {
        'plc_node.py': {'echelle': float(arg('echelle')), 'securise': arg('securise')},
        'jetson_node.py': {'perception': arg('perception')},
        'trafic_node.py': {'trafic_auto': arg('trafic_auto') == 'true'},
        'viz_node.py': {},
    }
    for exe, p in params.items():
        actions.append(Node(package='smart_traffic', executable=exe, parameters=[p],
                            output='screen'))
    if arg('rviz') == 'true':
        actions.append(Node(package='rviz2', executable='rviz2', output='log',
                            arguments=['-d', os.path.join(share, 'rviz', 'carrefour.rviz')]))
    return actions


def generate_launch_description():
    defauts = {'gui': 'true', 'rviz': 'true', 'perception': 'camera', 'echelle': '0.25',
               'securise': 'orange', 'trafic_auto': 'true'}
    env = [SetEnvironmentVariable('PYTHONNOUSERSITE', '1'),
           SetEnvironmentVariable('GZ_IP', '127.0.0.1')]
    if os.environ.get('WAYLAND_DISPLAY'):
        env.append(SetEnvironmentVariable('QT_QPA_PLATFORM', 'xcb'))
    return LaunchDescription(
        env + [DeclareLaunchArgument(k, default_value=v) for k, v in defauts.items()]
        + [OpaqueFunction(function=lancer)])
