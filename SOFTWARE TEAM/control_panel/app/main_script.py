"""The control panel's Python scripts tab: runs the team's main algorithm and links it to the robot and camera.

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
MAIN_SCRIPT = ROBOT_SCRIPTS / 'hoofdalgoritme.py'
# Sent when a script is stopped or ends, so a gait it started does not keep walking.
STOP_COMMAND = 'kbalance'
# The Robot tab polls about ten times a second; a robot tab that has not asked for longer than this is gone.
ROBOT_SEEN_S = 3.0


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

    def __init__(self, relay, path=MAIN_SCRIPT, python=sys.executable):
        self.relay, self.path, self.python = relay, Path(path), python
        self.lock = threading.Lock()
        self.process = None
        self.lines = deque(maxlen=1000)
        self.line_no = 0
        self.started = None
        self.exit_code = None

    def _log(self, text):
        with self.lock:
            self.line_no += 1
            self.lines.append({'n': self.line_no, 'text': text.rstrip('\n')[:2000]})

    def source(self):
        try:
            return self.path.read_text(encoding='utf-8')
        except OSError:
            raise ValueError(f'{self.path.name} is missing from {self.path.parent}. Get it back from git.') from None

    def running(self):
        return self.process is not None and self.process.poll() is None

    def run(self, server_url):
        with self.lock:
            if self.running():
                raise ValueError('The script is already running. Stop it first.')
        self.source()  # a clear message when the file is gone
        self.lines.clear()
        self._log(f'▶ {self.path.name} started')
        env = {**os.environ, 'PANEEL_URL': server_url, 'PYTHONIOENCODING': 'utf-8', 'PYTHONUNBUFFERED': '1'}
        self.process = subprocess.Popen([self.python, '-u', self.path.name], cwd=self.path.parent, env=env,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                        text=True, encoding='utf-8', errors='replace')
        self.started, self.exit_code = time.time(), None
        threading.Thread(target=self._read, args=(self.process,), daemon=True).start()

    def _read(self, process):
        for line in process.stdout:
            self._log(line)
        code = process.wait()
        self.exit_code = code
        self._log(f'■ {self.path.name} ended' + ('' if code == 0 else f' with exit code {code}'))
        self.relay.send(STOP_COMMAND)

    def stop(self):
        if self.running():
            self.process.terminate()
            try:
                self.process.wait(5)
            except subprocess.TimeoutExpired:
                self.process.kill()
            self._log('■ stopped from the control panel')
            self.relay.send(STOP_COMMAND)  # at once: the end of the output may come a moment later

    def status(self, after=0):
        with self.lock:
            lines = [line for line in self.lines if line['n'] > after]
        return {'file': self.path.name, 'folder': self.path.parent.name, 'running': self.running(),
                'exit_code': self.exit_code, 'lines': lines}
