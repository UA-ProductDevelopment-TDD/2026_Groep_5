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

# What the tab lists: every .py in robot_scripts and its subfolders, except these.
SKIP_DIRS = {'archive', '__pycache__'}
SKIP_FILES = {'parameters.py', 'robot.py'}
NEEDS = ('robot', 'camera')                 # the values a script can list in NODIG
ROOT_GROUP = 'robot_scripts'                # group name for the scripts that sit directly in robot_scripts
BLOCKED_TEXT = {'robot': 'Eerst tabblad Robot > Connect Bittle', 'camera': 'Eerst tabblad Camera > Connect'}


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
        self.connected = False
        self.transport = None
        self.last_poll = 0.0
        self.camera = None          # {'host', 'stream', 'control'} while the Camera tab is connected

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
            return [{'n': n, 'command': c} for n, c in self.commands if n > after], self.next - 1

    def report(self, connected, transport=None):
        with self.lock:
            self.connected, self.transport, self.last_poll = bool(connected), transport, time.monotonic()

    def status(self):
        with self.lock:
            open_tab = time.monotonic() - self.last_poll < ROBOT_SEEN_S
            return {'robot_tab_open': open_tab, 'robot_connected': open_tab and self.connected,
                    'transport': self.transport if open_tab else None, 'camera': self.camera}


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

    def _log(self, text):
        with self.lock:
            self.line_no += 1
            self.lines.append({'n': self.line_no, 'text': text.rstrip('\n')[:2000]})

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
        self.lines.clear()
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
        return {'script': self.script, 'running': self.running(), 'exit_code': self.exit_code, 'lines': lines}
