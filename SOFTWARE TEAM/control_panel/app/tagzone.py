"""How wide (pixels) the AprilTag must be before the robot stops, in the team's parameters.py, for the Python scripts tab's "Tag" block.

The slider changes `Live`; zoeken/naar_dropzone.py asks for it at every picture (robot.tag_instellingen()) and reports the width it
measures (robot.tag_meting()), which `Measured` keeps for the page. Letting go of the slider writes this line of parameters.py.
"""
import ast
import os
import threading
import time
from pathlib import Path

PARAMETERS = Path(__file__).resolve().parents[2] / 'robot_scripts' / 'parameters.py'
FIELDS = {'stop_px': 'TAG_STOP_BREEDTE_PX'}
RANGES = {'stop_px': (60, 200)}   # above 200 the top of a tag that hangs 6 cm higher falls out of the picture (dev-tools/sim_tags.py --sweep)
WHOLE = ('stop_px',)
DEFAULT = {'stop_px': 160}


def _one(key, value):
    low, high = RANGES[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise ValueError(f'{FIELDS[key]} must be a number from {low:g} to {high:g}.')
    return round(value) if key in WHOLE else float(value)


def clean(values):
    """values with every key of FIELDS valid; ValueError saying what is wrong otherwise."""
    if not isinstance(values, dict) or set(values) != set(FIELDS):
        raise ValueError(f'Give exactly: {", ".join(FIELDS)}.')
    return {key: _one(key, values[key]) for key in FIELDS}


def _assignments(tree):
    names = {name: key for key, name in FIELDS.items()}
    return {names[t.id]: node for node in tree.body if isinstance(node, ast.Assign)
            for t in node.targets if isinstance(t, ast.Name) and t.id in names}


def saved(path=PARAMETERS):
    """The saved values, read from parameters.py without running it; the default for each one that is missing or unusable."""
    values = dict(DEFAULT)
    try:
        found = _assignments(ast.parse(Path(path).read_text(encoding='utf-8')))
    except (OSError, SyntaxError):
        return values
    for key, node in found.items():
        try:
            values[key] = _one(key, ast.literal_eval(node.value))
        except ValueError:
            pass
    return values


def save(values, path=PARAMETERS):
    """Rewrite only these lines of parameters.py (each must exist); the rest stays."""
    values = clean(values)
    path = Path(path)
    text = path.read_bytes().decode('utf-8')
    ending = '\r\n' if '\r\n' in text else '\n'
    found = _assignments(ast.parse(text))
    for key, name in FIELDS.items():
        if key not in found:
            raise ValueError(f'{name} staat niet in parameters.py.')
    lines = text.splitlines(keepends=True)
    for key, node in found.items():
        lines[node.lineno - 1:node.end_lineno] = [f'{FIELDS[key]} = {values[key]!r}   # tabblad Python scripts > naar_dropzone.py > schuifje{ending}'] + [''] * (node.end_lineno - node.lineno)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_bytes(''.join(lines).encode('utf-8'))
    os.replace(temporary, path)
    return values


class Live:
    """The values the sliders show now; starts from parameters.py."""

    def __init__(self, path=PARAMETERS):
        self.path, self.lock, self.values = path, threading.Lock(), None

    def get(self):
        with self.lock:
            if self.values is None:
                self.values = saved(self.path)
            return dict(self.values)

    def set(self, values):
        values = clean(values)
        with self.lock:
            self.values = values
        return dict(values)

    def save(self):
        return save(self.get(), self.path)


class Measured:
    """The last width the script measured: {doel, breedte, oud}; breedte None = tag not in view, oud = seconds ago (None = never)."""

    def __init__(self):
        self.doel, self.breedte, self.at = None, None, None

    def set(self, doel, breedte):
        for value in (doel, breedte):
            if isinstance(value, bool) or not isinstance(value, (int, float, type(None))):
                raise ValueError('doel and breedte must be numbers (breedte may be null).')
        self.doel, self.breedte, self.at = doel, breedte, time.monotonic()
        return self.get()

    def get(self):
        return {'doel': self.doel, 'breedte': self.breedte, 'oud': None if self.at is None else time.monotonic() - self.at}
