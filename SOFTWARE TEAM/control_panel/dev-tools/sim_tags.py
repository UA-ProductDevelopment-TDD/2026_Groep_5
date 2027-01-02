"""Drives robot_scripts/zoeken/naar_dropzone.py many times without a robot, camera, panel or screen: "ga naar tag N" and empty the tray.

    in the folder control_panel:  .venv\\Scripts\\python.exe dev-tools\\sim_tags.py            (every scenario 20 times)
                                  .venv\\Scripts\\python.exe dev-tools\\sim_tags.py --runs 5 --only doel_links --show

REAL: the detection (zoek_tags on drawn pictures), the decisions, the driving loop, naar_tag_en_lossen() and the slider values (tagzone.Live,
on a copy of parameters.py). PRETENDED: robot.py (a place and a direction that change with noise) and legen() (it only counts).
sim_dropzone.py does the same in the panel's simulation, with the real robot.py and the real legen(), but at real speed.

NOT REAL, so this says nothing about how the real robot walks or how well the real camera sees: 16.8 cm/s and 27 degrees/s (plus or minus
15% per run and 10% per step), a 60 degree wide view, the camera 10 cm in front of the middle of the robot, level, and 6 cm lower than
the middle of the tags. Slipping, bumping into things, uneven light and motion blur are not in it.
"""
import argparse
import contextlib
import io
import math
import sys
import tempfile
import types
from multiprocessing import Pool
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

HERE = Path(__file__).resolve()
SCRIPTS = HERE.parents[2] / 'robot_scripts'
for folder in (SCRIPTS, SCRIPTS / 'zoeken', HERE.parents[1] / 'app'):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
import naar_dropzone as nd
import parameters as P
import tagzone

MAT = (120, 80)   # cm
# Tag -> x, y (cm, seen from above, y points down) and the direction it faces (degrees). Clockwise: 1-4 dropzones, 5-7 edges.
PLACES = {1: (15, 0, 90), 2: (45, 0, 90), 3: (75, 0, 90), 4: (105, 0, 90), 5: (120, 40, 180), 6: (60, 80, 270), 7: (0, 40, 0)}
WALK, TURN, FOV, AHEAD = 16.8, 27, 60, 10
FOCAL = 320 / math.tan(math.radians(FOV / 2))   # pixels in a picture of 640 wide
_family = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
_edge = round(200 * P.TAG_RAND_CM / P.TAG_GROOTTE_CM)
SHEETS = {n: cv2.copyMakeBorder(cv2.aruco.generateImageMarker(_family, n, 200), _edge, _edge, _edge, _edge, cv2.BORDER_CONSTANT, value=235) for n in PLACES}


def angle(degrees):
    return (degrees + 180) % 360 - 180


