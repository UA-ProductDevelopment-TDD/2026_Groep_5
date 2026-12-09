"""HSV colour limits (KLEURGRENZEN in the team's parameters.py) for the Camera tab's sliders and kleur_afstellen.py.

Shape: {colour: [[[h, s, v min], [h, s, v max]], ...]}  (red has two pieces because hue wraps from 179 to 0).
The sliders change `live`; the script asks for it before every photo. Opslaan writes it to parameters.py.
"""
import ast
import copy
import json
import os
import threading
from pathlib import Path

PARAMETERS = Path(__file__).resolve().parents[2] / 'robot_scripts' / 'parameters.py'
NAME = 'KLEURGRENZEN'
COLOURS = ('groen', 'rood', 'blauw', 'geel')
LIMITS = (179, 255, 255)        # hue, saturation, value maximum


def clean(values):
    """values as {colour: [[[h,s,v],[h,s,v]], ...]} with whole numbers; ValueError saying what is wrong otherwise."""
    if not isinstance(values, dict) or not values:
        raise ValueError('Colour limits must be a list of colours with their HSV ranges.')
    result = {}
    for colour, pieces in values.items():
        if colour not in COLOURS:
            raise ValueError(f'Unknown colour "{colour}". Choose from: {", ".join(COLOURS)}.')
        if not isinstance(pieces, (list, tuple)) or not pieces:
            raise ValueError(f'{colour}: give at least one range.')
        result[colour] = []
        for piece in pieces:
            if not isinstance(piece, (list, tuple)) or len(piece) != 2:
                raise ValueError(f'{colour}: a range is a minimum (h,s,v) and a maximum (h,s,v).')
            low, high = [_triplet(colour, p) for p in piece]
            if any(a > b for a, b in zip(low, high)):
                raise ValueError(f'{colour}: every minimum must be at most its maximum.')
            result[colour].append([low, high])
    return result


def _triplet(colour, values):
    if not isinstance(values, (list, tuple)) or len(values) != 3:
        raise ValueError(f'{colour}: give h, s and v.')
    for value, top in zip(values, LIMITS):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != int(value) or not 0 <= value <= top:
            raise ValueError(f'{colour}: h must be a whole number 0-179, s and v 0-255.')
    return [int(v) for v in values]


def _assignment(tree):
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == NAME for t in node.targets):
            return node
    return None


def saved_limits(path=PARAMETERS):
    """KLEURGRENZEN from parameters.py, read without running it; {} when absent or unusable."""
    try:
        node = _assignment(ast.parse(Path(path).read_text(encoding='utf-8')))
        return clean(ast.literal_eval(node.value)) if node else {}
    except (OSError, SyntaxError, ValueError):
        return {}


def _format(values):
    lines = [f'{NAME} = {{']
    for colour, pieces in values.items():
        text = ', '.join(f'(({a[0]}, {a[1]}, {a[2]}), ({b[0]}, {b[1]}, {b[2]}))' for a, b in pieces)
        lines.append(f'    {json.dumps(colour)}: [{text}],')
    lines.append('}   # tabblad Camera > Kleurgrenzen > Opslaan')
    return lines


def save_limits(values, path=PARAMETERS):
    """Rewrite only the KLEURGRENZEN block of parameters.py; the rest stays. Needs the block to exist."""
    values = clean(values)
    path = Path(path)
    text = path.read_bytes().decode('utf-8')
    ending = '\r\n' if '\r\n' in text else '\n'
    node = _assignment(ast.parse(text))
    if node is None:
        raise ValueError(f'{NAME} staat niet in parameters.py.')
    lines = text.splitlines(keepends=True)
    lines[node.lineno - 1:node.end_lineno] = [line + ending for line in _format(values)]
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_bytes(''.join(lines).encode('utf-8'))
    os.replace(temporary, path)
    return values


class Live:
    """The limits the sliders show now; starts from parameters.py and is what kleur_afstellen.py uses."""

    def __init__(self, path=PARAMETERS):
        self.path, self.lock, self.values = path, threading.Lock(), None

    def get(self):
        with self.lock:
            if self.values is None:
                self.values = saved_limits(self.path)
            return copy.deepcopy(self.values)

    def set(self, values):
        values = clean(values)
        with self.lock:
            self.values = values
        return copy.deepcopy(values)

    def save(self):
        return save_limits(self.get(), self.path)
