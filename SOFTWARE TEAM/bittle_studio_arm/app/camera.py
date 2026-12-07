"""Addresses of the XIAO ESP32S3 camera for the control panel's Camera tab.

The XIAO runs the Arduino CameraWebServer example (bittle_opruimen/CameraWebServer): the MJPEG stream is on
port 81 at /stream, while /status and /control stay on port 80 (app_httpd.cpp starts the stream server on
server_port + 1). Both answer with Access-Control-Allow-Origin: *, so the browser talks to the camera directly
and this server only works out the addresses.
"""
import ast
import ipaddress
import re
from pathlib import Path

# The team's scripts keep the camera address here; reading it avoids a second copy that drifts.
PARAMETERS = Path(__file__).resolve().parents[2] / 'bittle_opruimen' / 'parameters.py'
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