class Robot:
    """Stands in for robot.py."""
    CAMERA_BACK = P.CAMERA_INSTELLINGEN['framesize']

    def __init__(self, x, y, heading, random, live, tags=PLACES, drift=0.0, speed=1.0, hide=None, on_photo=None):
        self.x, self.y, self.heading, self.random, self.live, self.tags = x, y, heading, random, live, tags
        self.drift, self.hide, self.on_photo = drift, hide or (), on_photo
        self.walk, self.turn = WALK * speed * random.uniform(.85, 1.15), TURN * speed * random.uniform(.85, 1.15)
        self.light = random.uniform(.6, .95)
        self.clock, self.width, self.photos, self.gait, self.goal_seen = 1000.0, 320, 0, None, 0
        self.sent, self.widths, self.unloads, self.path, self.stop_values = [], [], [], [(x, y, heading)], []

    # what naar_dropzone.py uses of robot.py
    def stuur(self, command, wait=0.0):
        self.sent.append(command)
        self.clock += wait

    def rechtstaan(self): self.stuur('kup', 2)
    def gyro_voor(self, _): self.clock += .3
    def toon_live(self, _): pass
    def camera_instellen(self, **values): self.width = 640 if values.get('framesize') == P.TAG_FRAMESIZE else 320

    def start_lopen(self, command):
        self.stuur(command)
        self.gait, self.since = command, self.clock

    def stop_lopen(self):
        seconds, steps = self.clock - self.since, 5
        self.stuur(P.CMD_STIL, .8)
        amount = seconds * self.random.normal(1, .1) / steps
        wander = self.random.normal(0, 3) * seconds
        for _ in range(steps):
            if self.gait == P.CMD_VOORUIT:
                self.heading += self.drift * amount + wander / steps
                self.x += self.walk * amount * math.cos(math.radians(self.heading))
                self.y += self.walk * amount * math.sin(math.radians(self.heading))
            else:
                self.heading += self.turn * amount * (1 if self.gait == P.CMD_RECHTS else -1)   # y points down: clockwise grows
        self.path.append((self.x, self.y, self.heading))
        self.gait = None

    def tag_instellingen(self):
        self.stop_values.append(self.live.get()['stop_px'])
        return self.live.get()

    def tag_meting(self, _, width): self.widths.append(width)

    def foto(self, **_):
        self.clock += .15
        if self.width == 640:
            self.photos += 1
            if self.on_photo:
                self.on_photo(self)
        return self.picture()

    # the world
    def camera(self):
        a = math.radians(self.heading)
        return self.x + AHEAD * math.cos(a), self.y + AHEAD * math.sin(a)

    def to_tag(self, n):
        """cm from the camera to the tag, and how many degrees it is to the right of straight ahead."""
        cx, cy = self.camera()
        dx, dy = self.tags[n][0] - cx, self.tags[n][1] - cy
        return math.hypot(dx, dy), angle(math.degrees(math.atan2(dy, dx)) - self.heading)

    def picture(self):
        width, height = self.width, self.width * 3 // 4
        focal, big = FOCAL * width / 640, np.full((height * 2, width * 2), 130, np.uint8)
        (cx, cy), a = self.camera(), math.radians(self.heading)
        half = P.TAG_GROOTTE_CM / 2 + P.TAG_RAND_CM
        for n, (x, y, facing) in sorted(self.tags.items(), key=lambda item: -self.to_tag(item[0])[0]):
            if n in self.hide and self.photos in self.hide[n]:
                continue
            f = math.radians(facing)
            if (cx - x) * math.cos(f) + (cy - y) * math.sin(f) <= 0:
                continue                                          # seen from behind
            corners = []
            for side, up in ((-1, 1), (1, 1), (1, -1), (-1, -1)):   # from the top left for someone who looks at the tag
                px, py = x + side * half * math.sin(f) - cx, y - side * half * math.cos(f) - cy
                corners.append((-px * math.sin(a) + py * math.cos(a), -(P.TAG_BOVEN_CAMERA_CM + up * half), px * math.cos(a) + py * math.sin(a)))
            if min(c[2] for c in corners) < 3:
                continue
            target = np.float32([(focal * c[0] / c[2] + width / 2, focal * c[1] / c[2] + height / 2) for c in corners]) * 2
            size = SHEETS[n].shape[0]
            matrix = cv2.getPerspectiveTransform(np.float32([(0, 0), (size, 0), (size, size), (0, size)]), target)
            cv2.warpPerspective(SHEETS[n], matrix, (width * 2, height * 2), big, flags=cv2.INTER_AREA, borderMode=cv2.BORDER_TRANSPARENT)
        claw = [(.2, 1), (.52, .64), (.68, .64), (1, .9), (1, 1)]   # about as in robot_scripts/fotos
        cv2.fillPoly(big, [np.int32([(p * width * 2, q * height * 2) for p, q in claw])], 45)
        small = cv2.GaussianBlur(cv2.resize(big, (width, height), interpolation=cv2.INTER_AREA), (3, 3), .7).astype(float) * self.light
        small += self.random.normal(0, 5, small.shape)
        jpeg = cv2.imencode('.jpg', np.clip(small, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 80])[1]
        return cv2.imdecode(jpeg, cv2.IMREAD_COLOR)

    def sees(self):
        """Tag -> x in the picture, before anything moves."""
        self.width = 640
        found = {t.id: t for t in nd.zoek_tags(self.picture())}
        self.width = 320
        return found


