"""Positions des lampes (partagées)."""
import commun as c


def positions_lampes():
    d = {}
    poteaux = {'S': (4.9, -7.0), 'N': (-4.9, 7.0), 'O': (-7.0, -4.9), 'E': (7.0, 4.9)}
    for ap, (x, y) in poteaux.items():
        for coul, z in (('rouge', 4.2), ('orange', 3.5), ('vert', 2.8),
                        ('ped_rouge', 1.9), ('ped_vert', 1.3)):
            d[f'lampe_{ap}_{coul}'] = (x, y, z)
    for i in range(len(c.MESSAGES)):
        d[f'msg_{i}'] = (-9.0, 9.0, 4.0)
    return d


LAMPES = positions_lampes()
