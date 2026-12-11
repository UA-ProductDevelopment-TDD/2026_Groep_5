"""The control panel's Python scripts tab: lists the team's scripts, runs the chosen one and links it to the robot and camera.

The robot's Bluetooth connection lives in the browser (the Robot tab, Web Bluetooth), so a script cannot reach the
robot itself: it queues commands here and the Robot tab sends them on (RobotRelay). The camera's stream belongs to the
Camera tab; the script takes single photos from the XIAO's /capture address instead (port 80), which leaves the
stream on port 81 alone. The Camera tab tells this server which camera it is connected to.
"""
import os
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

ROBOT_SCRIPTS = Path(__file__).resolve().parents[2] / 'robot_scripts'
# Sent when a script is stopped or ends, so a gait it started does not keep walking.
STOP_COMMAND = 'kbalance'
# The Robot tab polls about ten times a second; a robot tab that has not asked for longer than this is gone.
ROBOT_SEEN_S = 3.0
# While a script runs, the connections it needs (NODIG) are checked this often; a lost one stops the script.
WATCH_S = 0.5
# The biggest picture a script may show in the output.
MAX_IMAGE_BYTES = 5_000_000

# What the tab lists: every .py in robot_scripts and its subfolders, except these.
SKIP_DIRS = {'archive', '__pycache__'}
SKIP_FILES = {'parameters.py', 'robot.py'}
NEEDS = ('robot', 'camera')                 # the values a script can list in NODIG
ROOT_GROUP = 'robot_scripts'                # group name for the scripts that sit directly in robot_scripts
BLOCKED_TEXT = {'robot': 'Eerst tabblad Robot > Connect Bittle', 'camera': 'Eerst tabblad Camera > Connect'}


def _image_kind(data):
    return 'image/jpeg' if data[:2] == b'\xff\xd8' else 'image/png' if data[:8] == b'\x89PNG\r\n\x1a\n' else None


def read_script(path, root):
    """What the tab shows about one script, read from its text without running it:
    id (path below root), name, group, docstring and NODIG. A script without a usable NODIG needs both
    connections (the safe side) and gets a warning."""
    import ast
    rel = path.relative_to(root)
    info = {'id': rel.as_posix(), 'name': path.name, 'group': rel.parent.as_posix() if rel.parent.parts else ROOT_GROUP,
            'doc': '', 'needs': list(NEEDS), 'warning': ''}
    try:
        tree = ast.parse(path.read_text(encoding='utf-8-sig'))
    except (OSError, SyntaxError, ValueError) as error:
        info['warning'] = f'Kan het script niet lezen ({error.__class__.__name__}).'
        return info
    info['doc'] = ast.get_docstring(tree) or ''
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'NODIG' for t in node.targets):
            try:
                value = ast.literal_eval(node.value)
            except ValueError:
                value = None
            if isinstance(value, (list, tuple)) and all(item in NEEDS for item in value):
                info['needs'] = [need for need in NEEDS if need in value]
                return info
    info['warning'] = 'NODIG ontbreekt of is ongeldig: robot en camera zijn vereist.'
    return info


def list_scripts(root=ROBOT_SCRIPTS):
    """[{group, scripts: [read_script(...)]}], the scripts directly in robot_scripts first, then folder by folder."""
    root = Path(root)
    found = []
    for path in sorted(root.rglob('*.py')):
        rel = path.relative_to(root)
        if path.name in SKIP_FILES and len(rel.parts) == 1:
            continue
        if SKIP_DIRS & set(rel.parts[:-1]):
            continue
        found.append(read_script(path, root))
    groups = {}
    for info in found:
        groups.setdefault(info['group'], []).append(info)
    order = sorted(groups, key=lambda g: (g != ROOT_GROUP, g))
    return [{'group': g, 'scripts': sorted(groups[g], key=lambda s: s['name'])} for g in order]


def find_script(script_id, root=ROBOT_SCRIPTS):
    """The listed script with this id, or ValueError. Nothing outside the list can be run."""
    for group in list_scripts(root):
        for info in group['scripts']:
            if info['id'] == script_id:
                return info
    raise ValueError(f'Onbekend script: {script_id}. Kies er een uit de lijst.')


def missing(needs, status):
    """The connections from NODIG that are not there (now), in the order of NEEDS."""
    lost = []
    if 'robot' in needs and not status['robot_connected']:
        lost.append('robot')
    if 'camera' in needs and not status['camera']:
        lost.append('camera')
    return lost


def blocked_text(needs, status):
    """'' when everything the script needs is connected, otherwise what to do first."""
    lost = [BLOCKED_TEXT[need] for need in missing(needs, status)]
    return ' en '.join(lost[:1] + [t[0].lower() + t[1:] for t in lost[1:]])


