#!/usr/bin/env python3
"""Génère worlds/carrefour.sdf."""
import os
import sys

ici = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ici, 'scripts'))
sys.dont_write_bytecode = True
import commun as c  # noqa: E402

BLANC, GRIS, NOIR = (0.85, 0.85, 0.85), (0.18, 0.18, 0.19), (0.04, 0.04, 0.04)


def mat(rgb, lum=0.0):
    r, g, b = rgb
    d = 1 - lum
    return (f'<material><ambient>{r*d} {g*d} {b*d} 1</ambient>'
            f'<diffuse>{r*d} {g*d} {b*d} 1</diffuse><specular>0 0 0 1</specular>'
            f'<emissive>{r*lum} {g*lum} {b*lum} 1</emissive></material>')


def box(n, x, y, z, sx, sy, sz, rgb, lum=0.0):
    return (f'<visual name="{n}"><pose>{x} {y} {z} 0 0 0</pose><geometry><box><size>'
            f'{sx} {sy} {sz}</size></box></geometry><cast_shadows>false</cast_shadows>'
            f'{mat(rgb, lum)}</visual>')


def boule(n, x, y, z, r, rgb, lum=0.0):
    return (f'<visual name="{n}"><pose>{x} {y} {z} 0 0 0</pose><geometry><sphere><radius>{r}'
            f'</radius></sphere></geometry><cast_shadows>false</cast_shadows>{mat(rgb, lum)}</visual>')


def mobile(nom, x, y, z, visuels):
    return (f'<model name="{nom}"><pose>{x} {y} {z} 0 0 0</pose><link name="l">'
            '<gravity>false</gravity><inertial><mass>1</mass></inertial>'
            f'{visuels}</link></model>')


from trafic_positions import LAMPES  # noqa: E402

v = [box('sol', 0, 0, -0.2, 70, 70, 0.1, (0.32, 0.36, 0.30)),
     box('route_a', 0, 0, -0.12, 8, 60, 0.1, GRIS), box('route_b', 0, 0, -0.121, 60, 8, 0.1, GRIS)]
for i, s in enumerate((-1, 1)):
    for k in range(5):
        d = -3.2 + 1.6 * k
        v.append(box(f'pa{i}{k}', d, 5 * s, -0.06, 0.7, 1.6, 0.02, BLANC))
        v.append(box(f'pb{i}{k}', 5 * s, d, -0.06, 1.6, 0.7, 0.02, BLANC))
    for k in range(6):
        d = s * (9 + 4 * k)
        v.append(box(f'la{i}{k}', 0, d, -0.06, 0.15, 2, 0.02, BLANC))
        v.append(box(f'lb{i}{k}', d, 0, -0.06, 2, 0.15, 0.02, BLANC))
for ap, x, y, sx, sy in (('S', 2, -6.3, 4, 0.3), ('N', -2, 6.3, 4, 0.3),
                         ('O', -6.3, -2, 0.3, 4), ('E', 6.3, 2, 0.3, 4)):
    v.append(box('arret_' + ap, x, y, -0.06, sx, sy, 0.02, BLANC))
z = c.ZONE_STATIONNEMENT
v.append(box('interdit', (z[0]+z[1])/2, (z[2]+z[3])/2, -0.1, z[1]-z[0], z[3]-z[2], 0.04,
             (0.45, 0.2, 0.15)))
for ap in 'SNOE':
    x, y, _ = LAMPES[f'lampe_{ap}_rouge']
    # boîtiers derrière les lampes, poteaux, lentilles éteintes
    v.append(box('mat_' + ap, x, y, 2.0, 0.18, 0.18, 4.0, NOIR))
    for coul, rgb in (('rouge', (0.2, 0.05, 0.05)), ('orange', (0.2, 0.14, 0.05)),
                      ('vert', (0.05, 0.18, 0.05)), ('ped_rouge', (0.2, 0.05, 0.05)),
                      ('ped_vert', (0.05, 0.18, 0.05))):
        _, _, h = LAMPES[f'lampe_{ap}_{coul}']
        v.append(boule(f'off_{ap}_{coul}', x, y, h, 0.26, rgb))
v += [box('p4_mat', -9, 9, 1.6, 0.25, 0.25, 3.2, NOIR),
      box('p4_cadre', -9, 9, 4.0, 3.4, 0.3, 1.8, NOIR)]

