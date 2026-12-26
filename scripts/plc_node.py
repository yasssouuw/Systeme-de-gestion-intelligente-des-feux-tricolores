#!/usr/bin/env python3
"""Automate S7-1200 simulé : serveur Modbus TCP + logique."""
import json
import time

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String

import commun as c
from logique_plc import Automate
from modbus import Serveur


class Plc(Node):
    def __init__(self):
        super().__init__('plc_s7_1200')
        echelle = float(self.declare_parameter('echelle', 0.25).value)
        securise = self.declare_parameter('securise', 'orange').value
        self.api = Automate(echelle, securise)
        self.mb = Serveur(c.PORT_MODBUS)
        self.pub = self.create_publisher(String, '/plc/etat', 10)
        self.create_subscription(String, '/scenario', self.scenario, 10)
        self.avant = time.monotonic()
        self.dernier = None
        self.create_timer(0.05, self.scrutation)

    def scenario(self, m):
        if m.data == 'arret':
            self.api.arret = True
        elif m.data == 'rearm':
            self.api.rearmer()
        elif m.data == 'conflit':
            self.api.forcer_conflit = True

    def scrutation(self):
        t = time.monotonic()
        dt, self.avant = t - self.avant, t
        with self.mb.verrou:
            v = {n: self.mb.bobines[i] for i, n in enumerate(c.BOBINES)}
            hb = self.mb.registres[c.REG_HEARTBEAT]
        s, mode, code = self.api.cycle(min(dt, 0.2), v, hb)
        with self.mb.verrou:
            self.mb.registres[c.REG_MESSAGE] = code
            self.mb.registres[c.REG_ETAT] = c.MODES.index(mode)
        if (mode, self.api.phase) != self.dernier:
            self.dernier = (mode, self.api.phase)
            self.get_logger().info(f'mode={mode} phase={self.api.phase} | {c.MESSAGES[code]}')
        self.pub.publish(String(data=json.dumps({
            'sorties': s, 'mode': mode, 'phase': self.api.phase, 'code': code,
            'variables': v, 'defaut': self.api.defaut_critique})))


def main():
    rclpy.init()
    try:
        rclpy.spin(Plc())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


main()
