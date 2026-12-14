"""The own grab movement (in the team's parameters.py) for the Camera tab's sliders and grijp_afstellen.py.

Each value has a key (used by the panel and by robot.grijp_instellingen()), the name it has in parameters.py, its kind,
range and default:
  zak_voor        ZAK_EXTRA_VOOR     extra degrees of bend in the deepest frame of the dip, shoulders and knees of the front legs
  zak_achter      ZAK_EXTRA_ACHTER   the same for the back legs
  klauw_open      KLAUW_OPEN         angle the claw opens to (joint 2)
  klauw_dicht     KLAUW_DICHT        angle the claw closes to
  klauw_snelheid  KLAUW_SNELHEID     degrees per second the claw closes (slow = gentle)
  pauze_onder     PAUZE_ONDER        seconds standing still at the bottom before the claw closes
  zak_snelheid    ZAK_SNELHEID       seconds between two frames of the dip and the stand-up, 0.05-1 (the slider shows ms)
  klauw_vast_marge KLAUW_VAST_MARGE  claw staying open more than this many degrees after closing = a block is held (grijpen.py)
  grijp_pogingen  GRIJP_POGINGEN     how many times grijpen.py tries to close the claw in total before giving up
  klauwzone_links/boven/rechts/onder  KLAUWZONE_*  the rectangle (parts of the picture) where a clamped block shows; drawn on the live picture
  klauw_min_oppervlak KLAUW_MIN_OPPERVLAK  pixels of the block's colour needed inside it to count as "held"
  arm_achter / zwaai_duur / klauw_los / pauze_boven_bakje  ARM_ACHTER, ZWAAI_DUUR, KLAUW_LOS, PAUZE_BOVEN_BAKJE:
                    the swing to the tray on the back (grijpen/naar_bakje.py): arm angle; seconds one swing takes (the code works out the
                    number of steps and the time per step itself: one task-queue command per swing, soft start and stop); claw
                    opening; pause above the tray with the claw open
  naar_voor       GRIJP_NAAR_VOOR    degrees the SHOULDERS of all four legs (joints 8-11) turn the same way, after the dip and before the claw
                    closes, so the body slides forward 0.5-1 cm (a light forward lean, no walking); 0 = off, negative = the other way
  naar_voor_duur  GRIJP_NAAR_VOOR_DUUR  seconds that slide takes (it comes back the same way after the lift)
KLAUW_OPEN and KLAUW_DICHT are lines that were already in parameters.py: Opslaan rewrites their value (and comment).
GRIJP_MANIER is not a slider: it is chosen in parameters.py. The sliders change `Live`; robot.grijp_beweging() asks for it.
Opslaan writes the lines to parameters.py.
"""
import ast
import os
import threading
from pathlib import Path

PARAMETERS = Path(__file__).resolve().parents[2] / 'robot_scripts' / 'parameters.py'
# key: (name in parameters.py, kind, minimum, maximum, decimals, default)
FIELDS = {
    'zak_voor': ('ZAK_EXTRA_VOOR', int, -20, 40, 0, 0),
    'zak_achter': ('ZAK_EXTRA_ACHTER', int, -20, 40, 0, 0),
    'klauw_open': ('KLAUW_OPEN', int, 0, 90, 0, 40),
    'klauw_dicht': ('KLAUW_DICHT', int, -10, 30, 0, 0),
    'klauw_snelheid': ('KLAUW_SNELHEID', int, 5, 200, 0, 20),
    'pauze_onder': ('PAUZE_ONDER', float, 0.0, 3.0, 1, 0.5),
    'zak_snelheid': ('ZAK_SNELHEID', float, 0.05, 1.0, 3, 0.6),
    'klauw_vast_marge': ('KLAUW_VAST_MARGE', int, 1, 30, 0, 8),
    'grijp_pogingen': ('GRIJP_POGINGEN', int, 1, 5, 0, 2),
    'klauwzone_links': ('KLAUWZONE_LINKS', float, 0.0, 1.0, 2, 0.3),
    'klauwzone_boven': ('KLAUWZONE_BOVEN', float, 0.0, 1.0, 2, 0.5),
    'klauwzone_rechts': ('KLAUWZONE_RECHTS', float, 0.0, 1.0, 2, 0.7),
    'klauwzone_onder': ('KLAUWZONE_ONDER', float, 0.0, 1.0, 2, 0.95),
    'klauw_min_oppervlak': ('KLAUW_MIN_OPPERVLAK', int, 1, 20000, 0, 300),
    'arm_achter': ('ARM_ACHTER', int, 90, 180, 0, 180),
    'zwaai_duur': ('ZWAAI_DUUR', float, 0.5, 5.0, 1, 2.0),
    'klauw_los': ('KLAUW_LOS', int, 0, 90, 0, 40),
    'pauze_boven_bakje': ('PAUZE_BOVEN_BAKJE', float, 0.0, 3.0, 1, 0.6),
    'naar_voor': ('GRIJP_NAAR_VOOR', int, -20, 20, 0, 5),
    'naar_voor_duur': ('GRIJP_NAAR_VOOR_DUUR', float, 0.1, 3.0, 1, 0.5),

}
DEFAULT = {key: field[5] for key, field in FIELDS.items()}


def _one(key, value):
    name, kind, low, high, decimals, _ = FIELDS[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or (kind is int and value != int(value)) or not low <= value <= high:
        raise ValueError(f'{name} must be {"a whole number " if kind is int else ""}between {low} and {high}.')
    return int(value) if kind is int else round(float(value), decimals)


def clean(values):
    """values with every key of FIELDS, each checked against its range; ValueError saying what is wrong otherwise."""
    if not isinstance(values, dict):
        raise ValueError('Give the grab movement values as a list of names and values.')
    missing = [key for key in FIELDS if key not in values]
    if missing:
        raise ValueError(f'Missing: {", ".join(missing)}.')
    values = {key: _one(key, values[key]) for key in FIELDS}
    if values['klauwzone_links'] >= values['klauwzone_rechts'] or values['klauwzone_boven'] >= values['klauwzone_onder']:
        raise ValueError('KLAUWZONE: links moet kleiner zijn dan rechts en boven kleiner dan onder.')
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
        lines[node.lineno - 1:node.end_lineno] = [f'{FIELDS[key][0]} = {values[key]!r}   # tabblad Camera > Grijpbeweging > Opslaan{ending}'] + [''] * (node.end_lineno - node.lineno)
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
