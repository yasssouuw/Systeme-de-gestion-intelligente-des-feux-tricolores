#!/usr/bin/env python3
"""Usage : ros2 run smart_traffic scenario.py <commande>"""
import sys
import time

import rclpy
from std_msgs.msg import String

CMDS = ['trafic_a', 'trafic_b', 'pieton', 'urgence_a', 'urgence_b', 'stationnement',
        'retirer_stationnement', 'arret', 'rearm', 'conflit', 'panne_camera', 'panne_jetson',
        'reparer', 'normal', 'auto_on', 'auto_off']

if len(sys.argv) < 2 or sys.argv[1] not in CMDS:
    sys.exit('Commandes : ' + ', '.join(CMDS))
rclpy.init()
n = rclpy.create_node('scenario')
p = n.create_publisher(String, '/scenario', 10)
fin = time.monotonic() + 5
while p.get_subscription_count() < 3 and time.monotonic() < fin:
    rclpy.spin_once(n, timeout_sec=0.1)
if p.get_subscription_count() == 0:
    sys.exit('La simulation ne tourne pas.')
p.publish(String(data=sys.argv[1]))
rclpy.spin_once(n, timeout_sec=0.5)
print('Envoyé :', sys.argv[1])
rclpy.shutdown()