def drive(robot, goal):
    """The real naar_tag_en_lossen(goal) with this robot. Returns (result, what it printed)."""
    def unload():
        robot.unloads.append({'widths': robot.widths[-P.TAG_GOED_BEELDEN:], 'stop': robot.stop_values[-1], 'sent': len(robot.sent)})
        robot.stuur('ksit', 2)
        robot.stuur(P.CMD_STIL, 1)

    def arrive():
        distance, _ = robot.to_tag(goal)
        bearings = {n: abs(robot.to_tag(n)[1]) for n in robot.tags}
        robot.arrival = {'cm': distance, 'faces': min(bearings, key=bearings.get), 'off': bearings[goal]}
        real_unload()

    real_unload, robot.arrival, printed = nd.lossen, None, io.StringIO()
    with mock.patch.object(nd, 'robot', robot), mock.patch.object(nd, 'lossen', arrive), \
            mock.patch.dict(sys.modules, {'legen': types.SimpleNamespace(legen=unload)}), \
            mock.patch.object(nd.time, 'time', lambda: robot.clock), \
            mock.patch.object(nd.time, 'sleep', lambda s: setattr(robot, 'clock', robot.clock + s)), contextlib.redirect_stdout(printed):
        result = nd.naar_tag_en_lossen(goal)
    return result, printed.getvalue()


def start(random, live, fits, heading=None, area=((25, 95), (35, 62)), **more):
    """A robot on a random place for which fits(robot, what it sees) is true."""
    for _ in range(4000):
        place = random.uniform(*area[0]), random.uniform(*area[1]), random.uniform(0, 360) if heading is None else heading(random)
        robot = Robot(*place, random, live, **more)
        if fits(robot):
            return robot
    raise RuntimeError('no start place fits this scenario')


def looks(goal, low, high):
    """The goal is between these places in the picture (0 = left, 1 = right), and the real detection sees it."""
    def fits(robot):
        cm, bearing = robot.to_tag(goal)
        if cm < 40 or not low < .5 + math.tan(math.radians(max(-80, min(80, bearing)))) * FOCAL / 640 < high:
            return False
        seen = robot.sees()
        return goal in seen and low < seen[goal].x < high
    return fits


def unloaded_well(robot, result, goal):
    """'' if he stopped at the right tag, wide enough three times, and emptied the tray exactly once; otherwise what is wrong."""
    if not result or len(robot.unloads) != 1:
        return f'result {result}, {len(robot.unloads)} times emptied'
    unload = robot.unloads[0]
    if any(w is None or w < unload['stop'] for w in unload['widths']) or len(unload['widths']) < P.TAG_GOED_BEELDEN:
        return f"emptied before the threshold: {unload['widths']}"
    if robot.arrival['faces'] != goal:
        return f"stands in front of tag {robot.arrival['faces']}"
    # Seen at an angle, the nearest side of the tag (that is what zoek_tags measures) is up to half a tag closer than its middle.
    if robot.arrival['cm'] > FOCAL * P.TAG_GROOTTE_CM / unload['stop'] + P.TAG_GROOTTE_CM / 2:
        return f"stopped {robot.arrival['cm']:.0f} cm away"
    if any(c in (P.CMD_VOORUIT, P.CMD_LINKS, P.CMD_RECHTS) for c in robot.sent[unload['sent']:]) or robot.sent[-1] != P.CMD_STIL:
        return 'moved after emptying'
    return off_the_mat(robot)


def off_the_mat(robot):
    return '' if all(0 < x < MAT[0] and 0 < y < MAT[1] for x, y, _ in robot.path) else 'walked off the mat'


