"""Tests robot_scripts/zoeken/naar_dropzone.py in the control panel's own simulation, without a robot or camera.

The panel, the script and robot.py are the real ones. This file only plays the two missing parts:
  - the Robot tab: it takes the script's commands from the panel and plays them in the simulation;
  - the camera: it draws what the camera on the simulated arm would see of the tags, and serves it like the XIAO does.

    1. start "Start control panel.cmd" and open the tab Simulation (or http://127.0.0.1:8765) to watch.
       Do NOT press Connect in the tabs Robot or Camera meanwhile: they would take over.
    2. in the folder control_panel:  .venv\\Scripts\\python.exe dev-tools\\sim_dropzone.py rood
       (--unload = "ga naar tag N": walk there and empty the tray with the real legen();
       no colour = all four; --speed 0.8 = a robot that is 20% slower than assumed; --port = another server)

NOT REAL, so this checks the logic and the commands, not how the real robot walks or how well the real camera sees:
  - the legs play Petoi's gaits, but the robot is moved at a fixed speed (WALK, TURN). With physics on it hardly gets anywhere in this
    simulator (measured: wkArmF 0.3 cm/s, vtL 2 degrees/s), which the real robot does not do;
  - the camera is assumed to look straight ahead at P.TAG_ARMHOEK, with a 60 degree wide view and 0.15 s delay; its place is a guess.
"""
import argparse
import math
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import httpx
import numpy as np

SCRIPTS = Path(__file__).resolve().parents[2] / 'robot_scripts'
sys.path.insert(0, str(SCRIPTS))
import parameters as P

options = argparse.ArgumentParser()
options.add_argument('colours', nargs='*', default=list(P.DROPZONE_TAG))
options.add_argument('--port', type=int, default=8765)
options.add_argument('--speed', type=float, default=1.0)
options.add_argument('--unload', action='store_true', help='also turn around and empty the tray there')
options.add_argument('--start', type=float, default=0, help='direction he starts in, degrees')
options = options.parse_args()
PANEL = f'http://127.0.0.1:{options.port}'
CAMERA_HOST = f'127.0.0.{2 + options.port % 100}'   # its own loopback address, so ports 80 and 81 do not clash with anything else
WALK, TURN = 0.168 * options.speed, 27 * options.speed   # m/s and degrees/s: what the times in parameters.py assume, not measured with tags
HEIGHT = 0.085                                      # m, the body above the mat when he stands in the simulation
SCRIPT = 'zoeken/naar_dropzone.py'
FOV, DELAY = 60, 0.15
CAMERA_PLACE = np.array([0.03, 0, -0.03])   # m, in the arm's frame
MAT = (1.20, 0.80)
# Tag number -> x, y (m, middle of the mat = 0, y up) and the direction it faces (degrees), clockwise seen from above.
PLACES = {1: (-.45, .41, -90), 2: (-.15, .41, -90), 3: (.15, .41, -90), 4: (.45, .41, -90), 5: (.61, 0, 180), 6: (0, -.41, 90), 7: (-.61, 0, 0)}
SIZES = {6: (320, 240), 10: (640, 480)}

web = httpx.Client(base_url=PANEL, timeout=15)


def call(path, body=None, client=web):
    reply = client.get(path) if body is None else client.post(path, json=body)
    if reply.status_code >= 400:
        raise RuntimeError(f'{path}: {reply.text}')
    return reply.json()


