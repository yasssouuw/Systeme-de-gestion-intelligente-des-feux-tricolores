"""Programme de l'automate (équivalent GRAFCET + Ladder), indépendant de ROS."""

FEUX = ['Green_A', 'Orange_A', 'Red_A', 'Green_B', 'Orange_B', 'Red_B', 'Ped_Green', 'Ped_Red']


class Automate:
    def __init__(self, echelle=0.25, securise='orange'):
        e = echelle
        self.vert = 40 * e
        self.orange = max(10 * e, 2.0)
        self.extension = 20 * e
        self.vert_min = max(15 * e, 3.0)
        self.pieton = max(20 * e, 5.0)
        self.degagement = 2.0
        self.urgence_max = 60.0
        self.securise = securise
        self.phase, self.t, self.suivant = 'ROUGE', 0.0, 'A'
        self.demande_pieton = False
        self.pieton_autorise = True
        self.defaut_critique = ''
        self.arret = False
        self.hb, self.hb_age = None, 99.0
        self.forcer_conflit = False
        self.clignote = 0.0

    def rearmer(self):
        self.arret = self.forcer_conflit = False
        if self.defaut_critique:
            self.defaut_critique = ''
        self.phase, self.t = 'ROUGE', 0.0

    def _aller(self, phase):
        self.phase, self.t = phase, 0.0

    def cycle(self, dt, v, heartbeat):
        """Une scrutation. Retourne (sorties, mode, code_message)."""
        self.t += dt
        self.clignote = (self.clignote + dt) % 1.0
        if heartbeat != self.hb:
            self.hb, self.hb_age = heartbeat, 0.0
        else:
            self.hb_age += dt
        degrade = self.hb_age > 2.0 or v['Camera_Fault']
        ped = not degrade and (v['Pedestrian_Detected'] or v['Pedestrian_Urgency'])
        urg = None
        if not degrade and v['Emergency_Detected']:
            urg = 'B' if v['Emergency_Axis_B'] else 'A'
        if ped and self.phase != 'PIETON':
            self.demande_pieton = True

        if not (self.arret or self.defaut_critique):
            self._sequence(v, degrade, urg)

        s = dict.fromkeys(FEUX, False)
        if self.phase in ('A_VERT', 'A_ORANGE', 'B_VERT', 'B_ORANGE'):
            axe, couleur = self.phase.split('_')
            autre = 'B' if axe == 'A' else 'A'
            s[('Green_' if couleur == 'VERT' else 'Orange_') + axe] = True
            s['Red_' + autre] = True
        else:
            s['Red_A'] = s['Red_B'] = True
        s['Ped_Green' if self.phase == 'PIETON' else 'Ped_Red'] = True
        if self.forcer_conflit:
            s['Green_A'] = s['Green_B'] = True

        # Interverrouillage (EXG-21)
        if (s['Green_A'] and s['Green_B']) or (s['Ped_Green'] and (s['Green_A'] or s['Green_B'])):
            self.defaut_critique = 'CONFLIT DE FEUX'

        if self.arret or self.defaut_critique:
            s = dict.fromkeys(FEUX, False)
            s['Ped_Red'] = True
            if self.securise == 'rouge':
                s['Red_A'] = s['Red_B'] = True
            else:
                s['Orange_A'] = s['Orange_B'] = self.clignote < 0.5
            return s, 'SECURISE', 5

        trafic = v['High_Traffic_A'] or v['High_Traffic_B']
        if degrade:
            return s, 'DEGRADE', 5
        if ped or self.phase == 'PIETON':
            return s, 'PRIORITAIRE', 4
        if urg:
            return s, 'PRIORITAIRE', 2
        if trafic:
            return s, 'ADAPTATIF', 1
        return s, 'NORMAL', 3 if v['Forbidden_Parking'] else 0

    def _sequence(self, v, degrade, urg):
        p = self.phase
        ped_attend = self.demande_pieton and self.pieton_autorise
        if p in ('A_VERT', 'B_VERT'):
            axe = p[0]
            autre = 'B' if axe == 'A' else 'A'
            duree = self.vert
            if (not degrade and not self.demande_pieton and v['High_Traffic_' + axe]
                    and not v['High_Traffic_' + autre]):
                duree += self.extension
            fin = self.t >= duree
            if ped_attend and not degrade:
                fin = self.t >= self.vert_min
            elif urg == autre:
                fin = self.t >= self.vert_min
            elif urg == axe:
                fin = self.t >= self.urgence_max
            if fin:
                self.suivant = autre
                self._aller(axe + '_ORANGE')
        elif p in ('A_ORANGE', 'B_ORANGE'):
            if self.t >= self.orange:
                if degrade and p == 'B_ORANGE':
                    self.demande_pieton = self.pieton_autorise = True
                self._aller('ROUGE')
        elif p == 'ROUGE':
            if self.t >= self.degagement:
                if ped_attend:
                    self._aller('PIETON')
                else:
                    self._aller((urg or self.suivant) + '_VERT')
                    self.pieton_autorise = True
        elif p == 'PIETON':
            if self.t >= self.pieton:
                self.demande_pieton = False
                self.pieton_autorise = False
                self._aller('ROUGE')
