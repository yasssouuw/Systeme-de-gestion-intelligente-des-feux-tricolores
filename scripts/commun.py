"""Constantes partagées : géométrie du carrefour, caméra, adresses Modbus."""
import math

PORT_MODBUS = 5020          # 502 en réel (port réservé à root sous Linux)

# Bobines (Jetson -> automate), tableau 6.2 du dossier + compléments (7 et 8)
BOBINES = ['Vehicle_Detected', 'High_Traffic_A', 'High_Traffic_B', 'Pedestrian_Detected',
           'Pedestrian_Urgency', 'Emergency_Detected', 'Forbidden_Parking',
           'Emergency_Axis_B', 'Camera_Fault']
REG_HEARTBEAT, REG_MESSAGE, REG_ETAT = 0, 10, 11

MESSAGES = ['CIRCULATION NORMALE', 'TRAFIC IMPORTANT', "VEHICULE D'URGENCE - PRIORITE",
            'STATIONNEMENT INTERDIT', 'ATTENTION - PIETONS', 'DEFAUT SYSTEME']
MODES = ['NORMAL', 'ADAPTATIF', 'PRIORITAIRE', 'DEGRADE', 'SECURISE']

# Caméra verticale au-dessus du centre
CAM_H, CAM_FOV, CAM_PX = 35.0, 1.2, 640
CAM_F = (CAM_PX / 2) / math.tan(CAM_FOV / 2)

SPAWN = 28.0                # distance d'apparition des véhicules (m)
LIGNE_ARRET = 6.5
# approche : (axe, origine x, origine y, direction x, direction y)
APPROCHES = {
    'S': ('A', 2.0, -SPAWN, 0, 1),
    'N': ('A', -2.0, SPAWN, 0, -1),
    'O': ('B', -SPAWN, -2.0, 1, 0),
    'E': ('B', SPAWN, 2.0, -1, 0),
}
ZONE_STATIONNEMENT = (4.3, 7.3, 10.0, 16.0)   # xmin, xmax, ymin, ymax

NB_VOITURES, NB_AMBULANCES, NB_PIETONS = 16, 2, 6


def pixel_vers_monde(u, v, z=1.0):
    k = (CAM_H - z) / CAM_F
    return (u - CAM_PX / 2) * k, (CAM_PX / 2 - v) * k


def dans(x, y, zone):
    return zone[0] <= x <= zone[1] and zone[2] <= y <= zone[3]


def analyser(voitures, ambulances, pietons):
    """Règles de zones communes à la vision et au mode idéal. Entrées : listes (x, y)."""
    files = {
        'A': [(0, 4, -26, -5.5), (-4, 0, 5.5, 26)],
        'B': [(-26, -5.5, -4, 0), (5.5, 26, 0, 4)],
    }
    urgence = {
        'A': [(0.3, 3.7, -28, 4), (-3.7, -0.3, -4, 28)],
        'B': [(-28, 4, -3.7, -0.3), (-4, 28, 0.3, 3.7)],
    }
    n = {a: sum(any(dans(x, y, z) for z in files[a]) for x, y in voitures) for a in 'AB'}
    urg = {a: any(dans(x, y, z) for x, y in ambulances for z in urgence[a]) for a in 'AB'}
    ped = any(abs(x) < 7 and abs(y) < 7 for x, y in pietons)
    park = any(dans(x, y, ZONE_STATIONNEMENT) for x, y in voitures)
    return {
        'Vehicle_Detected': n['A'] + n['B'] > 0,
        'High_Traffic_A': n['A'] >= 3, 'High_Traffic_B': n['B'] >= 3,
        'Pedestrian_Detected': ped,
        'Emergency_Detected': urg['A'] or urg['B'],
        'Emergency_Axis_B': urg['B'] and not urg['A'],
        'Forbidden_Parking': park,
    }