def normal(low=0.0, high=1.0, **more):
    def scenario(random, live, seed):
        goal = 1 + seed % 4
        robot = start(random, live, looks(goal, low, high), **more)
        result, text = drive(robot, goal)
        return robot, goal, unloaded_well(robot, result, goal), text
    return scenario


def three_visible(random, live, seed):
    robot = start(random, live, lambda r: abs(angle(r.heading + 38)) < 15 and set(r.sees()) == {3, 4, 5}, area=((25, 75), (40, 72)))
    result, text = drive(robot, 4)
    return robot, 4, unloaded_well(robot, result, 4), text


def not_in_view(random, live, seed):
    goal = 1 + seed % 4
    robot = start(random, live, lambda r: abs(r.to_tag(goal)[1]) > 60 and goal not in r.sees())
    result, text = drive(robot, goal)
    return robot, goal, unloaded_well(robot, result, goal), text


def lost_on_the_way(random, live, seed):
    goal, first = 1 + seed % 4, int(random.integers(2, 5))
    robot = start(random, live, looks(goal, .1, .9), hide={goal: range(first, first + int(random.integers(1, 7)))})
    result, text = drive(robot, goal)
    hidden = any(w is None for w in robot.widths)
    return robot, goal, unloaded_well(robot, result, goal) or ('' if hidden else 'the goal was never lost'), text


def slider(value):
    def scenario(random, live, seed):
        """The slider moves while he drives; it must also survive a restart of the panel."""
        goal = 1 + seed % 4

        def move(robot):
            if robot.photos == 2:
                live.set({'stop_px': value})
                live.save()
        robot = start(random, live, lambda r: r.to_tag(goal)[0] > 60 and looks(goal, .1, .9)(r), on_photo=move)
        result, text = drive(robot, goal)
        wrong = unloaded_well(robot, result, goal)
        if not wrong and (robot.unloads[0]['stop'] != value or tagzone.Live(live.path).get() != {'stop_px': value}):
            wrong = 'the slider value was not used or not kept'
        return robot, goal, wrong, text
    return scenario


def edge_close(random, live, seed):
    """He starts close to an edge tag and looks at it. He must turn away from it first, never get closer to it, and still reach the goal."""
    edge, goal = 5, 1 + seed % 4

    def fits(robot):
        tag = robot.sees().get(edge)
        return tag is not None and tag.breedte > P.RANDTAG_BREEDTE_PX * 1.05 and goal not in robot.sees()
    robot = start(random, live, fits, heading=lambda r: r.uniform(-25, 25), area=((76, 92), (32, 48)))
    before, side = robot.to_tag(edge)
    result, text = drive(robot, goal)
    gaits = [c for c in robot.sent if c in (P.CMD_VOORUIT, P.CMD_LINKS, P.CMD_RECHTS)]
    if 'RAND: ' not in text or gaits[0] == P.CMD_VOORUIT:
        return robot, goal, 'did not turn away', text
    # The side is only clear when the tag is not in the middle of the picture.
    if abs(side) > 3 and gaits[0] != (P.CMD_LINKS if side > 0 else P.CMD_RECHTS):
        return robot, goal, 'turned towards the edge', text
    closest = min(math.dist((x, y), PLACES[edge][:2]) for x, y, _ in robot.path)
    if closest < math.dist(robot.path[0][:2], PLACES[edge][:2]) - 5:
        return robot, goal, 'came closer to the edge', text
    return robot, goal, unloaded_well(robot, result, goal), text


def never_found(random, live, seed):
    """Even runs: the goal is not there. Odd runs: it is, but he does not get anywhere (the time limit)."""
    goal, slips = 1 + seed % 4, seed % 2 == 1
    tags = PLACES if slips else {n: place for n, place in PLACES.items() if n != goal}
    robot = start(random, live, looks(goal, .1, .9) if slips else lambda r: True, tags=tags, speed=0 if slips else 1.0)
    begin = robot.clock
    result, text = drive(robot, goal)
    seconds = robot.clock - begin
    wrong = 'emptied or said it worked' if result or robot.unloads else 'did not stop' if robot.sent[-1] != P.CMD_STIL else \
        f'took {seconds:.0f} s' if seconds > P.TAG_MAX_S + 15 else off_the_mat(robot)
    return robot, goal, wrong, text


