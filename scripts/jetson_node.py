#!/usr/bin/env python3
"""Jetson Orin Nano simulé : vision, règles, anti-rebond, client Modbus.
La détection YOLO est remplacée par une segmentation couleur de l'image Gazebo."""
import json
import time

import cv2
import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from std_msgs.msg import String

import commun as c
from modbus import Client

# teintes OpenCV : voiture bleue, ambulance cyan, piéton magenta
TEINTES = {'voiture': (110, 130), 'ambulance': (80, 100), 'pieton': (140, 160)}


class Jetson(Node):
    def __init__(self):
        super().__init__('jetson_orin_nano')
        self.ideal = self.declare_parameter('perception', 'camera').value == 'ideal'
        self.mb = Client(c.PORT_MODBUS)
        self.brut = c.analyser([], [], [])
        self.stable = dict(self.brut)
        self.depuis = {k: None for k in self.brut}
        self.image_t = 0.0
        self.hb = 0
        self.panne_cam = self.panne_jetson = False
        self.pieton_depuis = None
        self.pub_dbg = self.create_publisher(Image, '/jetson/debug', 2)
        self.create_subscription(Image, '/camera/image', self.image, qos_profile_sensor_data)
        self.create_subscription(String, '/sim/objets', self.verite, 10)
        self.create_subscription(String, '/scenario', self.scenario, 10)
        self.create_timer(0.1, self.envoyer)

    def scenario(self, m):
        if m.data == 'panne_camera':
            self.panne_cam = True
        elif m.data == 'panne_jetson':
            self.panne_jetson = True
        elif m.data == 'reparer':
            self.panne_cam = self.panne_jetson = False

    def verite(self, m):
        if self.ideal and not self.panne_cam:
            o = json.loads(m.data)
            self.brut = c.analyser(o['voiture'], o['ambulance'], o['pieton'])
            self.image_t = time.monotonic()

    def image(self, m):
        if self.ideal or self.panne_cam:
            return
        img = np.frombuffer(m.data, np.uint8).reshape(m.height, m.step)[:, :m.width * 3]
        img = img.reshape(m.height, m.width, 3).copy()
        hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
        objets = {}
        for nom, (h0, h1) in TEINTES.items():
            masque = cv2.inRange(hsv, (h0, 150, 60), (h1, 255, 255))
            contours, _ = cv2.findContours(masque, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            objets[nom] = []
            for k in contours:
                x, y, w, h = cv2.boundingRect(k)
                if w * h < 30:
                    continue
                objets[nom].append(c.pixel_vers_monde(x + w / 2, y + h / 2))
                cv2.rectangle(img, (x, y), (x + w, y + h), (255, 255, 0), 1)
                cv2.putText(img, nom, (x, y - 3), cv2.FONT_HERSHEY_PLAIN, 0.8, (255, 255, 0))
        self.brut = c.analyser(objets['voiture'], objets['ambulance'], objets['pieton'])
        self.image_t = time.monotonic()
        d = Image(header=m.header, height=m.height, width=m.width, encoding='rgb8',
                  step=m.width * 3, data=img.tobytes())
        self.pub_dbg.publish(d)

    def envoyer(self):
        if self.panne_jetson:
            return
        t = time.monotonic()
        for k, val in self.brut.items():       # anti-rebond : 0,3 s montée, 1 s descente
            if val == self.stable[k]:
                self.depuis[k] = None
            else:
                self.depuis[k] = self.depuis[k] or t
                if t - self.depuis[k] >= (0.3 if val else 1.0):
                    self.stable[k], self.depuis[k] = val, None
        v = dict(self.stable)
        if v['Pedestrian_Detected']:
            self.pieton_depuis = self.pieton_depuis or t
        else:
            self.pieton_depuis = None
        v['Pedestrian_Urgency'] = bool(self.pieton_depuis and t - self.pieton_depuis > 20)
        v['Camera_Fault'] = t - self.image_t > 2.0
        self.mb.ecrire_bobines(0, [v[n] for n in c.BOBINES])
        self.hb = (self.hb + 1) % 65536
        self.mb.ecrire_registre(c.REG_HEARTBEAT, self.hb)


def main():
    rclpy.init()
    try:
        rclpy.spin(Jetson())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


main()
