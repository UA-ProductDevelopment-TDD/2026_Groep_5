"""Turning towards a brick: the step, the middle zone and the number of tries in the team's parameters.py, for the Python
scripts tab's "Draaien" block.

The sliders change `Live`; zoeken/draai_naar_blokje.py asks for it (robot.draai_instellingen()). Opslaan writes these lines
of parameters.py.
"""
import ast
import os
import threading
from pathlib import Path

PARAMETERS = Path(__file__).resolve().parents[2] / 'robot_scripts' / 'parameters.py'
FIELDS = {'stap': 'DRAAI_STAP_S', 'marge': 'MIDDEN_MARGE', 'pogingen': 'DRAAI_MAX_POGINGEN'}
RANGES = {'stap': (0.1, 1.5), 'marge': (0.05, 0.4), 'pogingen': (1, 40)}
WHOLE = ('pogingen',)
DEFAULT = {'stap': 0.4, 'marge': 0.15, 'pogingen': 12}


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
        lines[node.lineno - 1:node.end_lineno] = [f'{FIELDS[key]} = {values[key]!r}   # tabblad Python scripts > Draaien > Opslaan{ending}'] + [''] * (node.end_lineno - node.lineno)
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
