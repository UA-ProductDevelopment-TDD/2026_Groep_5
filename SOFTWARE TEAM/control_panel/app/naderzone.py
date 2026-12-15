"""Walking up to a brick: the steps, the wait after a movement and the time limit in the team's parameters.py, for the Python scripts tab's
"Naderen" block.

The sliders change `Live`; zoeken/naderen.py asks for it (robot.naderen_instellingen()). Opslaan writes these lines of
parameters.py.
"""
import ast
import os
import threading
from pathlib import Path

PARAMETERS = Path(__file__).resolve().parents[2] / 'robot_scripts' / 'parameters.py'
FIELDS = {'stap': 'VOORUIT_STAP_S', 'klein': 'VOORUIT_STAP_KLEIN_S', 'max': 'NADEREN_MAX_SECONDEN',
          'wacht': 'NA_BEWEGING_WACHT', 'stap_min': 'VOORUIT_STAP_MIN_S', 'draai_min': 'DRAAI_STAP_MIN_S',
          'manier': 'NADEREN_MANIER', 'stop_lijn': 'STOP_LIJN', 'vooruitkijk': 'STOP_VOORUITKIJK', 'achteruit': 'ACHTERUIT_STAP_S',
          'pogingen': 'NADER_POGINGEN', 'arm_gpp': 'ARM_GRADEN_PER_PIXEL', 'arm_max': 'ARM_DRAAI_MAX', 'arm_richting': 'ARM_DRAAI_RICHTING',
          'fijn_zone': 'FIJN_ZONE_Y', 'fijn_gpp': 'FIJN_GRADEN_PER_PIXEL', 'fijn_max': 'FIJN_MAX', 'fijn_richting': 'FIJN_RICHTING',
          'tol_x': 'DOELVAK_TOL_X', 'tol_y': 'DOELVAK_TOL_Y'}
RANGES = {'stap': (0.2, 1.5), 'klein': (0.05, 0.6), 'max': (10, 300), 'wacht': (0, 2), 'stap_min': (0.02, 0.4),
          'draai_min': (0.03, 0.4), 'stop_lijn': (0.2, 0.95),
          'vooruitkijk': (0, 5), 'achteruit': (0.05, 0.6), 'pogingen': (1, 5), 'arm_gpp': (0.1, 1), 'arm_max': (5, 45),
          'fijn_zone': (0.05, 0.5), 'fijn_gpp': (0.01, 0.5), 'fijn_max': (1, 20), 'tol_x': (2, 40), 'tol_y': (2, 40)}
CHOICES = {'manier': ('doorlopend', 'stapjes'), 'arm_richting': (1, -1), 'fijn_richting': (1, -1)}   # the two richting values have no slider: the script learns them and saves them itself
WHOLE = ('max', 'pogingen', 'arm_max', 'fijn_max', 'tol_x', 'tol_y')
DEFAULT = {'stap': 0.5, 'klein': 0.2, 'max': 150, 'wacht': 0.15, 'stap_min': 0.05, 'draai_min': 0.1, 'manier': 'doorlopend',
           'stop_lijn': 0.45, 'vooruitkijk': 2, 'achteruit': 0.2, 'pogingen': 2, 'arm_gpp': 0.4, 'arm_max': 20, 'arm_richting': 1,
           'fijn_zone': 0.25, 'fijn_gpp': 0.1, 'fijn_max': 10, 'fijn_richting': 1, 'tol_x': 10, 'tol_y': 10}


def _one(key, value):
    if key in CHOICES:
        if isinstance(value, bool) or value not in CHOICES[key]:
            raise ValueError(f'{FIELDS[key]} must be one of: {", ".join(map(str, CHOICES[key]))}.')
        return value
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


def save(values, path=PARAMETERS, only=None):
    """Rewrite only these lines of parameters.py (each must exist); the rest stays. only = a list of keys: write just those."""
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
        if only is not None and key not in only:
            continue
        lines[node.lineno - 1:node.end_lineno] = [f'{FIELDS[key]} = {values[key]!r}   # tabblad Python scripts > Naderen > Opslaan{ending}'] + [''] * (node.end_lineno - node.lineno)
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

    def save(self, only=None):
        return save(self.get(), self.path, only)