class RobotRelay:
    """Commands from a script, in order, for the Robot tab to send over its Bluetooth connection."""

    def __init__(self):
        self.lock = threading.Lock()
        self.commands = []          # [(number, command)]
        self.next = 1
        self.done = 0               # highest command number the Robot tab has written to the robot (it asks for the next ones with `after`)
        self.connected = False
        self.transport = None
        self.gyro = None            # True/False: the robot's gyro (balance assistance) is on/off now, as the Robot tab reports it
        self.last_poll = 0.0
        self.camera = None          # {'host', 'stream', 'control'} while the Camera tab is connected
        self.joints = {'n': 0, 'angles': None}   # the latest 16 servo angles the robot reported (n counts the reports)
        self.rx, self.rx_next = [], 0            # [(number, raw text)] the robot sent back, newest 300

    def report_joints(self, angles):
        if not isinstance(angles, list) or len(angles) != 16 or not all(isinstance(a, int) and not isinstance(a, bool) for a in angles):
            raise ValueError('Expected 16 whole-number servo angles.')
        with self.lock:
            self.joints = {'n': self.joints['n'] + 1, 'angles': angles}
            return self.joints

    def report_rx(self, text):
        """Raw text the Bittle sent back (the Robot tab passes on every piece), so a script can show what really came back."""
        if not isinstance(text, str):
            raise ValueError('Expected the raw text of the reply.')
        with self.lock:
            self.rx_next += 1
            self.rx.append((self.rx_next, text[:2000]))
            del self.rx[:-300]
            return {'n': self.rx_next}

    def take_rx(self, after):
        """The raw pieces after number `after`: ([{n, text}], number of the last piece)."""
        with self.lock:
            return [{'n': n, 'text': t} for n, t in self.rx if n > after], self.rx_next

    def send(self, command):
        command = str(command).strip()
        if not command or len(command) > 120 or '\n' in command:
            raise ValueError('Send one OpenCat command per call, for example kwkF or i 2 40.')
        with self.lock:
            number = self.next
            self.next += 1
            self.commands.append((number, command))
            del self.commands[:-200]   # a robot tab that never came keeps at most the latest 200
            return number

    def take(self, after):
        """Commands after the given number; the Robot tab calls this as it polls."""
        with self.lock:
            self.last_poll = time.monotonic()
            self.done = max(self.done, min(after, self.next - 1))   # the tab asks for what follows only after it wrote everything up to `after`
            return [{'n': n, 'command': c} for n, c in self.commands if n > after], self.next - 1

    def queue(self):
        """{sent, done}: number of the last command a script sent and of the last one the Robot tab has written to the robot.
        Equal = nothing is waiting any more (robot.wacht_klaar)."""
        with self.lock:
            return {'sent': self.next - 1, 'done': self.done}

    def report(self, connected, transport=None, gyro=None):
        """The Robot tab says whether it is connected and whether the robot's gyro is on now (True/False; None = unknown)."""
        with self.lock:
            self.connected, self.transport, self.last_poll = bool(connected), transport, time.monotonic()
            self.gyro = gyro if isinstance(gyro, bool) else None

    def status(self):
        with self.lock:
            open_tab = time.monotonic() - self.last_poll < ROBOT_SEEN_S
            return {'robot_tab_open': open_tab, 'robot_connected': open_tab and self.connected,
                    'transport': self.transport if open_tab else None, 'camera': self.camera,
                    'gyro': self.gyro if open_tab and self.connected else None}