SCENARIOS = {
    'doel_links': normal(.08, .38), 'doel_midden': normal(.42, .58), 'doel_rechts': normal(.62, .92),
    'zie_3_4_5_doel_4': three_visible, 'doel_niet_in_beeld': not_in_view, 'doel_even_kwijt': lost_on_the_way,
    'wijkt_af_naar_rechts': normal(.1, .9, drift=10.0),   # degrees per second of walking
    'schuifje_lager_110': slider(110), 'schuifje_hoger_185': slider(185),
    'randtag_dichtbij': edge_close, 'doel_nooit_gevonden': never_found,
}


def run(job):
    name, seed = job
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'parameters.py'   # never the real file
        path.write_bytes((SCRIPTS / 'parameters.py').read_bytes())
        live = tagzone.Live(path)
        live.set({'stop_px': 160})
        number = list(SCENARIOS).index(name) if name in SCENARIOS else 99
        scenario = SCENARIOS.get(name) or slider(int(name.split('_')[1]))
        robot, goal, wrong, text = scenario(np.random.default_rng([number, seed]), live, seed)
    arrival = robot.arrival or {}
    return {'name': name, 'seed': seed, 'goal': goal, 'wrong': wrong, 'text': text, 'unloads': len(robot.unloads), 'cm': arrival.get('cm'),
            'off': arrival.get('off'), 'wrong_tag': bool(robot.unloads) and arrival.get('faces') != goal, 'seconds': robot.clock - 1000,
            'photos': robot.photos}


def main():
    options = argparse.ArgumentParser()
    options.add_argument('--runs', type=int, default=20)
    options.add_argument('--first', type=int, default=0, help='number of the first run: another number gives other start places')
    options.add_argument('--only', nargs='*', default=list(SCENARIOS), choices=list(SCENARIOS))
    options.add_argument('--jobs', type=int, default=4)
    options.add_argument('--sweep', nargs='*', type=int, default=[], help='instead: slider values to try, e.g. --sweep 160 200 240')
    options.add_argument('--show', action='store_true', help='print what the script said in the runs that went wrong')
    options = options.parse_args()
    if options.sweep:
        options.only = [f'schuifje_{value}' for value in options.sweep]
    jobs = [(name, seed) for name in options.only for seed in range(options.first, options.first + options.runs)]
    with Pool(options.jobs) as pool:
        results = pool.map(run, jobs, chunksize=2)
    good_enough = True
    print(f"{'scenario':22} {'goed':>7} {'gelost':>7} {'verkeerde tag':>14} {'cm tot tag':>12} {'s per rit':>10}")
    for name in options.only:
        rows = [r for r in results if r['name'] == name]
        good, cms = sum(not r['wrong'] for r in rows), [r['cm'] for r in rows if r['cm']]
        wrong_tag = sum(r['wrong_tag'] for r in rows)
        good_enough &= good >= .9 * len(rows) and not wrong_tag
        print(f"{name:22} {good:3}/{len(rows):<3} {sum(r['unloads'] for r in rows):7} {wrong_tag:14} "
              f"{f'{min(cms):.0f}-{max(cms):.0f}' if cms else '-':>12} {np.median([r['seconds'] for r in rows]):10.0f}")
    for r in results:
        if r['wrong']:
            print(f"  FOUT {r['name']} nr {r['seed']}, doel {r['goal']}: {r['wrong']}")
            if options.show:
                print('    ' + r['text'].replace('\n', '\n    '))
    print('GESLAAGD' if good_enough else 'NIET GESLAAGD', '(eis: minstens 90% goed per scenario, 0 keer bij de verkeerde tag gelost)')
    return 0 if good_enough else 1


if __name__ == '__main__':
    sys.exit(main())
