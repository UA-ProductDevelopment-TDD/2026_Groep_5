"""Gyro (balance assistance) per action: GYRO_PER_ACTIE in the team's parameters.py, for the Robot tab's "Gyro per handeling" list.

Each action is True (gyro on) or False (gyro off). robot.py switches the gyro to the right state before each action, only
when it differs from the state now. The ticks change `Live`; scripts ask for it (robot.gyro_instellingen()). Opslaan writes
the one GYRO_PER_ACTIE line of parameters.py.
"""
import ast
import os
import threading
from pathlib import Path

PARAMETERS = Path(__file__).resolve().parents[2] / 'robot_scripts' / 'parameters.py'
NAME = 'GYRO_PER_ACTIE'
ACTIONS = ('wandelen', 'draaien', 'grijpen', 'stilstaan', 'rondkijken', 'naar_bakje', 'legen')
DEFAULT = {'wandelen': False, 'draaien': False, 'grijpen': False, 'stilstaan': True, 'rondkijken': True, 'naar_bakje': True, 'legen': False}


def clean(values):
    """values with every action of ACTIONS as True or False; ValueError saying what is wrong otherwise."""
    if not isinstance(values, dict):
        raise ValueError('Give the gyro states as a list of actions and True/False.')
    missing = [a for a in ACTIONS if a not in values]
    if missing:
        raise ValueError(f'Missing: {", ".join(missing)}.')
    unknown = [a for a in values if a not in ACTIONS]
    if unknown:
        raise ValueError(f'Unknown action: {", ".join(map(str, unknown))}.')
    bad = [a for a in ACTIONS if not isinstance(values[a], bool)]
    if bad:
        raise ValueError(f'{", ".join(bad)} must be true or false.')
    return {a: values[a] for a in ACTIONS}


def _node(tree):
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == NAME for t in node.targets):
            return node
    return None


def saved(path=PARAMETERS):
    """The saved states, read from parameters.py without running it; DEFAULT where missing or unusable."""
    try:
        node = _node(ast.parse(Path(path).read_text(encoding='utf-8')))
        return clean({**DEFAULT, **ast.literal_eval(node.value)}) if node else dict(DEFAULT)
    except (OSError, SyntaxError, ValueError):
        return dict(DEFAULT)


def save(values, path=PARAMETERS):
    """Rewrite only the GYRO_PER_ACTIE line of parameters.py (it must exist); the rest stays."""
    values = clean(values)
    path = Path(path)
    text = path.read_bytes().decode('utf-8')
    ending = '\r\n' if '\r\n' in text else '\n'
    node = _node(ast.parse(text))
    if node is None:
        raise ValueError(f'{NAME} staat niet in parameters.py.')
    lines = text.splitlines(keepends=True)
    lines[node.lineno - 1:node.end_lineno] = [f'{NAME} = {values!r}   # tabblad Robot > Gyro per handeling > Opslaan{ending}'] + [''] * (node.end_lineno - node.lineno)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_bytes(''.join(lines).encode('utf-8'))
    os.replace(temporary, path)
    return values


class Live:
    """The states the list shows now; starts from parameters.py."""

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
