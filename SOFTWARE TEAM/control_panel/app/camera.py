"""Addresses of the XIAO ESP32S3 camera for the control panel's Camera tab.

The XIAO runs the Arduino CameraWebServer example (camera_firmware): the MJPEG stream is on
port 81 at /stream, while /status and /control stay on port 80 (app_httpd.cpp starts the stream server on
server_port + 1). Both answer with Access-Control-Allow-Origin: *, so the browser talks to the camera directly
and this server only works out the addresses.
"""
import ast
import ipaddress
import json
import os
import re
from pathlib import Path

# The team's scripts keep the camera address here; reading it avoids a second copy that drifts.
PARAMETERS = Path(__file__).resolve().parents[2] / 'robot_scripts' / 'parameters.py'
HOST = re.compile(r'^[A-Za-z0-9.-]+$')


def addresses(text):
    """Stream and control URLs for an IP address, a host name or any URL that names the camera."""
    text = str(text).strip()
    if not text:
        raise ValueError('Type the camera address, for example 192.168.1.50 (the Serial Monitor shows it when the XIAO starts).')
    host = text.split('://', 1)[-1].split('/', 1)[0].rsplit('@', 1)[-1].split(':', 1)[0]
    if not HOST.match(host):
        raise ValueError(f'“{text}” is not a camera address. Type an IP address such as 192.168.1.50.')
    try:
        ipaddress.ip_address(host)
    except ValueError:
        if host[0] in '.-' or host.replace('.', '').isdigit():
            raise ValueError(f'“{host}” is not a valid IP address.') from None
    return {'host': host, 'stream': f'http://{host}:81/stream', 'control': f'http://{host}'}


# The settings the panel saves in parameters.py (CAMERA_INSTELLINGEN): firmware name -> (min, max).
SAVED = {'brightness': (-2, 2), 'ae_level': (-2, 2), 'aec': (0, 1), 'aec_value': (0, 1200),
         'contrast': (-2, 2), 'saturation': (-2, 2), 'awb': (0, 1), 'framesize': (0, 15), 'quality': (4, 63)}
NAME = 'CAMERA_INSTELLINGEN'


def clean(values):
    """values as {name: int}, checked against SAVED; ValueError saying what is wrong otherwise."""
    if not isinstance(values, dict):
        raise ValueError('Camera settings must be a name/value list.')
    result = {}
    for name, value in values.items():
        if name not in SAVED:
            raise ValueError(f'Unknown camera setting "{name}". Choose from: {", ".join(SAVED)}.')
        low, high = SAVED[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != int(value) or not low <= value <= high:
            raise ValueError(f'{name} must be a whole number from {low} to {high}.')
        result[name] = int(value)
    return result


def _assignment(tree):
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == NAME for t in node.targets):
            return node
    return None


def saved_settings(path=PARAMETERS):
    """CAMERA_INSTELLINGEN from parameters.py, read without running it; {} when absent or unusable."""
    try:
        node = _assignment(ast.parse(Path(path).read_text(encoding='utf-8')))
        return clean(ast.literal_eval(node.value)) if node else {}
    except (OSError, SyntaxError, ValueError):
        return {}


def save_settings(values, path=PARAMETERS):
    """Rewrite only the CAMERA_INSTELLINGEN line of parameters.py (a new one goes after CAMERA_BRON); the rest stays."""
    values = clean(values)
    path = Path(path)
    text = path.read_bytes().decode('utf-8')
    lines = text.splitlines(keepends=True)
    ending = '\r\n' if '\r\n' in text else '\n'
    new = f'{NAME} = {json.dumps(values)}   # tabblad Camera > Opslaan{ending}'
    node = _assignment(ast.parse(text))
    if node:
        lines[node.lineno - 1:node.end_lineno] = [new]
    else:
        after = next((n.end_lineno for n in ast.parse(text).body if isinstance(n, ast.Assign)
                      and any(isinstance(t, ast.Name) and t.id == 'CAMERA_BRON' for t in n.targets)), len(lines))
        if after and not lines[after - 1].endswith('\n'):
            lines[after - 1] += ending
        lines.insert(after, new)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_bytes(''.join(lines).encode('utf-8'))
    os.replace(temporary, path)
    return values


def default_source(path=PARAMETERS):
    """CAMERA_BRON from the team's parameters.py, read without running it; None when absent or not a URL."""
    try:
        tree = ast.parse(Path(path).read_text(encoding='utf-8'))
    except (OSError, SyntaxError):
        return None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'CAMERA_BRON' for t in node.targets):
            value = node.value.value if isinstance(node.value, ast.Constant) else None
            return value if isinstance(value, str) and value.startswith('http') else None
    return None
