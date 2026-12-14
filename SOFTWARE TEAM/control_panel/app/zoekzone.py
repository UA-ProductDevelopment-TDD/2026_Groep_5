"""Search posture, zones and noise filter (in the team's parameters.py) for the Camera tab's sliders.

Each value has a key (used by the panel and by robot.zoekinstellingen()), the name it has in parameters.py,
its kind, range and default:
  arm        ZOEK_ARMHOEK         joint 1 (arm) angle in degrees
  nader_arm  NADER_ARMHOEK        arm angle of robot.naderhouding() (lower than arm: the camera looks down at a block right in front of the claw)
  zone       KIJKZONE            part of the picture that is searched, from the bottom up
  scheiding  ZONE_SCHEIDING       dividing line between VER (top) and DICHT (bottom), as part of the zone from the top
  min_ver    MIN_OPPERVLAK_VER    smallest blob in VER, as part of the whole picture
  min_dicht  MIN_OPPERVLAK_DICHT  smallest blob in DICHT
  soepeler   VER_SOEPELER         S min and V min go this much lower in VER
  erode, dilateer  RUIS_ERODE, RUIS_DILATEER   noise filter in DICHT
  ver_erode  RUIS_VER_ERODE       noise filter in VER (erode and dilate this often)
  masker     MASKER_TOON          show the colour masks in kleur_afstellen.py
  doellijn   DOELLIJN             OLD, no longer used by robot.grijpklaar (the DOELVAK replaced it)
  doellijn_marge DOELLIJN_MARGE   OLD, no longer used
  doelvak_x, doelvak_y  DOELVAK_X, DOELVAK_Y   the centre of the DOELVAK (parts of the picture from the left / the top)
  doelvak_b, doelvak_h  DOELVAK_B, DOELVAK_H   its width and height (parts of the picture). The block is "good" when the CENTRE of the
                                   block lies inside it (robot.grijpklaar, robot.nader_blokje, grijpen.py)
The sliders change `Live`; robot.zoekhouding() and kleur_afstellen.py ask for it. Opslaan writes the lines to parameters.py.
"""
import ast
import os
import threading
from pathlib import Path

PARAMETERS = Path(__file__).resolve().parents[2] / 'robot_scripts' / 'parameters.py'
# key: (name in parameters.py, kind, minimum, maximum, decimals, default)
FIELDS = {
    'arm': ('ZOEK_ARMHOEK', int, -90, 90, 0, -25),
    'nader_arm': ('NADER_ARMHOEK', int, -90, 90, 0, -20),
    'zone': ('KIJKZONE', float, 0.1, 1.0, 2, 0.6),
    'scheiding': ('ZONE_SCHEIDING', float, 0.05, 0.95, 2, 0.5),
    'min_ver': ('MIN_OPPERVLAK_VER', float, 0.00005, 0.01, 5, 0.0004),
    'min_dicht': ('MIN_OPPERVLAK_DICHT', float, 0.00005, 0.01, 5, 0.002),
    'soepeler': ('VER_SOEPELER', int, 0, 100, 0, 20),
    'erode': ('RUIS_ERODE', int, 0, 5, 0, 1),
    'dilateer': ('RUIS_DILATEER', int, 0, 5, 0, 1),
    'ver_erode': ('RUIS_VER_ERODE', int, 0, 5, 0, 0),
    'masker': ('MASKER_TOON', bool, 0, 1, 0, True),
    'doellijn': ('DOELLIJN', float, 0.05, 0.99, 2, 0.8),
    'doellijn_marge': ('DOELLIJN_MARGE', float, 0.0, 0.2, 2, 0.03),
    'doelvak_x': ('DOELVAK_X', float, 0.0, 1.0, 2, 0.5),
    'doelvak_y': ('DOELVAK_Y', float, 0.0, 1.0, 2, 0.66),
    'doelvak_b': ('DOELVAK_B', float, 0.02, 1.0, 2, 0.3),
    'doelvak_h': ('DOELVAK_H', float, 0.02, 1.0, 2, 0.12),
}
DEFAULT = {key: field[5] for key, field in FIELDS.items()}


def _one(key, value):
    name, kind, low, high, decimals, _ = FIELDS[key]
    if kind is bool:
        if not isinstance(value, bool):
            raise ValueError(f'{name} must be true or false.')
        return value
    if isinstance(value, bool) or not isinstance(value, (int, float)) or (kind is int and value != int(value)) or not low <= value <= high:
        raise ValueError(f'{name} must be {"a whole number " if kind is int else ""}between {low} and {high}.')
    return int(value) if kind is int else round(float(value), decimals)


def clean(values):
    """values with every key of FIELDS, each checked against its range; ValueError saying what is wrong otherwise."""
    if not isinstance(values, dict):
        raise ValueError('Give the search posture values as a list of names and values.')
    missing = [key for key in FIELDS if key not in values]
    if missing:
        raise ValueError(f'Missing: {", ".join(missing)}.')
    values = {key: _one(key, values[key]) for key in FIELDS}
    return values


def _assignments(tree):
    names = {field[0]: key for key, field in FIELDS.items()}
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in names:
                    found[names[target.id]] = node
    return found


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
    for key, field in FIELDS.items():
        if key not in found:
            raise ValueError(f'{field[0]} staat niet in parameters.py.')
    lines = text.splitlines(keepends=True)
    for key, node in found.items():
        # A line keeps its place; its old comment is replaced.
        lines[node.lineno - 1:node.end_lineno] = [f'{FIELDS[key][0]} = {values[key]!r}   # tabblad Camera > Zoekhouding en zones > Opslaan{ending}'] + [''] * (node.end_lineno - node.lineno)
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
