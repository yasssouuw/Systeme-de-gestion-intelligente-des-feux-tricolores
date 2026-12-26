# Système de gestion intelligente des feux tricolores (ROS 2 Jazzy + Gazebo Harmonic)

## Installation
    mkdir -p ~/smart_traffic_ws/src && cd ~/smart_traffic_ws/src
    git clone https://github.com/yasssouuw/smart-traffic-ros2.git smart_traffic
    cd ~/smart_traffic_ws
    source /opt/ros/jazzy/setup.bash
    colcon build
    source install/setup.bash
    ros2 launch smart_traffic sim.launch.py
