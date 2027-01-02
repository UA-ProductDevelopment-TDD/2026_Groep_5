"""Runs robot_scripts/zoeken/opruimen.py many times without a robot: 10 bricks of one colour on the mat, tray full -> dropzone -> empty.

    in the folder control_panel:  .venv\\Scripts\\python.exe dev-tools\\sim_opruimen.py [--runs 20] [--show]

REAL: opruimen(), zoek_ronde(), the driving to the tag and the tag detection on drawn pictures (see sim_tags.py for what that assumes).
PRETENDED: seeing a brick (closer than SIGHT cm and within 25 degrees), walking to it and grabbing it (85% works), and legen(), which
drops the bricks 12 to 22 cm behind the robot. So this checks the order of things and the counting, not the grabbing.
"""
import argparse
import contextlib
import io
import math
import sys
from multiprocessing import Pool
from unittest import mock

import numpy as np

import sim_tags
from sim_tags import P, nd
import opruimen
import zoek_ronde

SIGHT = 60


class Robot(sim_tags.Robot):
    BLOKJES_IN_BAKJE, pan = 0, 0

    def __init__(self, *place, bricks, goal, **more):
        super().__init__(*place, **more)
        self.bricks, self.goal, self.delivered, self.again, self.trips, self.most = bricks, goal, [], 0, [], 0
        self.wrong = self.random.uniform(.8, 1.2)

    def zoekhouding(self): self.stuur('kup', 3)
    def naderen_instellingen(self): return {'arm_richting': P.ARM_DRAAI_RICHTING}

    def stuur(self, command, wait=0.0):
        super().stuur(command, wait)
        if command.startswith(f'i {P.NEK} '):
            self.pan = int(command.split()[2])
        elif command.startswith('k'):
            self.pan = 0

    def picture(self):
        """The arm turns the camera, not the robot."""
        body, self.heading = self.heading, self.heading + self.pan * P.ARM_DRAAI_RICHTING
        try:
            return super().picture()
        finally:
            self.heading = body

    def draai_links(self, seconds):
        self.gyro_voor('')
        self.start_lopen(P.CMD_LINKS)
        self.clock += seconds
        self.stop_lopen()

    def draai_arm_stil(self, _side, seconds):   # zoek_ronde only turns left
        self.draai_links(seconds)

    def nearest(self):
        """The nearest brick he sees now, delivered or not: (cm, index in all bricks) or None."""
        cx, cy = self.camera()
        seen = []
        for i, (x, y) in enumerate(self.bricks + self.delivered):
            cm = math.dist((cx, cy), (x, y))
            if cm < SIGHT and abs(sim_tags.angle(math.degrees(math.atan2(y - cy, x - cx)) - self.heading)) < 25:
                seen.append((cm, i))
        return min(seen, default=None)

    def kijk(self, _colour):
        self.zoekhouding()
        found = self.nearest()
        if found is None:
            return None
        (cx, cy), (x, y) = self.camera(), (self.bricks + self.delivered)[found[1]]
        # The height in the picture as ZICHT_DICHT and ZICHT_VER say, but those are up to 20% wrong in this run.
        (y1, d1), (y2, d2) = P.ZICHT_DICHT, P.ZICHT_VER
        height = y1 + (math.dist((self.x, self.y), (x, y)) / 100 * self.wrong * self.random.normal(1, .04) - d1) * (y2 - y1) / (d2 - d1)
        return .5 + math.tan(math.radians(sim_tags.angle(math.degrees(math.atan2(y - cy, x - cx)) - self.heading))) * sim_tags.FOCAL / 640, height

    def grab(self, _colour, arm=False):
        found = self.nearest()
        self.clock += 25
        if found is None:
            return False
        index = found[1]
        x, y = (self.bricks + self.delivered)[index]
        self.heading = math.degrees(math.atan2(y - self.y, x - self.x)) + self.random.normal(0, 4)
        step = max(0, math.dist((self.x, self.y), (x, y)) - 18)
        self.x += step * math.cos(math.radians(self.heading))
        self.y += step * math.sin(math.radians(self.heading))
        self.path.append((self.x, self.y, self.heading))
        if self.random.random() > .85:
            return False
        if index < len(self.bricks):
            self.bricks.pop(index)
        else:
            self.delivered.pop(index - len(self.bricks))
            self.again += 1
        self.BLOKJES_IN_BAKJE += 1
        self.most = max(self.most, self.BLOKJES_IN_BAKJE)
        return True

    def legen(self):
        self.trips.append(self.BLOKJES_IN_BAKJE)
        for _ in range(self.BLOKJES_IN_BAKJE):
            a, cm = math.radians(self.heading + 180 + self.random.uniform(-15, 15)), 12 + self.random.uniform(0, 10)
            self.delivered.append((self.x + cm * math.cos(a), self.y + cm * math.sin(a)))
        self.BLOKJES_IN_BAKJE = 0
        self.stuur('ksit', 6)
        self.stuur(P.CMD_STIL, 1)


