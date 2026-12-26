#!/usr/bin/env python3
"""Véhicules, piétons et lampes dans Gazebo (le monde physique)."""
import json
import math
import random
import time

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String

import commun as c
from trafic_positions import LAMPES

PARE = c.SPAWN - c.LIGNE_ARRET          # abscisse de la ligne d'arrêt


class Trafic(Node):
    def __init__(self):
        super().__init__('trafic')
        self.auto = bool(self.declare_parameter('trafic_auto', True).value)
        self.vehicules, self.pietons, self.attente = [], [], []
        self.parking = False
        self.sorties = {}
        self.code = 0
        self.poses = {}
        self.prochain = 0.0
        self.prochain_pieton = self.prochain_ambulance = 0.0
        self.avant = time.monotonic()
        self.pub = self.create_publisher(String, '/sim/objets', 10)
        self.pub_poses = self.create_publisher(String, '/sim/poses', 1)
        self.create_subscription(String, '/plc/etat', self.etat, 10)
        self.create_subscription(String, '/scenario', self.scenario, 10)
        self.create_timer(1 / 15, self.pas)
        if self.auto:      # des objets visibles dès le lancement
            self.attente = [(a, 'voiture') for a in 'SNOESNOE'] + [('O', 'ambulance')]
            self.ajouter_pieton()
            self.ajouter_pieton()

    def etat(self, m):
        d = json.loads(m.data)
        self.sorties, self.code = d['sorties'], d['code']

    def scenario(self, m):
        s = m.data
        if s in ('trafic_a', 'trafic_b'):
            for ap in ('S', 'N') if s.endswith('a') else ('O', 'E'):
                self.attente += [(ap, 'voiture')] * 4
        elif s in ('urgence_a', 'urgence_b'):
            self.attente.insert(0, ('S' if s.endswith('a') else 'O', 'ambulance'))
        elif s == 'pieton':
            self.ajouter_pieton()
        elif s == 'stationnement':
            self.parking = True
        elif s == 'retirer_stationnement':
            self.parking = False
        elif s == 'normal':
            self.attente, self.vehicules, self.pietons, self.parking = [], [], [], False
        elif s == 'auto_on':
            self.auto = True
        elif s == 'auto_off':
            self.auto = False

    def ajouter_pieton(self):
        libres = [i for i in range(c.NB_PIETONS) if i not in [p['id'] for p in self.pietons]]
        if libres:
            i = libres[0]
            y = 5.0 if i % 2 == 0 else -5.0
            self.pietons.append({'id': i, 'x': -5.2, 'y': y, 'marche': False, 't0': 0.0})

    def apparaitre(self):
        for k, (ap, genre) in enumerate(self.attente):
            total = c.NB_VOITURES - 1 if genre == 'voiture' else c.NB_AMBULANCES
            pris = [v['id'] for v in self.vehicules if v['genre'] == genre]
            libres = [i for i in range(total) if i not in pris]
            if libres and all(v['s'] > 6 for v in self.vehicules if v['ap'] == ap):
                self.vehicules.append({'id': libres[0], 'genre': genre, 'ap': ap,
                                       's': 0.0, 'v': 6.0})
                del self.attente[k]
                return

    def rouler(self, dt):
        for ap, (axe, *_) in c.APPROCHES.items():
            file = sorted((v for v in self.vehicules if v['ap'] == ap), key=lambda v: -v['s'])
            devant = None
            for v in file:
                demi = 1.7
                libre = 1e9
                if devant is not None:
                    libre = devant['s'] - v['s'] - 5.0
                reste = PARE - (v['s'] + demi)
                vert = self.sorties.get('Green_' + axe, False)
                orange = self.sorties.get('Orange_' + axe, False)
                # mode sécurisé : les véhicules marquent l’arrêt à la ligne
                if reste > -0.3 and not vert:
                    securise = self.code == 5 and not self.sorties.get('Red_A') \
                        and not self.sorties.get('Green_A') and not self.sorties.get('Green_B')
                    peut_arreter = reste >= v['v'] ** 2 / 16
                    if securise or not (orange and not peut_arreter):
                        libre = min(libre, max(reste, 0.0))
                cible = min(9.0 if v['genre'] == 'ambulance' else 7.0,
                            math.sqrt(2 * 6.0 * max(libre, 0.0)))
                v['v'] = min(cible, v['v'] + 4.0 * dt)
                v['s'] += v['v'] * dt
                devant = v
        self.vehicules = [v for v in self.vehicules if v['s'] < 2 * c.SPAWN]

    def marcher(self, dt):
        t = time.monotonic()
        vert = self.sorties.get('Ped_Green', False)
        if not vert:
            self.debut_vert = None
        elif getattr(self, 'debut_vert', None) is None:
            self.debut_vert = t
        for p in self.pietons:
            if vert and t - self.debut_vert < 1.0:
                p['marche'] = True
            if p['marche']:
                p['x'] += 2.5 * dt
        self.pietons = [p for p in self.pietons if p['x'] < 5.2]

    def placer(self, nom, x, y, z, lacet=0.0):
        self.poses[nom] = f'{nom} {x:.2f} {y:.2f} {z:.2f} {lacet:.3f}'

    def pas(self):
        t = time.monotonic()
        dt, self.avant = min(t - self.avant, 0.2), t
        if self.auto:
            if not self.prochain_pieton:
                self.prochain, self.prochain_pieton = t + 3, t + 15
                self.prochain_ambulance = t + 40
            if t > self.prochain and len(self.vehicules) < 8:
                self.attente.append((random.choice('SNOE'), 'voiture'))
                self.prochain = t + random.uniform(2.0, 4.0)
            if t > self.prochain_pieton:
                self.ajouter_pieton()
                self.prochain_pieton = t + random.uniform(15.0, 25.0)
            if t > self.prochain_ambulance:
                self.attente.insert(0, (random.choice('SNOE'), 'ambulance'))
                self.prochain_ambulance = t + random.uniform(35.0, 50.0)
        self.apparaitre()
        self.rouler(dt)
        self.marcher(dt)

        objets = {'voiture': [], 'ambulance': [], 'pieton': []}
        poses = {}
        for v in self.vehicules:
            _, x0, y0, dx, dy = c.APPROCHES[v['ap']]
            x, y = x0 + dx * v['s'], y0 + dy * v['s']
            poses[f"{v['genre']}_{v['id']}"] = (x, y, 0.0, math.atan2(dy, dx))
            objets[v['genre']].append((x, y))
        if self.parking:
            z = c.ZONE_STATIONNEMENT
            x, y = (z[0] + z[1]) / 2, (z[2] + z[3]) / 2
            poses[f'voiture_{c.NB_VOITURES - 1}'] = (x, y, 0.0, math.pi / 2)
            objets['voiture'].append((x, y))
        for p in self.pietons:
            poses[f"pieton_{p['id']}"] = (p['x'], p['y'], 0.0, 0.0)
            objets['pieton'].append((p['x'], p['y']))
        self.pub.publish(String(data=json.dumps(objets)))

        for genre, n in (('voiture', c.NB_VOITURES), ('ambulance', c.NB_AMBULANCES),
                         ('pieton', c.NB_PIETONS)):
            for i in range(n):
                nom = f'{genre}_{i}'
                self.placer(nom, *poses.get(nom, (-16.0 + 2 * i, 20.0, -10.0)))
        s = self.sorties
        for ap, (axe, *_) in c.APPROCHES.items():
            for coul, cle in (('rouge', 'Red_'), ('orange', 'Orange_'), ('vert', 'Green_')):
                self.lampe(f'lampe_{ap}_{coul}', s.get(cle + axe, False))
            self.lampe(f'lampe_{ap}_ped_vert', s.get('Ped_Green', False))
            self.lampe(f'lampe_{ap}_ped_rouge', s.get('Ped_Red', False))
        for i in range(len(c.MESSAGES)):
            self.lampe(f'msg_{i}', i == self.code)
        self.pub_poses.publish(String(data=chr(10).join(self.poses.values())))

    def lampe(self, nom, allumee):
        x, y, z = LAMPES[nom]
        self.placer(nom, x, y, z if allumee else -10.0)


def main():
    rclpy.init()
    try:
        rclpy.spin(Trafic())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