def rotation(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


class Camera:
    """Draws the view from the simulated arm and serves it like the XIAO: /stream on port 81, /control on port 80."""

    def __init__(self):
        self.framesize, self.jpeg, self.new, self.tag_height = 6, None, threading.Condition(), 0.15
        family = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
        edge = round(200 * P.TAG_RAND_CM / P.TAG_GROOTTE_CM)
        self.sheets = {n: cv2.copyMakeBorder(cv2.aruco.generateImageMarker(family, n, 200), edge, edge, edge, edge, cv2.BORDER_CONSTANT, value=235) for n in PLACES}
        self.random = np.random.default_rng(1)
        for port in (80, 81):
            server = ThreadingHTTPServer((CAMERA_HOST, port), self.handler())
            server.daemon_threads = True
            threading.Thread(target=server.serve_forever, daemon=True).start()
        threading.Thread(target=self.run, daemon=True).start()

    def pose(self, state):
        """Place and axes (right, down, forward) of the camera in the world."""
        place, q = state['transforms']['arm-link']
        turn, a = rotation(q), math.radians(P.TAG_ARMHOEK)
        forward, up = turn @ [math.cos(a), 0, -math.sin(a)], turn @ [math.sin(a), 0, math.cos(a)]
        return np.array(place) + turn @ CAMERA_PLACE, np.cross(forward, up), -up, forward

    def draw(self, state):
        width, height = SIZES[self.framesize]
        place, right, down, forward = self.pose(state)
        focal, axes = width / 2 / math.tan(math.radians(FOV / 2)), np.array([right, down, forward])
        picture = np.full((height * 2, width * 2), 130, np.uint8)
        half = (P.TAG_GROOTTE_CM / 2 + P.TAG_RAND_CM) / 100
        for n, (x, y, facing) in sorted(PLACES.items(), key=lambda t: -math.dist(t[1][:2], place[:2])):
            normal = np.array([math.cos(math.radians(facing)), math.sin(math.radians(facing)), 0])
            middle = np.array([x, y, self.tag_height])
            if normal @ (place - middle) <= 0:
                continue                                        # seen from behind
            side = np.array([-normal[1], normal[0], 0])         # to the right for someone looking at the tag
            corners = [axes @ (middle + side * sx * half + np.array([0, 0, sz * half]) - place) for sx, sz in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
            if min(c[2] for c in corners) < 0.03:
                continue
            target = np.float32([(focal * c[0] / c[2] + width / 2, focal * c[1] / c[2] + height / 2) for c in corners]) * 2
            sheet = self.sheets[n]
            source = np.float32([(0, 0), (sheet.shape[1], 0), (sheet.shape[1], sheet.shape[0]), (0, sheet.shape[0])])
            cv2.warpPerspective(sheet, cv2.getPerspectiveTransform(source, target), (width * 2, height * 2), picture, flags=cv2.INTER_AREA,
                                borderMode=cv2.BORDER_TRANSPARENT)
        # The claw covers the bottom of the picture, about as in robot_scripts/fotos.
        claw = [(0.2, 1), (0.52, 0.64), (0.68, 0.64), (1, 0.9), (1, 1)]
        cv2.fillPoly(picture, [np.int32([(a * width * 2, b * height * 2) for a, b in claw])], 45)
        picture = cv2.resize(picture, (width, height), interpolation=cv2.INTER_AREA).astype(float)
        picture = cv2.GaussianBlur(picture, (3, 3), 0.7) + self.random.normal(0, 4, picture.shape)
        return cv2.imencode('.jpg', np.clip(picture, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()

    def run(self):
        client = httpx.Client(base_url=PANEL, timeout=15)
        while True:
            begin = time.time()
            try:
                jpeg = self.draw(call('/api/state', client=client))
            except Exception as error:
                print('camera:', error)
                time.sleep(1)
                continue
            time.sleep(DELAY)
            with self.new:
                self.jpeg = jpeg
                self.new.notify_all()
            time.sleep(max(0, 0.12 - (time.time() - begin)))

    def handler(camera):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_): pass

            def do_GET(self):
                if self.path.startswith('/stream'):
                    self.send_response(200)
                    self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=frame')
                    self.end_headers()
                    try:
                        while True:
                            with camera.new:
                                camera.new.wait(5)
                                jpeg = camera.jpeg
                            if jpeg:
                                self.wfile.write(b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + jpeg + b'\r\n')
                    except OSError:
                        return
                if 'var=framesize' in self.path:
                    camera.framesize = int(self.path.split('val=')[1])
                self.send_response(200)
                self.end_headers()
        return Handler


class RobotTab:
    """Takes the script's commands from the panel and plays them in the simulation."""

    def __init__(self):
        self.after, self.log = call('/api/robot/outbox')['last'], []
        self.x = self.y = self.heading = self.walk = self.turn = 0.0
        self.report(web)
        for work in (self.run, self.move):
            threading.Thread(target=work, daemon=True).start()

    def report(self, client):
        call('/api/robot/state', {'connected': True, 'transport': 'test', 'gyro': True}, client)

    def play(self, command, client):
        self.log.append(command)
        if command in (P.GYRO_AAN_CMD, P.GYRO_UIT_CMD):
            return
        if command.startswith('k'):
            self.walk = WALK if command == P.CMD_VOORUIT else 0.0
            self.turn = {P.CMD_LINKS: TURN, P.CMD_RECHTS: -TURN}.get(command, 0.0)
        # As the firmware with an arm does: kwkF plays wkArmF, and kbalance leaves the arm where it is (skill.h).
        command = {'kwkF': 'kwkArmF', 'kbalance': 'i ' + ' '.join(f'{j} 30' for j in range(8, 16))}.get(command, command)
        call('/api/skill', {'command': command.replace('#pose', 'i')}, client)

    def move(self):
        client, last = httpx.Client(base_url=PANEL, timeout=15), time.time()
        while True:
            time.sleep(0.05)
            passed, last = time.time() - last, time.time()
            if self.walk or self.turn:
                self.heading += self.turn * passed
                self.x += self.walk * passed * math.cos(math.radians(self.heading))
                self.y += self.walk * passed * math.sin(math.radians(self.heading))
                self.place(client)

    def place(self, client=web):
        call('/api/robot-transform', {'position': [self.x, self.y, HEIGHT], 'rotation': [0, 0, math.radians(self.heading - 90)]}, client)

    def put(self, x, y, heading):
        self.x, self.y, self.heading = x, y, heading
        self.place()
        time.sleep(0.5)

    def run(self):
        client, told = httpx.Client(base_url=PANEL, timeout=15), 0
        while True:
            try:
                for item in call(f'/api/robot/outbox?after={self.after}', client=client)['commands']:
                    self.play(item['command'], client)
                    self.after = item['n']
                if time.time() - told > 1:
                    self.report(client)
                    told = time.time()
            except Exception as error:
                print('robot:', error)
            time.sleep(0.04)


def where():
    """x, y (m) and heading (degrees, 0 = to the right, 90 = up) of the simulated robot. Its front is the +y side of its frame."""
    state = call('/api/state')
    place, q = state['transforms']['base-frame-link']
    front = rotation(q) @ [0, 1, 0]
    return place[0], place[1], math.degrees(math.atan2(front[1], front[0])), state


def hang_tags(height):
    """Shows the real AprilTags in the 3D view: a white sheet, a black square and a white block per run of white cells. Returns the ids."""
    family, cell, ids = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11), P.TAG_GROOTTE_CM / 800, []
    for n, (x, y, facing) in PLACES.items():
        normal = (round(math.cos(math.radians(facing))), round(math.sin(math.radians(facing))))
        side, black = (-normal[1], normal[0]), P.TAG_GROOTTE_CM / 100
        parts = [(0, 0, 0, black + 2 * P.TAG_RAND_CM / 100, black + 2 * P.TAG_RAND_CM / 100, '#ffffff'), (0, 0, 0.002, black, black, '#000000')]
        for r, row in enumerate(cv2.aruco.generateImageMarker(family, n, 8)):
            c = 0
            while c < 8:
                end = c
                while end < 8 and row[end]:
                    end += 1
                if end > c:
                    parts.append((((c + end) / 2 - 4) * cell, (3.5 - r) * cell, 0.004, (end - c) * cell, cell, '#ffffff'))
                c = max(end, c + 1)
        for k, (across, up, out, wide, high, color) in enumerate(parts):
            ids.append(f'tag-{n}-{k}')
            call('/api/objects', {'id': ids[-1], 'name': f'AprilTag {n}', 'type': 'box', 'color': color,
                                  'position': [x + side[0] * across + normal[0] * out, y + side[1] * across + normal[1] * out, height + up],
                                  'size': [wide, 0.002, high] if normal[0] == 0 else [0.002, wide, high]})
    return ids


def answer(text):
    call('/api/main/answer', {'text': text})


def main():
    call('/api/command', {'action': 'run', 'value': False})
    camera, tab = Camera(), RobotTab()
    # The tags hang a bit higher than the camera, or the claw would cover a tag that is close and straight ahead.
    call('/api/skill', {'command': 'kup'})
    time.sleep(0.6)
    call('/api/skill', {'command': f'i {P.ARM} {P.TAG_ARMHOEK}'})
    tab.put(0, 0, 90)
    camera.tag_height = float(camera.pose(where()[3])[0][2]) + P.TAG_BOVEN_CAMERA_CM / 100
    hung = hang_tags(camera.tag_height)
    call('/api/camera/connected', {'address': CAMERA_HOST})
    runs = [(colour, options.start + 100 * i) for i, colour in enumerate(options.colours)]
    good, results, line, asked, begin = 0, [], 0, None, 0
    call('/api/main/run', {'script': SCRIPT})
    try:
        while True:
            status = call(f'/api/main?after={line}')
            for item in status['lines']:
                line = item['n']
                print('   ', item['text'])
            question = status.get('question')
            if not status['running']:
                raise SystemExit('The script stopped by itself.')
            if not question or question == asked:
                asked = question
                time.sleep(0.1)
                continue
            asked, colour = question, runs[len(results)][0] if len(results) < len(runs) else None
            if question.startswith('a = '):
                if options.unload:
                    tab.put(0, -0.08, runs[0][1])
                    tab.log.clear()
                    begin = time.time()
                answer('g' if options.unload else 'c')
            elif question.startswith('Naar welke tag'):
                tab.put(0, -0.08, runs[len(results)][1])
                tab.log.clear()
                begin = time.time()
                answer(str(P.DROPZONE_TAG[colour]))
            elif options.unload and len(results) < len(runs):       # "Nog een keer?": this drive is over
                x, y, heading, _ = where()
                tx, ty, _ = PLACES[P.DROPZONE_TAG[colour]]
                back = abs((math.degrees(math.atan2(ty - y, tx - x)) - heading) % 360 - 180)   # 0 = his back is straight to the tag
                sits, walks = tab.log.count('ksit'), [i for i, c in enumerate(tab.log) if c == P.CMD_VOORUIT]
                shakes = sum(c.startswith('#pose') for c in tab.log)
                ok = sits == 1 and shakes and tab.log.index('ksit') > max(walks) and back < 40 and math.dist((x, y), (tx, ty)) < 0.6 \
                    and P.CMD_STIL in tab.log[-3:]
                results.append(f"{colour:6} start {runs[len(results)][1]:3.0f} deg: {'GOOD' if ok else 'WRONG'}  emptied {sits} time(s) ({shakes} shake commands), "
                               f"robot {math.dist((x, y), (tx, ty)) * 100:.0f} cm from tag {P.DROPZONE_TAG[colour]}, its back {back:.0f} deg off, "
                               f"{time.time() - begin:.0f} s, last commands {tab.log[-3:]}")
                good += ok
                print('  ==', results[-1])
                answer('j' if len(results) < len(runs) else 'n')
                if len(results) == len(runs):
                    break
            elif question.startswith('Welke kleur'):
                answer(colour)
            elif question.startswith('Zet hem klaar'):
                tab.put(0, -0.08, runs[len(results)][1])
                tab.log.clear()
                begin = time.time()
                answer('')
            elif question.startswith('Staat hij goed'):
                x, y, heading, state = where()
                tx, ty, _ = PLACES[P.DROPZONE_TAG[colour]]
                lens = camera.pose(state)[0]
                cm = math.dist(lens[:2], (tx, ty)) * 100
                off = (math.degrees(math.atan2(ty - y, tx - x)) - heading + 180) % 360 - 180
                nearest = min(PLACES, key=lambda n: math.dist(PLACES[n][:2], lens[:2]))
                ok = cm < 45 and abs(off) < 20 and tab.log[-1] == P.CMD_STIL
                results.append(f"{colour:6} start {runs[len(results)][1]:3.0f} deg: {'GOOD' if ok else 'WRONG'}  camera {cm:.0f} cm from tag "
                               f"{P.DROPZONE_TAG[colour]}, {off:+.0f} deg off, nearest tag {nearest}, {time.time() - begin:.0f} s, last command {tab.log[-1]}")
                good += ok
                print('  ==', results[-1])
                answer('j' if ok else 'n')
            else:                                               # another round?
                asked = None if len(results) < len(runs) else asked
                answer('j' if len(results) < len(runs) else 'n')
                if len(results) == len(runs):
                    break
            time.sleep(0.2)
    finally:
        call('/api/main/stop', {})
        call('/api/robot/state', {'connected': False})
        call('/api/camera/connected', {'address': None})
        for name in hung:
            web.delete(f'/api/objects/{name}')
        print('\n'.join(['', *results, f'{good} of {len(runs)} good. The camera is back on framesize {camera.framesize}.']))


if __name__ == '__main__':
    main()