class Fixed:
    """The slider at its saved value."""
    def get(self): return {'stop_px': 160}


def run(seed):
    random, colour = np.random.default_rng([7, seed]), list(P.DROPZONE_TAG)[seed % 4]
    goal = P.DROPZONE_TAG[colour]
    tx, ty, _ = sim_tags.PLACES[goal]
    bricks = []
    while len(bricks) < 10:   # not already in the dropzone, and not on the very edge
        x, y = random.uniform(20, 100), random.uniform(20, 65)
        if math.dist((x, y), (tx, ty)) > 45:
            bricks.append((x, y))
    robot = Robot(60, 45, random.uniform(0, 360), bricks=bricks, goal=goal, random=random, live=Fixed())
    printed = io.StringIO()
    with mock.patch.object(nd, 'robot', robot), mock.patch.object(zoek_ronde, 'robot', robot), mock.patch.object(opruimen, 'robot', robot), \
            mock.patch.object(zoek_ronde, '_kijk', robot.kijk), mock.patch.object(zoek_ronde.naderen, 'naderen_en_grijpen', robot.grab), \
            mock.patch.dict(sys.modules, {'legen': mock.Mock(legen=robot.legen)}), \
            mock.patch.object(nd.time, 'time', lambda: robot.clock), \
            mock.patch.object(nd.time, 'sleep', lambda s: setattr(robot, 'clock', robot.clock + s)), contextlib.redirect_stdout(printed):
        total, reason = opruimen.opruimen(colour)
    far = max((math.dist(b, (tx, ty)) for b in robot.delivered), default=0)
    wrong = f'picked {robot.again} delivered bricks up again' if robot.again else f'{robot.most} in the tray' if robot.most > P.BAKJE_LEEG_NA \
        else f'stopped: {reason}' if robot.BLOKJES_IN_BAKJE or 'ronde' not in reason else 'the count is wrong' if total != sum(robot.trips) \
        else f'a brick lies {far:.0f} cm from the tag' if far > 50 else ''
    return {'seed': seed, 'colour': colour, 'wrong': wrong, 'delivered': len(robot.delivered), 'trips': robot.trips, 'far': far,
            'minutes': (robot.clock - 1000) / 60, 'text': printed.getvalue()}


def main():
    options = argparse.ArgumentParser()
    options.add_argument('--runs', type=int, default=20)
    options.add_argument('--first', type=int, default=0)
    options.add_argument('--jobs', type=int, default=4)
    options.add_argument('--show', action='store_true')
    options = options.parse_args()
    with Pool(options.jobs) as pool:
        results = pool.map(run, range(options.first, options.first + options.runs), chunksize=1)
    for r in results:
        print(f"nr {r['seed']:3} {r['colour']:6} {'GOED' if not r['wrong'] else 'FOUT: ' + r['wrong']:6}  {r['delivered']:2} van 10 weggebracht, "
              f"ritten {r['trips']}, verste {r['far']:.0f} cm van de tag, {r['minutes']:.0f} min")
        if r['wrong'] and options.show:
            print('    ' + r['text'].replace('\n', '\n    '))
    good = sum(not r['wrong'] for r in results)
    print(f"{good}/{len(results)} goed, gemiddeld {np.mean([r['delivered'] for r in results]):.1f} van 10 blokjes weggebracht")
    return 0 if good >= .9 * len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
