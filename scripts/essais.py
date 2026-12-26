#!/usr/bin/env python3
"""Essais T1 à T7 et T9 du cahier des charges, sur la simulation lancée."""
import json
import sys
import time

import rclpy
from std_msgs.msg import String

rclpy.init()
node = rclpy.create_node('essais')
pub = node.create_publisher(String, '/scenario', 10)
histo, etat, resultats = [], {}, []


def recevoir(m):
    etat.clear()
    etat.update(json.loads(m.data))
    histo.append(etat['phase'])


node.create_subscription(String, '/plc/etat', recevoir, 10)


def attendre(cond, delai):
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        rclpy.spin_once(node, timeout_sec=0.1)
        if etat and cond():
            return True
    return False


def cmd(x):
    pub.publish(String(data=x))


def essai(nom, ok):
    resultats.append(ok)
    print(f"{'REUSSI' if ok else 'ECHEC '}  {nom}", flush=True)


def calme():
    for x in ('auto_off', 'normal', 'reparer', 'rearm'):
        cmd(x)
    attendre(lambda: etat['mode'] == 'NORMAL' and etat['code'] == 0
             and etat['phase'].endswith('VERT'), 60)


if not attendre(lambda: pub.get_subscription_count() >= 3, 60):
    sys.exit('La simulation ne tourne pas.')
calme()
histo.clear()
attendre(lambda: all(p in histo for p in ('A_VERT', 'A_ORANGE', 'B_VERT', 'B_ORANGE')), 60)
ordre = [p for i, p in enumerate(histo) if p != 'ROUGE' and (i == 0 or p != histo[i - 1])]
ref = ['A_VERT', 'A_ORANGE', 'B_VERT', 'B_ORANGE']
essai('T1 cycle normal', len(ordre) >= 4 and all(
    ref[(ref.index(a) + 1) % 4] == b for a, b in zip(ordre, ordre[1:])))

calme()
cmd('trafic_a')
essai('T2 trafic important', attendre(
    lambda: etat['variables']['High_Traffic_A'] and etat['mode'] == 'ADAPTATIF', 40))

calme()
cmd('pieton')
essai('T3 phase piéton', attendre(lambda: etat['phase'] == 'PIETON' and etat['code'] == 4
                                  and etat['sorties']['Red_A'] and etat['sorties']['Red_B'], 40))

calme()
cmd('urgence_b')
essai("T4 véhicule d'urgence", attendre(
    lambda: etat['code'] == 2 and etat['sorties']['Green_B'], 40)
    and attendre(lambda: etat['mode'] == 'NORMAL', 40))

calme()
cmd('stationnement')
essai('T5 stationnement interdit', attendre(lambda: etat['code'] == 3, 20))

essai('T6 message P4 de plus haute priorité', (cmd('pieton') or True)
      and attendre(lambda: etat['variables']['Forbidden_Parking'] and etat['code'] == 4, 30))

calme()
cmd('panne_jetson')
a = attendre(lambda: etat['mode'] == 'DEGRADE', 10)
b = attendre(lambda: etat['phase'] == 'PIETON', 60)
cmd('reparer')
attendre(lambda: etat['mode'] != 'DEGRADE', 10)
cmd('panne_camera')
essai('T7 pertes Jetson / caméra -> mode dégradé',
      a and b and attendre(lambda: etat['mode'] == 'DEGRADE', 10))

calme()
cmd('conflit')
a = attendre(lambda: etat['mode'] == 'SECURISE' and not etat['sorties']['Green_A']
             and not etat['sorties']['Green_B'], 10)
cmd('rearm')
attendre(lambda: etat['mode'] != 'SECURISE', 10)
cmd('arret')
essai('T9 verrouillage, arrêt d\'urgence, mode sécurisé',
      a and attendre(lambda: etat['mode'] == 'SECURISE', 10))
cmd('rearm')
cmd('auto_on')
attendre(lambda: False, 1)
print(f'{sum(resultats)}/{len(resultats)} essais réussis')
rclpy.shutdown()
sys.exit(0 if all(resultats) else 1)