class MainScript:
    """One run of the main algorithm at a time, with its output kept for the tab."""

    def __init__(self, relay, root=ROBOT_SCRIPTS, python=sys.executable):
        self.relay, self.root, self.python = relay, Path(root), python
        self.lock = threading.Lock()
        self.process = None
        self.script = None          # id of the script that runs now or ran last
        self.lines = deque(maxlen=1000)
        self.line_no = 0
        self.started = None
        self.exit_code = None
        self.images = {}            # line number -> (media type, bytes) of the pictures shown in the output
        self.question = None        # {'id', 'text', 'answer'} while a script waits for a typed answer
        self.question_id = 0
        self.live_image = None      # (media type, bytes) of the picture a script keeps replacing
        self.live_no = 0

    def _log(self, text, image=None):
        with self.lock:
            self.line_no += 1
            line = {'n': self.line_no, 'text': text.rstrip('\n')[:2000]}
            if image:
                line['image'] = f'/api/main/image/{self.line_no}'
                self.images[self.line_no] = image
            self.lines.append(line)
            for n in [n for n in self.images if n <= self.line_no - self.lines.maxlen]:
                del self.images[n]
            return self.line_no

    def add_image(self, data):
        """A picture from the running script, shown in the output. Returns its line number."""
        if not self.running():
            raise ValueError('Er draait geen script.')
        if len(data) > MAX_IMAGE_BYTES:
            raise ValueError('De afbeelding is te groot.')
        kind = _image_kind(data)
        if kind is None:
            raise ValueError('Alleen JPEG of PNG.')
        return self._log('', image=(kind, data))

    def set_live(self, data):
        """One picture that a running script keeps replacing (shown above the output, never added to it)."""
        if not self.running():
            raise ValueError('Er draait geen script.')
        kind = _image_kind(data)
        if len(data) > MAX_IMAGE_BYTES or kind is None:
            raise ValueError('Alleen JPEG of PNG, niet te groot.')
        with self.lock:
            self.live_no += 1
            self.live_image = (kind, data)
            return self.live_no

    def live(self):
        with self.lock:
            if self.live_image is None:
                raise ValueError('Er is geen live beeld.')
            return self.live_image

    def image(self, number):
        with self.lock:
            if number not in self.images:
                raise ValueError('Die afbeelding is er niet meer.')
            return self.images[number]

    def ask(self, text):
        """A running script asks the user something; the panel shows an input box until it is answered."""
        text = str(text).strip()[:500]
        if not self.running():
            raise ValueError('Er draait geen script.')
        if not text:
            raise ValueError('Stel een vraag met tekst.')
        with self.lock:
            self.question_id += 1
            self.question = {'id': self.question_id, 'text': text, 'answer': None}
            number = self.question_id
        self._log('? ' + text)
        return number

    def answer(self, text):
        with self.lock:
            if self.question is None or self.question['answer'] is not None:
                raise ValueError('Het script wacht op geen antwoord.')
            self.question['answer'] = str(text)[:500]
        self._log('→ ' + str(text)[:500])

    def answer_for(self, question_id):
        """None while not answered; the typed text when it is."""
        with self.lock:
            if self.question is None or self.question['id'] != question_id:
                raise ValueError('Die vraag bestaat niet meer.')
            return self.question['answer']

    def _no_question(self):
        with self.lock:
            self.question = None

    def running(self):
        return self.process is not None and self.process.poll() is None

    def blocked(self, script_id):
        """What must be connected first for this script ('' = nothing). ValueError for an unknown script."""
        return blocked_text(find_script(script_id, self.root)['needs'], self.relay.status())

    def run(self, server_url, script_id):
        info = find_script(script_id, self.root)
        with self.lock:
            if self.running():
                raise ValueError('Het script draait al. Stop het eerst.')
        blocked = blocked_text(info['needs'], self.relay.status())
        if blocked:
            raise ValueError(blocked + '.')
        with self.lock:
            self.lines.clear()
            self.images.clear()
            self.question = None
            self.live_image = None
        self.script = info['id']
        self._log(f'▶ {info["name"]} gestart')
        env = {**os.environ, 'PANEEL_URL': server_url, 'PYTHONIOENCODING': 'utf-8', 'PYTHONUNBUFFERED': '1',
               'PYTHONPATH': os.pathsep.join(filter(None, [str(self.root), os.environ.get('PYTHONPATH', '')]))}
        self.process = subprocess.Popen([self.python, '-u', str(self.root / info['id'])], cwd=self.root, env=env,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                        text=True, encoding='utf-8', errors='replace')
        self.started, self.exit_code = time.time(), None
        threading.Thread(target=self._read, args=(self.process, info['name']), daemon=True).start()
        threading.Thread(target=self._watch, args=(self.process, info['needs']), daemon=True).start()

    def _read(self, process, name):
        for line in process.stdout:
            self._log(line)
        code = process.wait()
        self.exit_code = code
        self._no_question()
        self._log(f'■ {name} afgelopen' + ('' if code == 0 else f' met exit code {code}'))
        self.relay.send(STOP_COMMAND)

    def _watch(self, process, needs):
        """A connection the script needs drops while it runs: stop it and send kbalance."""
        while process.poll() is None:
            time.sleep(WATCH_S)
            lost = missing(needs, self.relay.status())
            if lost and process.poll() is None:
                self.stop(f'■ verbinding met {" en ".join(lost)} weg: script gestopt')
                return

    def stop(self, reason='■ gestopt vanuit het bedieningspaneel'):
        if self.running():
            self.process.terminate()
            try:
                self.process.wait(5)
            except subprocess.TimeoutExpired:
                self.process.kill()
            self._log(reason)
            self.relay.send(STOP_COMMAND)  # at once: the end of the output may come a moment later

    def status(self, after=0):
        with self.lock:
            lines = [line for line in self.lines if line['n'] > after]
            asking = self.question['text'] if self.question and self.question['answer'] is None else None
            live = self.live_no if self.live_image is not None else 0
        return {'script': self.script, 'running': self.running(), 'exit_code': self.exit_code, 'lines': lines,
                'question': asking if self.running() else None, 'live': live}