m = [f'<model name="decor"><static>true</static><link name="l">{"".join(v)}</link></model>']
for i in range(c.NB_VOITURES):
    m.append(mobile(f'voiture_{i}', -16 + 2 * i, 20, -10,
                    box('caisse', 0, 0, 0.7, 3.4, 1.8, 1.0, (0, 0, 1), 0.7) +
                    box('toit', -0.3, 0, 1.4, 1.6, 1.6, 0.4, (0, 0, 1), 0.7)))
for i in range(c.NB_AMBULANCES):
    m.append(mobile(f'ambulance_{i}', -16 + 2 * i, 22, -10,
                    box('caisse', 0, 0, 1.2, 3.8, 2.0, 2.0, (0, 1, 1), 0.7)))
for i in range(c.NB_PIETONS):
    m.append(mobile(f'pieton_{i}', -16 + 2 * i, 24, -10,
                    box('corps', 0, 0, 0.8, 0.8, 0.8, 1.6, (1, 0, 1), 0.7)))
msg_rgb = [(0, 0.9, 0), (1, 0.6, 0), (0.9, 0.9, 0.9), (0.9, 0.4, 0.1), (1, 1, 0), (1, 0, 0)]
for nom in LAMPES:
    if nom.startswith('msg_'):
        rgb = msg_rgb[int(nom[4:])]
        vis = box('ecran', 0, 0, 0, 3.0, 0.45, 1.4, rgb, 0.9)
    else:
        coul = nom.rsplit('_', 1)[1]
        rgb = {'rouge': (1, 0, 0), 'orange': (1, 0.55, 0), 'vert': (0, 1, 0)}[coul]
        vis = boule('lentille', 0, 0, 0, 0.33, rgb, 0.9)
    m.append(mobile(nom, LAMPES[nom][0], LAMPES[nom][1], -10, vis))
cam = (f'<model name="camera"><static>true</static><pose>0 0 {c.CAM_H} 0 1.5707963 1.5707963</pose>'
       '<link name="l"><sensor name="cam" type="camera"><topic>/camera/image</topic>'
       '<update_rate>10</update_rate><always_on>true</always_on><camera>'
       f'<horizontal_fov>{c.CAM_FOV}</horizontal_fov><image><width>{c.CAM_PX}</width>'
       f'<height>{c.CAM_PX}</height><format>R8G8B8</format></image>'
       '<clip><near>0.5</near><far>100</far></clip></camera></sensor></link></model>')

plugins = ''.join(f'<plugin filename="gz-sim-{f}-system" name="gz::sim::systems::{n}">{x}</plugin>'
                  for f, n, x in (('physics', 'Physics', ''),
                                  ('user-commands', 'UserCommands', ''),
                                  ('scene-broadcaster', 'SceneBroadcaster', ''),
                                  ('sensors', 'Sensors', '<render_engine>ogre2</render_engine>')))
sdf = ('<?xml version="1.0"?><sdf version="1.9"><world name="carrefour">'
       '<physics name="p" type="ignored"><max_step_size>0.01</max_step_size>'
       '<real_time_factor>1</real_time_factor></physics>' + plugins +
       '<scene><ambient>0.6 0.6 0.6 1</ambient><background>0.6 0.7 0.8 1</background>'
       '<shadows>false</shadows></scene>'
       '<gui fullscreen="0"><plugin filename="MinimalScene" name="3D View"><gz-gui><title>3D</title>'
       '<property type="bool" key="showTitleBar">false</property>'
       '<property type="string" key="state">docked</property></gz-gui><engine>ogre2</engine>'
       '<scene>scene</scene><camera_pose>0 -38 32 0 0.70 1.5708</camera_pose></plugin>'
       + ''.join(f'<plugin filename="{p}" name="{p}"><gz-gui><property key="state" type="string">'
                 'floating</property><property key="width" type="double">5</property>'
                 '<property key="height" type="double">5</property>'
                 '<property key="showTitleBar" type="bool">false</property></gz-gui></plugin>'
                 for p in ('GzSceneManager', 'InteractiveViewControl')) +
       '</gui><light type="directional" name="soleil"><cast_shadows>false</cast_shadows>'
       '<pose>0 0 20 0 0 0</pose><diffuse>0.7 0.7 0.7 1</diffuse>'
       '<direction>-0.3 0.2 -0.9</direction></light>' + cam + ''.join(m) + '</world></sdf>')
with open(os.path.join(ici, 'worlds', 'carrefour.sdf'), 'w') as f:
    f.write(sdf)
