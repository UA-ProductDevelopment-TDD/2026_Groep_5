"""Checks for the four-tab control panel and its Camera tab."""
import gzip
import json
import re
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

import camera
import engine
import server

PANEL = engine.ROOT / 'web' / 'panel'
FIRMWARE = engine.PROJECT.parent / 'camera_firmware'


def firmware_page():
    """The OV2640 settings page the CameraWebServer example serves, unpacked from camera_index.h."""
    text = (FIRMWARE / 'camera_index.h').read_text(encoding='utf-8')
    block = re.search(r'index_ov2640_html_gz\[\] = \{(.*?)\};', text, re.S).group(1)
    return gzip.decompress(bytes(int(x, 16) for x in re.findall(r'0x[0-9A-Fa-f]{2}', block))).decode('utf-8')


class CameraAddressTest(unittest.TestCase):
    # Right answers by definition of the firmware: stream on port 81 at /stream, control on port 80 (app_httpd.cpp).
    def test_every_way_of_typing_the_address(self):
        expected = {'host': '172.20.10.12', 'stream': 'http://172.20.10.12:81/stream', 'control': 'http://172.20.10.12'}
        for typed in ('172.20.10.12', ' 172.20.10.12 ', 'http://172.20.10.12:81/stream', 'http://172.20.10.12/', '172.20.10.12:81'):
            self.assertEqual(camera.addresses(typed), expected, typed)
        self.assertEqual(camera.addresses('xiao.local')['stream'], 'http://xiao.local:81/stream')

    def test_bad_addresses_say_what_to_type(self):
        for bad in ('', '   ', '1.2.3.999', 'http://a b/', '<script>', '..'):
            with self.assertRaises(ValueError, msg=bad) as caught:
                camera.addresses(bad)
            self.assertIn('address', str(caught.exception))

    def test_default_comes_from_the_team_parameters(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'parameters.py'
            path.write_text('X = 1\nCAMERA_BRON = "http://10.0.0.7:81/stream"  # comment\n', encoding='utf-8')
            self.assertEqual(camera.default_source(path), 'http://10.0.0.7:81/stream')
            path.write_text('CAMERA_BRON = 0   # webcam\n', encoding='utf-8')
            self.assertIsNone(camera.default_source(path))
            self.assertIsNone(camera.default_source(Path(folder) / 'missing.py'))
        # The real file is read without being run.
        self.assertTrue(camera.default_source().startswith('http'))


class SavedCameraSettingsTest(unittest.TestCase):
    def test_save_rewrites_only_its_line(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'parameters.py'
            path.write_text('A = 1\nCAMERA_BRON = 0   # webcam\nB = 2\n', encoding='utf-8')
            camera.save_settings({'brightness': 1, 'aec': 0}, path)
            self.assertEqual(camera.saved_settings(path), {'brightness': 1, 'aec': 0})
            camera.save_settings({'awb': 1}, path)
            text = path.read_text(encoding='utf-8')
            self.assertEqual(camera.saved_settings(path), {'awb': 1})
            self.assertEqual(text.count('CAMERA_INSTELLINGEN'), 1)
            self.assertTrue(text.startswith('A = 1\nCAMERA_BRON = 0   # webcam\nCAMERA_INSTELLINGEN'))
            self.assertTrue(text.endswith('B = 2\n'))

    def test_bad_values_are_refused(self):
        for bad in ({'nope': 1}, {'brightness': 3}, {'aec': 'x'}, {'aec_value': 1201}, {'awb': True}, [1]):
            with self.assertRaises(ValueError, msg=str(bad)):
                camera.clean(bad)

    def test_routes_and_real_parameters_file(self):
        self.assertEqual(camera.saved_settings(), camera.clean(camera.saved_settings()))
        with TestClient(server.app) as client:
            self.assertIn('settings', client.get('/api/camera/settings').json())
            self.assertEqual(client.post('/api/camera/settings', json={'settings': {'brightness': 9}}).status_code, 400)
            server.relay.camera = None
            self.assertEqual(client.post('/api/camera/control', json={'settings': {'aec': 0}}).status_code, 400)


class CameraSettingsTest(unittest.TestCase):
    def test_settings_match_the_firmware(self):
        """Every setting the tab offers is one the firmware page offers, with its range and options."""
        page = firmware_page()
        handler = (FIRMWARE / 'app_httpd.cpp').read_text(encoding='utf-8')
        settings = json.loads((PANEL / 'camera-settings.json').read_text(encoding='utf-8'))['settings']
        for setting in settings:
            name = setting['var']
            self.assertIn(f'!strcmp(variable, "{name}")', handler, name)
            tag = re.search(rf'<(input|select)[^>]*id="{name}"[^>]*>', page).group(0)
            if setting['kind'] == 'range':
                self.assertIn(f'min="{setting["min"]}"', tag, name)
                self.assertIn(f'max="{setting["max"]}"', tag, name)
            elif setting['kind'] == 'check':
                self.assertIn('type="checkbox"', tag, name)
            else:
                start = page.index(tag)
                values = re.findall(r'value="(\d+)"', page[start:page.index('</select>', start)])
                self.assertEqual([str(v) for v, _ in setting['options']], values, name)
        self.assertNotIn('led_intensity', {s['var'] for s in settings})
        # This firmware numbers CIF 8, not 6 as parameters.py's CAMERA_RESOLUTIE comment says.
        sizes = dict(next(s for s in settings if s['var'] == 'framesize')['options'])
        self.assertEqual(sizes[8], 'CIF 400×296')
        self.assertIn('CIF(400x296)</option>', page.split('value="8"', 1)[1][:40])


class PanelRoutesTest(unittest.TestCase):
    def test_panel_and_its_tabs(self):
        with TestClient(server.app) as client:
            page = client.get('/panel')
            self.assertEqual(page.status_code, 200)
            for tab in ('Robot', 'Camera', 'Simulation', 'Python scripts'):
                self.assertIn(f'>{tab}</button>', page.text)
            # The Robot and Simulation tabs reuse the existing pages rather than copies.
            for source in re.findall(r'data-src="([^"]+)"', page.text):
                self.assertEqual(client.get(source).status_code, 200, source)
            for name in ('panel.js', 'camera.js', 'panel.css', 'camera-settings.json'):
                self.assertEqual(client.get(f'/web/panel/{name}').status_code, 200, name)

    def test_camera_address_route(self):
        with TestClient(server.app) as client:
            typed = client.get('/api/camera/address', params={'text': 'http://192.168.1.50:81/stream'}).json()
            self.assertEqual(typed['stream'], 'http://192.168.1.50:81/stream')
            self.assertFalse(typed['from_parameters'])
            default = client.get('/api/camera/address').json()
            self.assertTrue(default['from_parameters'])
            self.assertEqual(default['stream'], camera.addresses(camera.default_source())['stream'])
            bad = client.get('/api/camera/address', params={'text': 'not an address'})
            self.assertEqual(bad.status_code, 400)
            self.assertIn('IP address', bad.json()['detail'])


if __name__ == '__main__':
    unittest.main()
