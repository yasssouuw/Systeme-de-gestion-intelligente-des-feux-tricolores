#!/usr/bin/env python3
"""Affichage RViz : carrefour, feux, objets, état de l'automate, panneau P4."""
import json

import cv2
import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
from visualization_msgs.msg import Marker, MarkerArray

import commun as c
from trafic_positions import LAMPES

COULEURS = {'rouge': (1.0, 0.0, 0.0), 'orange': (1.0, 0.55, 0.0), 'vert': (0.0, 1.0, 0.0)}


class Viz(Node):
    def __init__(self):
        super().__init__('visualisation')
        self.etat = None
        self.objets = {'voiture': [], 'ambulance': [], 'pieton': []}
        self.pub = self.create_publisher(MarkerArray, '/carrefour/marqueurs', 2)
        self.p4 = self.create_publisher(Image, '/p4/image', 2)
        self.create_subscription(String, '/plc/etat',
                                 lambda m: setattr(self, 'etat', json.loads(m.data)), 10)
        self.create_subscription(String, '/sim/objets',
                                 lambda m: setattr(self, 'objets', json.loads(m.data)), 10)
        self.create_timer(0.1, self.dessiner)

    def m(self, liste, type_, pos, taille, coul, texte=''):
        k = Marker()
        k.header.frame_id = 'world'
        k.ns, k.id, k.type = 'carrefour', len(liste), type_
        k.pose.position.x, k.pose.position.y, k.pose.position.z = [float(a) for a in pos]
        k.pose.orientation.w = 1.0
        k.scale.x, k.scale.y, k.scale.z = [float(a) for a in taille]
        k.color.r, k.color.g, k.color.b, k.color.a = coul[0], coul[1], coul[2], 1.0
        k.text = texte
        k.lifetime.nanosec = 500_000_000
        liste.append(k)

    def dessiner(self):
        liste = []
        route = (0.2, 0.2, 0.22)
        self.m(liste, Marker.CUBE, (0, 0, -0.1), (8, 56, 0.1), route)
        self.m(liste, Marker.CUBE, (0, 0, -0.11), (56, 8, 0.1), route)
        z = c.ZONE_STATIONNEMENT
        self.m(liste, Marker.CUBE, ((z[0] + z[1]) / 2, (z[2] + z[3]) / 2, -0.1),
               (z[1] - z[0], z[3] - z[2], 0.1), (0.5, 0.15, 0.1))
        for genre, taille, coul in (('voiture', (2.2, 2.2, 1.2), (0.1, 0.2, 1.0)),
                                    ('ambulance', (2.6, 2.6, 2.0), (0.0, 1.0, 1.0)),
                                    ('pieton', (0.9, 0.9, 1.7), (1.0, 0.0, 1.0))):
            for x, y in self.objets[genre]:
                self.m(liste, Marker.CYLINDER, (x, y, taille[2] / 2), taille, coul)
        if self.etat:
            s = self.etat['sorties']
            for ap, (axe, *_) in c.APPROCHES.items():
                for coul, cle in (('rouge', 'Red_'), ('orange', 'Orange_'), ('vert', 'Green_')):
                    x, y, h = LAMPES[f'lampe_{ap}_{coul}']
                    rgb = COULEURS[coul] if s[cle + axe] else (0.15, 0.15, 0.15)
                    self.m(liste, Marker.SPHERE, (x, y, h), (0.7, 0.7, 0.7), rgb)
                x, y, _ = LAMPES[f'lampe_{ap}_ped_vert']
                self.m(liste, Marker.SPHERE, (x, y, 1.6), (0.6, 0.6, 0.6),
                       (0.0, 1.0, 0.0) if s['Ped_Green'] else (1.0, 0.0, 0.0))
            v = [k for k, val in self.etat['variables'].items() if val]
            txt = f"MODE {self.etat['mode']}  |  PHASE {self.etat['phase']}\n" + ', '.join(v)
            self.m(liste, Marker.TEXT_VIEW_FACING, (0, 22, 5), (1, 1, 1.5), (1.0, 1.0, 1.0), txt)
            msg = c.MESSAGES[self.etat['code']]
            self.m(liste, Marker.TEXT_VIEW_FACING, (-12, 11, 6), (1, 1, 1.3), (1.0, 0.8, 0.0), msg)
            img = np.zeros((128, 640, 3), np.uint8)
            (w, _), _ = cv2.getTextSize(msg, cv2.FONT_HERSHEY_DUPLEX, 1.0, 2)
            cv2.putText(img, msg, ((640 - w) // 2, 76), cv2.FONT_HERSHEY_DUPLEX, 1.0,
                        (255, 190, 0), 2)
            self.p4.publish(Image(height=128, width=640, encoding='rgb8', step=1920,
                                  data=img.tobytes()))
        self.pub.publish(MarkerArray(markers=liste))


def main():
    rclpy.init()
    try:
        rclpy.spin(Viz())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


main()
