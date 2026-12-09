"""Checks for the four-tab control panel and its Camera tab."""
import gzip
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

import camera
import engine
import kleuren
import server
import zoekzone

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


class KleurGrenzenTest(unittest.TestCase):
    SAMPLE = 'A = 1\nKLEURGRENZEN = {\n    "rood": [((0, 90, 45), (12, 255, 255)), ((165, 90, 45), (179, 255, 255))],\n    "blauw": [((100, 40, 35), (128, 255, 160))],\n}\nB = 2\n'

    def test_save_rewrites_only_its_block(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'parameters.py'
            path.write_text(self.SAMPLE, encoding='utf-8')
            self.assertEqual(kleuren.saved_limits(path)['rood'][1], [[165, 90, 45], [179, 255, 255]])
            kleuren.save_limits({'blauw': [[[90, 10, 20], [130, 200, 150]]]}, path)
            text = path.read_text(encoding='utf-8')
            self.assertEqual(kleuren.saved_limits(path), {'blauw': [[[90, 10, 20], [130, 200, 150]]]})
            self.assertTrue(text.startswith('A = 1\nKLEURGRENZEN = {') and text.endswith('B = 2\n'))
            self.assertEqual(text.count('KLEURGRENZEN'), 1)

    def test_bad_values_are_refused(self):
        good = [[[0, 0, 0], [10, 10, 10]]]
        for bad in ({}, {'paars': good}, {'rood': []}, {'rood': [[[0, 0, 0], [180, 0, 0]]]}, {'rood': [[[0, 0, 0], [0, 256, 0]]]},
                    {'rood': [[[5, 0, 0], [4, 0, 0]]]}, {'rood': [[[0, 0], [1, 1]]]}, {'rood': [[[True, 0, 0], [1, 1, 1]]]}, [1]):
            with self.assertRaises(ValueError, msg=str(bad)):
                kleuren.clean(bad)

    def test_real_parameters_file_and_routes(self):
        real = kleuren.saved_limits()
        self.assertEqual(set(real), set(kleuren.COLOURS))
        self.assertEqual(len(real['rood']), 2)
        with TestClient(server.app) as client:
            server.kleur_live = kleuren.Live()
            self.assertEqual(client.get('/api/kleur/grenzen').json()['limits'], real)
            changed = {**real, 'geel': [[[21, 121, 101], [34, 254, 254]]]}
            self.assertEqual(client.post('/api/kleur/grenzen', json={'limits': changed}).status_code, 200)
            self.assertEqual(client.get('/api/kleur/grenzen').json()['limits']['geel'], changed['geel'])
            self.assertEqual(client.post('/api/kleur/grenzen', json={'limits': {'rood': []}}).status_code, 400)
            server.kleur_live = kleuren.Live()   # the test must not leave its slider values behind

    @staticmethod
    def load_script(name='kleur_afstellen'):
        sys.path[:0] = [str(kleuren.PARAMETERS.parent), str(kleuren.PARAMETERS.parent / 'kleur')]
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location(name, kleuren.PARAMETERS.parent / 'kleur' / (name + '.py'))
            script = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(script)
            return script
        finally:
            del sys.path[:2]

    @staticmethod
    def limits():
        return {k: [(tuple(a), tuple(b)) for a, b in v] for k, v in kleuren.saved_limits().items()}

    @staticmethod
    def picture():
        """300x200, grey. With the default zones: viewing zone from y=80, line ver/dicht at y=140."""
        import numpy
        image = numpy.full((200, 300, 3), 128, numpy.uint8)
        image[150:190, 20:80] = (0, 0, 255)       # a red block close by (dicht)
        image[100:106, 200:208] = (0, 0, 255)     # a small red speck far away (ver)
        image[160:166, 200:208] = (0, 0, 255)     # the same speck close by: too small for dicht
        image[20:60, 20:80] = (0, 0, 255)         # red above the viewing zone
        return image

    def test_script_boxes_the_colours_per_zone(self):
        script, finder = self.load_script(), self.load_script('zoek_blokje')
        self.assertEqual(script.NODIG, ['robot', 'camera'])
        inst = {**zoekzone.DEFAULT, 'soepeler': 20}
        found = finder.vind_vlekken(self.picture(), self.limits(), inst)
        self.assertEqual(sorted(found), [('rood', 20, 150, 60, 40, 'dicht'), ('rood', 200, 100, 8, 6, 'ver')])
        # Only the viewing zone is searched.
        self.assertEqual(finder.zone_lijnen(200, inst), (80, 140))
        wide = finder.vind_vlekken(self.picture(), self.limits(), {**inst, 'zone': 1.0})
        self.assertIn(('rood', 20, 20, 60, 40, 'ver'), wide)   # the block that was above the viewing zone

    def test_zoek_blokje_picks_the_best_block_of_a_colour(self):
        finder = self.load_script('zoek_blokje')
        found = finder.vind_vlekken(self.picture(), self.limits(), {**zoekzone.DEFAULT, 'soepeler': 20})
        # close block wins over the far speck, on the left, size = box area / picture area
        self.assertEqual(finder.kies_blokje(found, 'rood', 200, 300), (True, 'dicht', 'links', 60 * 40 / (200 * 300)))
        self.assertEqual(finder.kies_blokje(found, 'blauw', 200, 300), (False, None, None, 0.0))
        far_only = [v for v in found if v[5] == 'ver']
        self.assertEqual(finder.kies_blokje(far_only, 'rood', 200, 300)[:3], (True, 'ver', 'rechts'))
        self.assertEqual(finder.kies_blokje([('rood', 140, 150, 20, 20, 'dicht')], 'rood', 200, 300)[2], 'midden')

    def test_lines_are_drawn_with_labels(self):
        import numpy
        finder = self.load_script('zoek_blokje')
        blank = numpy.zeros((200, 300, 3), numpy.uint8)
        plain = finder.teken_lijnen(blank.copy(), 80, 140, labels=False)
        labelled = finder.teken_lijnen(blank.copy(), 80, 140)
        self.assertTrue((plain[80] != 0).any() and (plain[140] != 0).any())       # both lines
        self.assertEqual(int((plain[60:79] != 0).sum()), 0)                          # no text without labels
        self.assertGreater(int((labelled[60:79] != 0).sum()), 0)                     # kijkzone label above the yellow line
        self.assertGreater(int((labelled[120:139] != 0).sum()), 0)                   # "ver | dicht" above the purple line

    def test_far_zone_is_looser(self):
        import numpy
        script, finder = self.load_script(), self.load_script('zoek_blokje')
        image = numpy.full((200, 300, 3), 128, numpy.uint8)
        image[100:130, 100:140] = (170, 170, 255)   # pale red: saturation 85, under the red minimum of 90
        for loosening, expected in ((0, []), (20, ['ver'])):
            found = finder.vind_vlekken(image, self.limits(), {**zoekzone.DEFAULT, 'soepeler': loosening})
            self.assertEqual([b[5] for b in found], expected, loosening)

    def test_noise_filter_can_keep_or_remove_small_blobs(self):
        script, finder = self.load_script(), self.load_script('zoek_blokje')
        for erosion, expected in ((0, 1), (3, 0)):
            found = finder.vind_vlekken(self.picture(), self.limits(), {**zoekzone.DEFAULT, 'ver_erode': erosion, 'erode': 0, 'dilateer': 0})
            self.assertEqual(len([b for b in found if b[5] == 'ver']), expected, erosion)

    def test_masks_and_drawing(self):
        script, finder = self.load_script(), self.load_script('zoek_blokje')
        image = self.picture()
        masks = {}
        found = finder.vind_vlekken(image, self.limits(), {**zoekzone.DEFAULT, 'erode': 5, 'dilateer': 0}, masks)
        self.assertEqual(set(masks), set(self.limits()))
        red = masks['rood']
        self.assertEqual((red.shape, int(red[103, 204]), int(red[170, 50]), int(red[40, 50])), ((200, 300), 255, 255, 0))
        self.assertEqual(script.maskerbeeld(masks, 80, 140, 200, 300).shape, (200, 300, 3))
        finder = self.load_script('zoek_blokje')
        drawn = finder.teken(image.copy(), found + [('rood', 150, 100, 40, 20, 'ver')])
        self.assertTrue((drawn != image).any())
        painted = int((drawn[100, 150:190] != image[100, 150:190]).any(axis=1).sum())
        self.assertTrue(0 < painted < 40, painted)   # a dashed edge: painted pieces with gaps between them


class ZoekzoneTest(unittest.TestCase):
    @staticmethod
    def sample():
        lines = [f'{name} = {default!r}   # comment' for name, _, _, _, _, default in zoekzone.FIELDS.values()]
        return 'A = 1\n' + '\n'.join(lines) + '\nB = 2\n'

    def test_save_rewrites_only_its_lines(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'parameters.py'
            path.write_text(self.sample(), encoding='utf-8')
            self.assertEqual(zoekzone.saved(path), zoekzone.DEFAULT)
            changed = {**zoekzone.DEFAULT, 'arm': -10, 'zone': 0.45, 'min_ver': 0.00025, 'masker': False, 'ver_erode': 2}
            zoekzone.save(changed, path)
            text = path.read_text(encoding='utf-8')
            self.assertEqual(zoekzone.saved(path), changed)
            self.assertTrue(text.startswith('A = 1\nZOEK_ARMHOEK = -10') and text.endswith('B = 2\n'))
            self.assertEqual(text.count('ZOEK_ARMHOEK'), 1)
            self.assertEqual(text.count('\n'), self.sample().count('\n'))
            path.write_text('A = 1\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                zoekzone.save(zoekzone.DEFAULT, path)
            self.assertEqual(zoekzone.saved(path), zoekzone.DEFAULT)

    def test_bad_values_are_refused(self):
        good = zoekzone.DEFAULT
        for bad in ({'arm': 91}, {'arm': 1.5}, {'arm': True}, {'zone': 0.05}, {'zone': 1.1}, {'scheiding': 0.0}, {'min_ver': 0},
                    {'min_dicht': 0.5}, {'soepeler': 101}, {'erode': 6}, {'ver_erode': -1}, {'masker': 1}):
            with self.assertRaises(ValueError, msg=str(bad)):
                zoekzone.clean({**good, **bad})
        for bad in ({'arm': 0}, [1], {}):
            with self.assertRaises(ValueError, msg=str(bad)):
                zoekzone.clean(bad)

    def test_real_parameters_file_and_routes(self):
        real = zoekzone.saved()
        self.assertEqual(real, zoekzone.clean(real))
        with TestClient(server.app) as client:
            server.zoek_live = zoekzone.Live()
            self.assertEqual(client.get('/api/zoek').json(), real)
            changed = {**real, 'arm': -5, 'zone': 0.3, 'scheiding': 0.4}
            answer = client.post('/api/zoek', json={'values': changed, 'move': True}).json()
            self.assertEqual({**answer, 'moved': None}, {**changed, 'moved': None})
            self.assertFalse(answer['moved'])   # no robot connected in this test
            self.assertEqual(client.get('/api/zoek').json(), changed)
            self.assertEqual(client.post('/api/zoek', json={'values': {**changed, 'arm': 500}}).status_code, 400)
            server.zoek_live = zoekzone.Live()   # the test must not leave its slider values behind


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
            for name in ('panel.js', 'camera.js', 'kleurgrenzen.js', 'zoekzone.js', 'panel.css', 'camera-settings.json'):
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
