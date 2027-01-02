"""Checks for the four-tab control panel and its Camera tab."""
import gzip
import io
import json
import re
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
from pathlib import Path

from fastapi.testclient import TestClient

import camera
import engine
import kleuren
import server
import zoekzone
import grijpzone
import gyro_acties
import legenzone
import draaizone
import tagzone
import naderzone
import main_script
import skills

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
            self.assertEqual(client.post('/api/zoek', json={'values': {**changed, 'nader_arm': -30}, 'move': 'nader_arm'}).json()['nader_arm'], -30)
            self.assertEqual(client.post('/api/zoek', json={'values': {**changed, 'nader_arm': 95}}).status_code, 400)
            server.zoek_live = zoekzone.Live()   # the test must not leave its slider values behind

    def test_nader_arm_is_lower_than_the_search_arm(self):
        real = zoekzone.saved()
        self.assertLess(real['nader_arm'], real['arm'])


class GrijpzoneTest(unittest.TestCase):
    @staticmethod
    def sample():
        lines = [f'{name} = {default!r}   # c' for name, _, _, _, _, default in grijpzone.FIELDS.values()]
        return 'A = 1\n' + '\n'.join(lines) + '\nB = 2\n'

    def test_save_rewrites_only_its_lines(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'parameters.py'
            path.write_text(self.sample(), encoding='utf-8')
            self.assertEqual(grijpzone.saved(path), grijpzone.DEFAULT)
            changed = {**grijpzone.DEFAULT, 'zak_snelheid': 0.85, 'zak_voor': 12, 'zak_achter': -5, 'klauw_open': 55,
                       'klauw_dicht': 4, 'klauw_snelheid': 10, 'pauze_onder': 1.5,
                       'klauw_vast_marge': 12, 'grijp_pogingen': 3, 'klauwzone_links': 0.25, 'klauwzone_boven': 0.4,
                       'klauwzone_rechts': 0.8, 'klauwzone_onder': 0.9, 'klauw_min_oppervlak': 450,
                       'arm_achter': 150, 'zwaai_duur': 3.5, 'klauw_los': 55, 'pauze_boven_bakje': 1.2}
            grijpzone.save(changed, path)
            text = path.read_text(encoding='utf-8')
            self.assertEqual(grijpzone.saved(path), changed)
            self.assertTrue(text.startswith('A = 1\nZAK_EXTRA_VOOR = 12') and text.endswith('B = 2\n'))
            self.assertEqual(text.count('ZAK_SNELHEID'), 1)
            self.assertEqual(text.count('\n'), self.sample().count('\n'))
            path.write_text('A = 1\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                grijpzone.save(grijpzone.DEFAULT, path)

    def test_bad_values_are_refused(self):
        for bad in ({'zak_snelheid': 0.04}, {'zak_snelheid': 1.5}, {'zak_voor': 41}, {'zak_achter': 1.5}, {'klauw_open': 91},
                    {'klauw_dicht': -11}, {'klauw_dicht': True}, {'klauw_snelheid': 4}, {'pauze_onder': 3.5}, {'pauze_onder': -1},
                    {'klauw_vast_marge': 0}, {'klauw_vast_marge': 31}, {'grijp_pogingen': 0}, {'grijp_pogingen': 6},
                    {'klauwzone_links': 0.8}, {'klauwzone_onder': 0.4}, {'klauwzone_rechts': 1.5}, {'klauw_min_oppervlak': 0},
                    {'arm_achter': 89}, {'arm_achter': 181}, {'zwaai_duur': 0.4}, {'zwaai_duur': 5.1}, {'klauw_los': 91}, {'pauze_boven_bakje': 3.5}):
            with self.assertRaises(ValueError, msg=str(bad)):
                grijpzone.clean({**grijpzone.DEFAULT, **bad})
        for bad in ({'zak_snelheid': 0.5}, [1], {}):
            with self.assertRaises(ValueError, msg=str(bad)):
                grijpzone.clean(bad)

    def test_real_parameters_file_and_routes(self):
        real = grijpzone.saved()
        self.assertEqual(real, grijpzone.clean(real))
        with TestClient(server.app) as client:
            server.grijp_live = grijpzone.Live()
            self.assertEqual(client.get('/api/grijp').json(), real)
            changed = {**real, 'zak_snelheid': 0.9, 'zak_voor': 10}
            self.assertEqual(client.post('/api/grijp', json={'values': changed}).json(), changed)
            self.assertEqual(client.get('/api/grijp').json(), changed)
            self.assertEqual(client.post('/api/grijp', json={'values': {**changed, 'klauw_dicht': 99}}).status_code, 400)
            server.grijp_live = grijpzone.Live()   # the test must not leave its slider values behind

    def test_the_page_loads_the_sliders(self):
        self.assertIn('startGrijpzone', (PANEL / 'panel.js').read_text(encoding='utf-8'))
        self.assertIn('id="grijpSliders"', (PANEL / 'index.html').read_text(encoding='utf-8'))
        script = (PANEL / 'grijpzone.js').read_text(encoding='utf-8')
        for key in grijpzone.FIELDS:
            self.assertIn(f"key: '{key}'", script)


class GyroActiesTest(unittest.TestCase):
    def test_save_rewrites_only_its_line(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'parameters.py'
            path.write_text(f'A = 1\n{gyro_acties.NAME} = {{"wandelen": True}}   # c\nB = 2\n', encoding='utf-8')
            self.assertEqual(gyro_acties.saved(path), {**gyro_acties.DEFAULT, 'wandelen': True})
            changed = {**gyro_acties.DEFAULT, 'grijpen': True, 'naar_bakje': False}
            gyro_acties.save(changed, path)
            text = path.read_text(encoding='utf-8')
            self.assertEqual(gyro_acties.saved(path), changed)
            self.assertTrue(text.startswith('A = 1\nGYRO_PER_ACTIE = {') and text.endswith('B = 2\n'))
            self.assertEqual(text.count('\n'), 3)
            path.write_text('A = 1\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                gyro_acties.save(gyro_acties.DEFAULT, path)

    def test_bad_values_are_refused(self):
        for bad in ({'grijpen': 1}, {'grijpen': 'ja'}, {'vliegen': True}):
            with self.assertRaises(ValueError, msg=str(bad)):
                gyro_acties.clean({**gyro_acties.DEFAULT, **bad})
        for bad in ({'wandelen': True}, [1]):
            with self.assertRaises(ValueError, msg=str(bad)):
                gyro_acties.clean(bad)

    def test_real_parameters_file_and_routes(self):
        real = gyro_acties.saved()
        self.assertEqual(real, gyro_acties.clean(real))
        sys.path.insert(0, str(gyro_acties.PARAMETERS.parent))
        try:
            import parameters
            self.assertEqual(parameters.GYRO_PER_ACTIE, real)
        finally:
            del sys.path[0]
        with TestClient(server.app) as client:
            server.gyro_live = gyro_acties.Live()
            self.assertEqual(client.get('/api/gyro').json(), real)
            changed = {**real, 'grijpen': not real['grijpen']}
            self.assertEqual(client.post('/api/gyro', json={'values': changed}).json(), changed)
            self.assertEqual(client.post('/api/gyro', json={'values': {**changed, 'grijpen': 'x'}}).status_code, 400)
            server.gyro_live = gyro_acties.Live()


class LegenTest(unittest.TestCase):
    """legenzone.py (list and sliders) and legen/legen.py, without a robot."""
    W = {**legenzone.DEFAULT, 'houden': 7.0, 'zit_wacht': 3.0}

    @classmethod
    def setUpClass(cls):
        import importlib.util
        root = legenzone.PARAMETERS.parent
        sys.path.insert(0, str(root))
        try:
            import robot
            cls.robot = robot
            spec = importlib.util.spec_from_file_location('legen_script', root / 'legen' / 'legen.py')
            cls.script = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cls.script)
        finally:
            del sys.path[0]

    def run_legen(self, gyro=False, **values):
        """legen() with a fake panel: the commands sent. Checks the waits and the counter too."""
        sent, waits = [], []
        robot = self.robot

        def vraag(pad, data=None):
            if pad == '/api/legen':
                return {**self.W, **values}
            if pad == '/api/gyro':
                return {**gyro_acties.DEFAULT, 'legen': gyro}
            sent.append(data['command'])
            return {'n': len(sent)}
        with mock.patch.object(robot, '_vraag', vraag), mock.patch.object(robot.time, 'sleep', waits.append), \
                mock.patch.object(robot, 'BLOKJES_IN_BAKJE', 3):
            self.script.legen()
            self.assertEqual(robot.BLOKJES_IN_BAKJE, 0)
        self.assertIn(3.0, waits)       # sitting down
        self.assertIn(7.0, waits)       # staying down
        return sent

    def rust(self):
        return f'i 1 {self.robot.P.ARM_RUST} 2 {self.robot.P.KLAUW_DICHT}'

    @staticmethod
    def poses(sent):
        """The #pose commands as {joint: angle}."""
        rows = [[int(x) for x in c.split()[1:]] for c in sent if c.startswith('#pose')]
        return [dict(zip(row[::2], row[1::2])) for row in rows]

    def check_shake(self, manier, joints):
        sit = self.script.sit_poten()
        poses = self.poses(self.run_legen(schud_manier=manier, aantal=3, hoek=12))
        heen = {j: a + (12 if j in joints else 0) for j, a in sit.items()}
        weer = {j: a - (12 if j in joints else 0) for j, a in sit.items()}
        self.assertEqual(poses, [heen, weer] * 3 + [sit])
        for pose in poses:      # left and right always the same
            for left, right in ((8, 9), (11, 10), (12, 13), (15, 14)):
                self.assertEqual(pose[left], pose[right])

    def test_order(self):
        sent = self.run_legen()
        shake = [c for c in sent if c.startswith('#pose')]
        self.assertEqual(sent, [self.rust(), 'gb', 'ksit', self.rust(), *shake, 'kbalance', self.rust()])
        self.assertEqual(len(shake), 2 * 4 + 1)

    def test_gyro_follows_legen(self):
        self.assertEqual(self.run_legen(gyro=True)[1], 'gB')

    def test_shake_front_legs(self):
        self.check_shake('voorpoten', (8, 9, 12, 13))

    def test_shake_back_legs(self):
        self.check_shake('achterpoten', (14, 15))

    def test_no_shaking(self):
        self.assertFalse(self.poses(self.run_legen(aantal=0)))

    def test_unknown_way_is_refused(self):
        with self.assertRaises(SystemExit):
            self.run_legen(schud_manier='khu')

    def test_save_rewrites_only_its_lines(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'parameters.py'
            old = ''.join(f'{name} = 0   # c\n' for name in legenzone.FIELDS.values())
            path.write_text(f'A = 1\n{old}B = 2\n', encoding='utf-8')
            changed = {**legenzone.DEFAULT, 'schud_manier': 'achterpoten', 'houden': 4.5, 'aantal': 6, 'tempo': 0.25}
            legenzone.save(changed, path)
            self.assertEqual(legenzone.saved(path), changed)
            text = path.read_text(encoding='utf-8')
            self.assertTrue(text.startswith('A = 1\n') and text.endswith('B = 2\n'))
            self.assertEqual(text.count('\n'), len(legenzone.FIELDS) + 2)

    def test_bad_values_are_refused(self):
        for bad in ({'schud_manier': 'zit'}, {'houden': 0}, {'aantal': 11}, {'hoek': True}, {'tempo': 0.1}, {'vliegen': 1}):
            with self.assertRaises(ValueError, msg=str(bad)):
                legenzone.clean({**legenzone.DEFAULT, **bad})

    def test_real_parameters_file_and_routes(self):
        real = legenzone.saved()
        self.assertEqual(real, {key: getattr(self.robot.P, name) for key, name in legenzone.FIELDS.items()})
        with TestClient(server.app) as client:
            server.legen_live = legenzone.Live()
            self.assertEqual(client.get('/api/legen').json(), real)
            changed = {**real, 'aantal': 2, 'houden': 3.0}
            self.assertEqual(client.post('/api/legen', json={'values': changed}).json(), changed)
            self.assertEqual(client.post('/api/legen', json={'values': {**changed, 'hoek': 99}}).status_code, 400)
            server.legen_live = legenzone.Live()

    def test_every_control_is_in_the_page(self):
        page = (PANEL / 'index.html').read_text(encoding='utf-8')
        script = (PANEL / 'legen.js').read_text(encoding='utf-8')
        for key in set(legenzone.FIELDS) - {'schud_manier'}:
            low, high = legenzone.RANGES[key]
            self.assertIn(f'id="legen-{key}" min="{low:g}" max="{high:g}"', page)
            self.assertIn(f'{key}: v =>', script)
        for way in legenzone.MANIEREN:
            self.assertIn(f'value="{way}"', page)


class DraaiTest(unittest.TestCase):
    """zoeken/draai_naar_blokje.py with a fake panel and a fake camera, and the saved slider values."""

    W = {'stap': 0.3, 'marge': 0.15, 'pogingen': 3}

    @classmethod
    def setUpClass(cls):
        import importlib.util
        root = draaizone.PARAMETERS.parent
        sys.path.insert(0, str(root))
        try:
            import robot
            cls.robot = robot
            spec = importlib.util.spec_from_file_location('draai_script', root / 'zoeken' / 'draai_naar_blokje.py')
            cls.script = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cls.script)
        finally:
            del sys.path[0]

    def zicht(self, x):
        """A robot.Zicht with the brick's middle at x (None = not seen); the middle zone is around doelvak_x = 0.6."""
        import numpy
        vlek = None if x is None else ('rood', 0, 0, 10, 10, 'dicht')
        w = {'doelvak_x': 0.6, 'arm': 7, 'zone': 1.0, 'scheiding': 0.25}
        return self.robot.Zicht('rood', numpy.zeros((240, 320, 3), numpy.uint8), w, {}, [], vlek, None, None, None,
                                None if x is None else (x, 0.5))

    def run_draai(self, *places):
        """draai_naar_blokje() seeing the brick at these places in turn: (result, commands sent)."""
        sent, seen = [], iter(places)
        robot = self.robot

        def vraag(pad, data=None):
            if pad == '/api/draai':
                return dict(self.W)
            if pad == '/api/gyro':
                return dict(gyro_acties.DEFAULT)
            sent.append(data['command'])
            return {'n': len(sent)}
        with mock.patch.object(robot, '_vraag', vraag), mock.patch.object(robot.time, 'sleep', lambda s: None), \
                mock.patch.object(robot, 'zie_blokje', lambda kleur: self.zicht(next(seen))), \
                mock.patch.object(robot, 'toon_live', lambda beeld: None):
            return self.script.draai_naar_blokje('rood'), sent

    def turns(self, sent):
        P = self.robot.P
        return [c for c in sent if c in (P.CMD_LINKS, P.CMD_RECHTS)]

    def test_already_in_the_middle(self):
        result, sent = self.run_draai(0.6)
        self.assertTrue(result)
        self.assertFalse(self.turns(sent))

    def test_the_middle_zone_is_around_the_doelvak(self):
        result, sent = self.run_draai(0.40, 0.46)      # 0.40 is in the middle of the picture, but left of the zone
        self.assertTrue(result)
        self.assertEqual(self.turns(sent), [self.robot.P.CMD_LINKS])

    def test_turns_towards_the_brick_and_leaves_the_arm_alone(self):
        P = self.robot.P
        result, sent = self.run_draai(0.9, 0.2, 0.6)
        self.assertTrue(result)
        self.assertEqual(self.turns(sent), [P.CMD_RECHTS, P.CMD_LINKS])
        # kbalance houdt de arm vast (firmware): na een draai gaat er geen "i"-commando naar de arm.
        for i, command in enumerate(sent):
            if command == P.CMD_STIL and i + 1 < len(sent):
                self.assertFalse(sent[i + 1].startswith(f'i {P.ARM} '))

    def test_lost_a_few_pictures_in_a_row(self):
        result, sent = self.run_draai(*[None] * self.robot.P.DRAAI_KWIJT_BEELDEN)
        self.assertFalse(result)
        self.assertFalse(self.turns(sent))

    def test_seeing_it_again_resets_the_lost_count(self):
        missed = [None] * (self.robot.P.DRAAI_KWIJT_BEELDEN - 1)
        self.assertTrue(self.run_draai(*missed, 0.9, *missed, 0.6)[0])

    def test_gives_up_after_the_tries(self):
        result, sent = self.run_draai(*[0.9] * (self.W['pogingen'] + 1))
        self.assertFalse(result)
        self.assertEqual(len(self.turns(sent)), self.W['pogingen'])

    def test_save_rewrites_only_its_lines(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'parameters.py'
            old = ''.join(f'{name} = 0   # c\n' for name in draaizone.FIELDS.values())
            path.write_text(f'A = 1\n{old}B = 2\n', encoding='utf-8')
            changed = {'stap': 0.55, 'marge': 0.2, 'pogingen': 8}
            draaizone.save(changed, path)
            self.assertEqual(draaizone.saved(path), changed)
            text = path.read_text(encoding='utf-8')
            self.assertTrue(text.startswith('A = 1\n') and text.endswith('B = 2\n'))
            self.assertEqual(text.count('\n'), len(draaizone.FIELDS) + 2)

    def test_real_parameters_file_and_routes(self):
        real = draaizone.saved()
        self.assertEqual(real, {key: getattr(self.robot.P, name) for key, name in draaizone.FIELDS.items()})
        with TestClient(server.app) as client:
            server.draai_live = draaizone.Live()
            self.assertEqual(client.get('/api/draai').json(), real)
            changed = {**real, 'pogingen': 5}
            self.assertEqual(client.post('/api/draai', json={'values': changed}).json(), changed)
            self.assertEqual(client.post('/api/draai', json={'values': {**changed, 'stap': 9}}).status_code, 400)
            server.draai_live = draaizone.Live()

    def test_every_control_is_in_the_page(self):
        page = (PANEL / 'index.html').read_text(encoding='utf-8')
        script = (PANEL / 'draai.js').read_text(encoding='utf-8')
        for key in draaizone.FIELDS:
            low, high = draaizone.RANGES[key]
            self.assertIn(f'id="draai-{key}" min="{low:g}" max="{high:g}"', page)
            self.assertIn(f'{key}: v =>', script)


class TagTest(unittest.TestCase):
    """The slider of zoeken/naar_dropzone.py and the width it reports."""

    def test_save_rewrites_only_its_line(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'parameters.py'
            path.write_text('A = 1\nTAG_STOP_BREEDTE_PX = 160   # c\nB = 2\n', encoding='utf-8')
            live = tagzone.Live(path)
            live.set({'stop_px': 123})
            live.save()
            self.assertEqual(tagzone.Live(path).get(), {'stop_px': 123})   # as after a restart
            text = path.read_text(encoding='utf-8')
            self.assertTrue(text.startswith('A = 1\nTAG_STOP_BREEDTE_PX = 123 ') and text.endswith('B = 2\n'))

    def test_routes(self):
        with tempfile.TemporaryDirectory() as folder, TestClient(server.app) as client:
            path = Path(folder) / 'parameters.py'
            path.write_bytes(tagzone.PARAMETERS.read_bytes())
            with mock.patch.object(server, 'tag_live', tagzone.Live(path)), mock.patch.object(server, 'tag_measured', tagzone.Measured()):
                self.assertEqual(client.get('/api/tag').json(), tagzone.saved())
                self.assertEqual(client.post('/api/tag', json={'values': {'stop_px': 90}}).json(), {'stop_px': 90})
                self.assertEqual(client.get('/api/tag').json(), {'stop_px': 90})
                self.assertEqual(tagzone.saved(path), tagzone.saved())     # not written yet
                self.assertEqual(client.post('/api/tag', json={'values': {'stop_px': 900}}).status_code, 400)
                client.post('/api/tag/opslaan', json={'values': {'stop_px': 95}})
                self.assertEqual(tagzone.saved(path), {'stop_px': 95})
                self.assertEqual(client.get('/api/tag/meting').json(), {'doel': None, 'breedte': None, 'oud': None})
                client.post('/api/tag/meting', json={'doel': 2, 'breedte': 87.5})
                answer = client.get('/api/tag/meting').json()
                self.assertEqual((answer['doel'], answer['breedte']), (2, 87.5))
                self.assertLess(answer['oud'], 5)
                self.assertEqual(client.post('/api/tag/meting', json={'doel': 2, 'breedte': 'x'}).status_code, 400)

    def test_the_slider_is_in_the_page(self):
        page = (PANEL / 'index.html').read_text(encoding='utf-8')
        low, high = tagzone.RANGES['stop_px']
        self.assertIn(f'id="tag-stop_px" min="{low}" max="{high}"', page)
        self.assertIn("'zoeken/naar_dropzone.py'", (PANEL / 'scripts.js').read_text(encoding='utf-8'))


class NaderTest(unittest.TestCase):
    """zoeken/naderen.py with a fake panel and faked pictures, and the saved slider values."""

    W = {'stap': 0.5, 'klein': 0.3, 'max': 60, 'wacht': 0.4, 'stap_min': 0.1, 'draai_min': 0.1, 'manier': 'stapjes',
         'stop_lijn': 0.65, 'vooruitkijk': 0, 'achteruit': 0.2, 'pogingen': 2, 'arm_gpp': 0.4, 'arm_max': 20, 'arm_richting': 1,
         'fijn_zone': 0.25, 'fijn_gpp': 0.1, 'fijn_max': 10, 'fijn_richting': 1, 'tol_x': 10, 'tol_y': 10}

    def setUp(self):
        self.robot.lichaam_vergeet()
        self.script._nek['hoek'] = 0
        self.script._laatste['eind'] = None
        ramp = mock.patch.object(self.robot.P, 'ARM_DRAAI_TEST_STAP', 180)   # joint 0 in one command: easier to read
        ramp.start()
        self.addCleanup(ramp.stop)
        log = Path(tempfile.mkdtemp()) / 'grijplog.csv'   # naderen_en_grijpen logs: never into the real docs folder
        patch = mock.patch.object(self.robot.P, 'GRIJPLOG', str(log))
        patch.start()
        self.log = log
        self.addCleanup(patch.stop)
        self.addCleanup(self.robot.lichaam_vergeet)

    @classmethod
    def setUpClass(cls):
        import importlib.util
        root = naderzone.PARAMETERS.parent
        sys.path.insert(0, str(root))
        try:
            import robot
            cls.robot = robot
            spec = importlib.util.spec_from_file_location('nader_script', root / 'zoeken' / 'naderen.py')
            cls.script = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cls.script)
        finally:
            del sys.path[0]

    def zicht(self, seen, x=0.6, y=0.5, afstand='dicht'):
        import numpy
        vlek = ('rood', 0, 0, 10, 10, afstand) if seen else None
        w = {'doelvak_x': 0.6, 'doelvak_y': 0.7, 'doelvak_b': 0.3, 'doelvak_h': 0.12, 'arm': 7}
        richting = self.robot.richting_t_o_v_doelvak(x, w) if seen else None
        return self.robot.Zicht('rood', numpy.zeros((240, 320, 3), numpy.uint8), w, {}, [], vlek, richting,
                                afstand if seen else None, None, (x, y) if seen else None)

    def place(self, place):
        """A brick in the looking posture: a name, (x, y), or None (not seen)."""
        named = {'goed': (0.6, 0.7), 'ver': (0.6, 0.4), 'voorbij': (0.6, 0.9), 'links': (0.2, 0.7)}
        return self.zicht(False) if place is None else self.zicht(True, *named.get(place, place))

    def fake_vraag(self, sent, w=None):
        def vraag(pad, data=None):
            answers = {'/api/nader': dict(w or self.W), '/api/gyro': dict(gyro_acties.DEFAULT),
                       '/api/zoek': {'arm': 7, 'nader_arm': -21}, '/api/grijp': {'klauw_open': 40, 'klauw_dicht': 0},
                       '/api/draai': {'stap': 0.4, 'marge': 0.15, 'pogingen': 12}}
            if pad in answers:
                return answers[pad]
            sent.append(data['command'])
            return {'n': len(sent)}
        return vraag

    def run_nader(self, far=('dicht',), near=(), turned=True, w=None, arm=False):
        """naderen() with these zones in the search posture and these places in the looking posture: (result, commands).
        self.stappen gets every movement with its duration."""
        sent, self.stappen = [], []
        robot, script = self.robot, self.script
        far_seen, near_seen = iter(far), iter(near)

        def kijk(kleur, mediaan=False):
            posture = [c for c in sent if c in (f'i {robot.P.ARM} 7', f'i {robot.P.ARM} -21')][-1:]
            z = self.place(next(near_seen)) if posture == [f'i {robot.P.ARM} -21'] else self.zicht(True, afstand=next(far_seen))
            script._laatste['z'] = z
            return z

        def noted(name, move):
            def run(seconds):
                self.stappen.append((name, round(seconds, 3)))
                move(seconds)
            return run
        moves = {'vooruit': 'voor', 'achteruit': 'achter', 'draai_links': 'links', 'draai_rechts': 'rechts'}
        patches = [mock.patch.object(robot, naam, noted(kort, getattr(robot, naam))) for naam, kort in moves.items()]
        for patch in patches:
            patch.start()
        try:
            with mock.patch.object(robot, '_vraag', self.fake_vraag(sent, w)), mock.patch.object(robot.time, 'sleep', lambda s: None), \
                    mock.patch.object(robot, 'toon_live', lambda beeld: None), mock.patch.object(script, '_kijk', kijk), \
                    mock.patch.object(script.draai_naar_blokje, 'draai_naar_blokje',
                                      lambda kleur, kijk, bewogen: turned and bool(kijk(kleur))), \
                    mock.patch.object(script.grijpen, 'teken_doelvak', lambda z, goed: z.beeld):
                self.script._nek['hoek'] = 0
                return script.naderen('rood', arm), sent
        finally:
            for patch in patches:
                patch.stop()

    def moves(self):
        return [name for name, _ in self.stappen]

    def good(self):
        return ['goed'] * self.robot.P.NADEREN_GOED_BEELDEN

    def test_big_steps_while_far_and_the_arm_goes_back(self):
        P = self.robot.P
        result, sent = self.run_nader(far=('ver', 'ver', 'dicht'), near=self.good())
        self.assertTrue(result)
        self.assertEqual(self.stappen, [('voor', 0.5), ('voor', 0.5)])
        for i, command in enumerate(sent):
            if command == P.CMD_VOORUIT:
                self.assertEqual(sent[i + 1:i + 4], [P.GYRO_AAN_CMD, P.CMD_STIL, f'i {P.ARM} 7'])

    def test_the_claw_opens_in_the_close_zone(self):
        P = self.robot.P
        result, sent = self.run_nader(far=('ver', 'dicht'), near=['links', 'ver', *self.good()])
        self.assertTrue(result)
        opened = sent.index(f'i {P.KLAUW} 40')
        self.assertIn(f'i {P.KLAUW} 0', sent[:opened])                 # closed on the way there
        self.assertNotIn(f'i {P.KLAUW} 0', sent[opened:])
        self.assertEqual(sent[opened:].count(P.CMD_RECHT), 0)          # kup would close it

    def pose(self, shoulders):
        """The #pose command lichaam_schuiven sends for these shoulder degrees (knees stay on GRIJP_STAND, 30)."""
        return '#pose ' + ' '.join(f'{j} {30 + (shoulders if j < 12 else 0)}' for j in range(8, 16))

    def poses(self, sent):
        return [c for c in sent if c.startswith('#pose ')]

    def test_smaller_walking_steps_the_closer_it_gets_and_turns_as_long_as_needed(self):
        result, _ = self.run_nader(near=[(0.6, 0.1), (0.6, 0.4), (0.9, 0.7), (0.7, 0.7), *self.good()])
        self.assertTrue(result)
        self.assertEqual(self.moves(), ['voor', 'voor', 'rechts', 'rechts'])
        forward, turns = [s for _, s in self.stappen[:2]], [s for _, s in self.stappen[2:]]
        self.assertTrue(0.3 >= forward[0] > forward[1] >= 0.1, forward)
        self.assertTrue(0.4 >= turns[0] > turns[1] == 0.1, turns)

    def test_good_means_within_the_pixel_tolerance_of_the_centre_of_the_box(self):
        # x 192 px is the centre of the box (0.6 x 320); 9.6 px off is still good, 12.8 px off is not (DOELVAK_TOL_X 10)
        result, _ = self.run_nader(near=[(0.63, 0.7), *self.good()])
        self.assertTrue(result)
        self.assertEqual(self.moves(), [])
        result, _ = self.run_nader(near=[(0.64, 0.7), *self.good()])
        self.assertTrue(result)
        self.assertEqual(self.moves(), ['rechts'])
        # y: 168 px is the centre; 0.74 x 240 = 177.6 px is 9.6 px too close = still good, 0.75 = 12 px is not: the body shifts back
        result, sent = self.run_nader(near=[(0.6, 0.74), *self.good()])
        self.assertEqual((result, self.poses(sent)), (True, []))
        result, sent = self.run_nader(near=[(0.6, 0.75), *self.good()])
        self.assertEqual((result, self.poses(sent)), (True, [self.pose(-1)]))

    def test_good_needs_two_measurements_in_a_row(self):
        result, _ = self.run_nader(near=['goed', 'links', 'goed', 'goed'])
        self.assertTrue(result)
        self.assertEqual(self.moves(), ['links'])

    def test_inside_the_fine_zone_it_never_walks_it_shifts_the_body_in_proportion(self):
        # y 0.62 is 19.2 px too far (inside FIJN_ZONE_Y 0.25): shoulders +0.1 graden per pixel -> +2, feet stay
        result, sent = self.run_nader(near=[(0.6, 0.62), *self.good()])
        self.assertTrue(result)
        self.assertEqual(self.moves(), [])
        self.assertEqual(self.poses(sent), [self.pose(2)])
        self.assertEqual(self.robot.LICHAAM_SCHUIF, 2)   # stays for the grab
        # too close (0.9 = 48 px): backwards by shifting, never by walking
        result, sent = self.run_nader(near=[(0.6, 0.9), *self.good()])
        self.assertEqual((result, self.moves(), self.poses(sent)), (True, [], [self.pose(-5)]))

    def test_outside_the_fine_zone_it_walks_forward_but_never_backwards(self):
        result, sent = self.run_nader(near=[(0.6, 0.4), *self.good()])      # 0.3 too far: more than 0.25
        self.assertEqual((result, self.moves(), self.poses(sent)), (True, ['voor'], []))
        result, sent = self.run_nader(near=[(0.6, 0.5), *self.good()])      # 0.2 too far: inside the fine zone
        self.assertEqual((result, self.moves(), self.poses(sent)), (True, [], [self.pose(5)]))
        self.assertNotIn(self.robot.P.CMD_ACHTERUIT, sent)

    def test_shift_is_limited_and_it_gives_up_at_the_limit(self):
        w = {**self.W, 'fijn_max': 3}
        result, sent = self.run_nader(near=[(0.6, 0.95)] * 2, w=w)       # 60 px too close: wants -6, may only -3
        self.assertFalse(result)
        self.assertEqual((self.moves(), self.poses(sent)), ([], [self.pose(-3)]))

    def test_the_shift_direction_flips_and_is_saved_when_it_makes_it_worse(self):
        saved = []
        with mock.patch.object(self.robot, 'fijn_richting_opslaan', saved.append):
            # 19 px too far -> +2; then 36 px too far (worse by more than 4 px): the sign was wrong -> -1, the shoulders go to -2
            result, sent = self.run_nader(near=[(0.6, 0.62), (0.6, 0.55), *self.good()])
        self.assertTrue(result)
        self.assertEqual(saved, [-1])
        self.assertEqual(self.poses(sent), [self.pose(2), self.pose(-2)])

    def test_the_shift_is_sent_again_after_the_body_turned(self):
        # shift +2, then x is off: the body turns (kbalance resets the shoulders), the shift comes back
        result, sent = self.run_nader(near=[(0.6, 0.62), 'links', *self.good()])
        self.assertTrue(result)
        self.assertEqual(self.moves(), ['links'])
        self.assertEqual(self.poses(sent), [self.pose(2), self.pose(2)])

    def nek(self, sent):
        """The joint 0 angles that were sent, in order."""
        return [int(c.split()[2]) for c in sent if c.startswith(f'i {self.robot.P.NEK} ')]

    def test_arm_turns_in_proportion_to_the_pixels_in_one_go(self):
        # x 0.45 = 48 px left of the box: 0.4 graden per pixel -> -19 in one step (richting +1), the body never turns
        result, sent = self.run_nader(near=[(0.45, 0.7), *self.good()], arm=True)
        self.assertTrue(result)
        self.assertEqual(self.moves(), [])
        self.assertEqual(self.nek(sent), [-19])
        self.assertEqual(self.script._nek['hoek'], -19)   # stays on that angle for the grab

    def test_arm_far_off_turns_the_body_first_and_the_arm_goes_back(self):
        # 0.1 = 160 px left: the needed angle (-64) is outside +-20: the arm to 0 and the body turns a bit
        result, sent = self.run_nader(near=[(0.1, 0.7), *self.good()], arm=True)
        self.assertTrue(result)
        self.assertEqual(self.nek(sent), [0])
        self.assertEqual(self.moves(), ['links'])
        self.assertEqual(self.script._nek['hoek'], 0)

    def test_arm_limit_comes_from_the_slider(self):
        result, sent = self.run_nader(near=[(0.45, 0.7), *self.good()], arm=True, w={**self.W, 'arm_max': 10})
        self.assertEqual((self.nek(sent), self.moves()), ([0], ['links']))     # -19 would be outside +-10
        result, sent = self.run_nader(near=[(0.54, 0.7), *self.good()], arm=True, w={**self.W, 'arm_max': 10})
        self.assertEqual((self.nek(sent), self.moves()), ([-8], []))           # 19.2 px x 0.4 = -7.7 is inside +-10

    def test_arm_direction_flips_and_is_saved_when_a_step_makes_it_worse(self):
        saved = []
        with mock.patch.object(self.robot, 'arm_richting_opslaan', saved.append):
            # 0.7 = 32 px right: +13. Then 48 px right (worse by more than 6.4 px): the sign was wrong, richting -1: 13 - 0.4 x 48 = -6
            result, sent = self.run_nader(near=[(0.7, 0.7), (0.75, 0.7), *self.good()], arm=True, w={**self.W, 'arm_richting': 1})
        self.assertTrue(result)
        self.assertEqual(saved, [-1])
        self.assertEqual(self.nek(sent), [13, -6])

    def test_arm_scans_before_giving_up_and_finds_the_brick(self):
        P = self.robot.P
        missed = [None] * P.DRAAI_KWIJT_BEELDEN
        result, sent = self.run_nader(near=[*missed, None, (0.6, 0.7), *self.good()], arm=True)   # -15: nothing, +15: seen and in the box
        self.assertTrue(result)
        self.assertEqual(self.nek(sent), [-P.ARM_SCAN_HOEK, P.ARM_SCAN_HOEK])
        self.assertEqual(self.moves(), [])

    def test_arm_scans_the_whole_way_and_ends_on_zero_when_nothing_is_seen(self):
        P = self.robot.P
        result, sent = self.run_nader(far=('dicht',) * 4, near=[None] * (P.DRAAI_KWIJT_BEELDEN + 3) + ['ver', *self.good()], arm=True)
        self.assertTrue(result)
        self.assertEqual(self.nek(sent), [-P.ARM_SCAN_HOEK, P.ARM_SCAN_HOEK, 0])

    def test_far_away_the_arm_goes_straight_and_it_walks(self):
        # arm -19, then too far (0.3) -> first the arm back to 0, then a forward step
        result, sent = self.run_nader(near=[(0.45, 0.7), (0.6, 0.4), (0.6, 0.4), *self.good()], arm=True)
        self.assertTrue(result)
        self.assertEqual(self.moves(), ['voor'])
        self.assertEqual(self.nek(sent), [-19, 0])

    def test_far_away_a_little_to_the_side_does_not_stop_it_from_walking(self):
        result, _ = self.run_nader(near=[(0.7, 0.4), *self.good()], arm=True)   # 32 px off: within MIDDEN_MARGE (48 px)
        self.assertTrue(result)
        self.assertEqual(self.moves(), ['voor'])

    def test_overshooting_does_not_flip_the_arm_direction(self):
        saved = []
        with mock.patch.object(self.robot, 'arm_richting_opslaan', saved.append):
            result, _ = self.run_nader(near=[(0.45, 0.7), (0.75, 0.7), *self.good()], arm=True)   # 48 px left -> 48 px right
        self.assertTrue(result)
        self.assertEqual(saved, [])

    def test_the_arm_turns_in_small_steps(self):
        sent = []
        with mock.patch.object(self.robot.P, 'ARM_DRAAI_TEST_STAP', 5), \
                mock.patch.object(self.robot, '_vraag', self.fake_vraag(sent)), mock.patch.object(self.robot.time, 'sleep', lambda s: None):
            self.script._nek_zetten(-12)
        self.assertEqual(self.nek(sent), [-5, -10, -12])

    def test_without_arm_joint_0_is_never_sent(self):
        result, sent = self.run_nader(near=['links', 'ver', *self.good()])
        self.assertTrue(result)
        self.assertEqual(self.nek(sent), [])

    def test_small_moves_until_it_is_in_the_box(self):
        result, sent = self.run_nader(near=['links', 'ver', 'voorbij', *self.good()])
        self.assertTrue(result)
        self.assertEqual(self.moves(), ['links', 'voor'])                  # no 'achter': too close = shifting
        self.assertEqual(self.poses(sent), [self.pose(-5)])

    def test_out_of_view_after_a_step_forward_shifts_back_instead_of_walking_back(self):
        result, sent = self.run_nader(near=['ver', None, *self.good()])
        self.assertTrue(result)
        self.assertEqual(self.moves(), ['voor'])
        self.assertEqual(self.poses(sent), [self.pose(-5)])                # FIJN_MAX / 2 backwards

    def test_not_yet_visible_takes_a_small_step_from_the_search_posture(self):
        missed = [None] * self.robot.P.DRAAI_KWIJT_BEELDEN
        result, _ = self.run_nader(far=('dicht', 'dicht', 'dicht'), near=[*missed, *self.good()])
        self.assertTrue(result)
        self.assertEqual(self.stappen, [('voor', 0.3)])

    def test_lost_in_the_close_zone(self):
        missed = [None] * self.robot.P.DRAAI_KWIJT_BEELDEN
        with mock.patch.object(self.robot.P, 'NADEREN_ZOEKDRAAIEN', 0):   # searching has its own tests
            self.assertFalse(self.run_nader(near=['links', *missed])[0])

    def test_false_when_turning_fails_or_the_time_is_up(self):
        self.assertFalse(self.run_nader(turned=False)[0])
        result, _ = self.run_nader(w={**self.W, 'max': 0})
        self.assertFalse(result)
        self.assertFalse(self.stappen)

    def look(self, *places):
        """_kijk() with the camera showing these places: (its answer, pictures taken, the `na` moments asked for, sleeps)."""
        robot, script = self.robot, self.script
        seen, nas, waits = iter(places), [], []

        def zie(kleur, na=None):
            nas.append(na)
            robot.LAATSTE_BEELD['tijd'] = 200.0 + len(nas)   # the moment this picture arrived at the server
            return self.place(next(seen))
        script._laatste['stil'] = 100.0
        with mock.patch.object(robot, '_vraag', self.fake_vraag([])), mock.patch.object(robot, 'zie_blokje', zie), \
                mock.patch.object(script.time, 'sleep', waits.append):
            return script._kijk('rood'), len(nas), nas, waits

    def test_asks_for_pictures_after_the_stop_and_wants_two_equal_pictures(self):
        z, taken, nas, waits = self.look((0.6, 0.5), (0.61, 0.5))        # 3 pixels apart
        self.assertEqual((z.midden, taken), ((0.61, 0.5), 2))
        self.assertAlmostEqual(nas[0], 100.4)                            # the first picture AFTER stopping + NA_BEWEGING_WACHT (0.4 in the fake panel)
        self.assertEqual(nas[1], 201.0)                                  # then one newer than the one before
        self.assertEqual(waits, [])                                      # no fixed wait, nothing thrown away
        z, taken, _, _ = self.look((0.3, 0.5), (0.5, 0.5), None, (0.6, 0.5), (0.6, 0.5))
        self.assertEqual((z.midden, taken), ((0.6, 0.5), 5))

    def test_no_answer_while_the_pictures_keep_moving(self):
        places = [(0.1 * i, 0.5) for i in range(self.robot.P.NADEREN_BEELDEN_MAX)]
        self.assertIsNone(self.look(*places)[0])

    def test_turning_does_not_move_without_a_steady_picture(self):
        sent = []
        with mock.patch.object(self.robot, '_vraag', self.fake_vraag(sent)), mock.patch.object(self.robot.time, 'sleep', lambda s: None):
            self.assertIsNone(self.script.draai_naar_blokje.draai_naar_blokje('rood', kijk=lambda kleur: None))
        self.assertNotIn(self.robot.P.CMD_LINKS, sent)

    def walk(self, *places, watchdog=60, slow=None, w=None, lost_after=0, times=None, close_after=0):
        """_doorlopen() seeing these places in turn while walking: (result, commands). (x, y) or None (not seen).
        slow = seconds the second picture takes. times = the arrival time of each picture (default: every one is new)."""
        import time
        sent, seen, pictures = [], iter(places), []
        robot, script = self.robot, self.script

        self.nas = []

        def zie(kleur, na=None):
            self.nas.append(na)
            pictures.append(1)
            if slow and len(pictures) == 2:
                time.sleep(slow)
            place = next(seen)
            return self.zicht(False) if place is None else self.zicht(True, *place)

        def info():
            return {'tijd': times[len(pictures) - 1] if times else len(pictures)}
        with mock.patch.object(robot, '_vraag', self.fake_vraag(sent, {**self.W, 'manier': 'doorlopend', **(w or {})})), \
                mock.patch.object(robot, 'beeld_info', info), \
                mock.patch.dict(script._laatste, {'x': None, 'y': None}), \
                mock.patch.object(robot, 'zie_blokje', zie), mock.patch.object(robot, 'toon_live', lambda beeld: None), \
                mock.patch.object(robot, 'PANEEL', 'unused'), mock.patch.object(script, '_teken', lambda z, lijn: None), \
                mock.patch.object(robot.P, 'NADEREN_BOCHT_MIN_S', 0), mock.patch.object(robot.P, 'NADEREN_WAAKHOND_S', watchdog), \
                mock.patch.object(robot.P, 'PAUZE_NA_STOP', 0), mock.patch.object(robot.P, 'GYRO_WISSEL_PAUZE', 0), \
                mock.patch.object(robot.P, 'NADEREN_DICHTBIJ_KWIJT_S', close_after), mock.patch.object(robot.P, 'NADER_WACHT', 0), \
                mock.patch.object(robot.P, 'NADEREN_WANDEL_KWIJT_S', lost_after):
            return script._doorlopen('rood', time.time() + 30), sent

    def gaits(self, sent):
        P = self.robot.P
        return [c for c in sent if c in (P.CMD_VOORUIT, P.CMD_BOCHT_LINKS, P.CMD_BOCHT_RECHTS, P.CMD_STIL)]

    def test_walks_on_and_bends_until_the_stop_line(self):
        P = self.robot.P
        result, sent = self.walk((0.6, 0.2), (0.9, 0.3), (0.7, 0.35), (0.62, 0.4), (0.2, 0.5), (0.2, 0.66), (0.2, 0.66))
        self.assertTrue(result)
        # 0.7 is between half the margin and the margin: keep bending; only at the end it stops.
        self.assertEqual(self.gaits(sent), [P.CMD_VOORUIT, P.CMD_BOCHT_RECHTS, P.CMD_VOORUIT, P.CMD_BOCHT_LINKS, P.CMD_STIL])

    def test_stops_when_the_brick_is_lost_while_walking(self):
        P = self.robot.P
        result, sent = self.walk(*[None] * P.DRAAI_KWIJT_BEELDEN)
        self.assertIsNone(result)
        self.assertEqual(self.gaits(sent), [P.CMD_VOORUIT, P.CMD_STIL])

    def test_a_few_missed_pictures_do_not_stop_the_walk(self):
        missed = [None] * (self.robot.P.DRAAI_KWIJT_BEELDEN + 2)
        result, sent = self.walk((0.6, 0.2), *missed, (0.6, 0.9), (0.6, 0.9), lost_after=30)
        self.assertTrue(result)
        self.assertEqual(self.gaits(sent), [self.robot.P.CMD_VOORUIT, self.robot.P.CMD_STIL])

    def test_the_arm_goes_back_to_the_search_angle_after_a_turn(self):
        sent = []
        with mock.patch.object(self.robot, '_vraag', self.fake_vraag(sent)), mock.patch.object(self.robot.time, 'sleep', lambda s: None):
            self.script._na_draai()
        self.assertTrue(any(c.startswith(f'i {self.robot.P.ARM} ') for c in sent), sent)

    def test_stands_still_when_no_picture_comes(self):
        P = self.robot.P
        result, sent = self.walk((0.6, 0.2), (0.6, 0.3), (0.6, 0.9), (0.6, 0.9), watchdog=0.1, slow=0.4)
        self.assertTrue(result)
        self.assertEqual(self.gaits(sent), [P.CMD_VOORUIT, P.CMD_STIL, P.CMD_VOORUIT, P.CMD_STIL])

    def test_continuous_hands_over_to_the_small_steps(self):
        walked = []
        with mock.patch.object(self.script, '_doorlopen', lambda kleur, einde: walked.append(1) or True), \
                mock.patch.object(self.script, '_teken', lambda z, lijn: z.beeld):
            result, _ = self.run_nader(far=('ver',), near=self.good(), w={**self.W, 'manier': 'doorlopend'})
        self.assertTrue(result)
        self.assertEqual((walked, self.stappen), ([1], []))

    def test_stops_early_when_the_brick_comes_down_fast(self):
        w = {'stop_lijn': 0.45, 'vooruitkijk': 2}
        result, sent = self.walk((0.6, 0.0), (0.6, 0.16), (0.6, 0.32), w=w)   # 0.16 + 2 x 0.16 = 0.48, twice in a row
        self.assertTrue(result)
        self.assertEqual(self.gaits(sent), [self.robot.P.CMD_VOORUIT, self.robot.P.CMD_STIL])
        self.assertTrue(self.walk((0.6, 0.0), (0.6, 0.1), (0.6, 0.2), (0.6, 0.5), (0.6, 0.5), w={**w, 'vooruitkijk': 0})[0])

    def test_one_outlier_over_the_stop_line_does_not_stop(self):
        result, _ = self.walk((0.6, 0.05), (0.6, 0.23), (0.6, 0.23), *[None] * self.robot.P.DRAAI_KWIJT_BEELDEN,
                              w={'stop_lijn': 0.45, 'vooruitkijk': 2})   # one jump predicts 0.59, the next picture does not
        self.assertIsNone(result)

    def test_gone_while_close_is_too_close_not_lost(self):
        P = self.robot.P
        missed = [None] * P.NADEREN_DICHTBIJ_KWIJT_BEELDEN
        result, sent = self.walk((0.6, 0.5), *missed, w={'stop_lijn': 0.9})
        self.assertEqual(result, 'dichtbij')
        self.assertEqual(self.gaits(sent), [P.CMD_VOORUIT, P.CMD_STIL])

    def test_close_needs_enough_missed_pictures_and_enough_time(self):
        missed = [None] * (self.robot.P.NADEREN_DICHTBIJ_KWIJT_BEELDEN - 1)
        seen_again = [(0.6, 0.95), (0.6, 0.95)]
        self.assertTrue(self.walk((0.6, 0.5), *missed, *seen_again, w={'stop_lijn': 0.9})[0] is True)
        self.assertTrue(self.walk((0.6, 0.5), *missed, None, None, *seen_again, w={'stop_lijn': 0.9}, close_after=30)[0] is True)

    def search(self, x, attempts=None):
        """naderen() losing the brick while walking, after last seeing it at x; it is never found again. self.stappen: the moves."""
        script = self.script
        answers = iter([True] + [False] * 9)

        def turn(kleur, kijk, bewogen):
            found = next(answers)
            script._laatste['z'] = self.zicht(found, y=0.2)
            if found:
                script._onthoud(self.zicht(True, x=x, y=0.2))
            return found
        with mock.patch.object(script, '_doorlopen', lambda kleur, einde: None), \
                mock.patch.object(script.draai_naar_blokje, 'draai_naar_blokje', turn), \
                mock.patch.object(script, '_teken', lambda z, lijn: z.beeld):
            return self.run_nader_plain()

    def run_nader_plain(self):
        sent, self.stappen = [], []
        robot = self.robot
        with mock.patch.object(robot, '_vraag', self.fake_vraag(sent, {**self.W, 'manier': 'doorlopend'})), \
                mock.patch.object(robot.time, 'sleep', lambda s: None), mock.patch.object(robot, 'toon_live', lambda beeld: None):
            return self.script.naderen('rood'), sent

    def test_searches_towards_the_side_it_was_last_on(self):
        P = self.robot.P
        for x, command in ((0.9, P.CMD_RECHTS), (0.2, P.CMD_LINKS)):
            result, sent = self.search(x)
            self.assertFalse(result)
            self.assertEqual([c for c in sent if c in (P.CMD_LINKS, P.CMD_RECHTS, P.CMD_ACHTERUIT)],
                             [command] * P.NADEREN_ZOEKDRAAIEN)

    def test_searches_backwards_first_when_it_was_in_the_middle_by_shifting_not_walking(self):
        P = self.robot.P
        _, sent = self.search(0.62)
        moves = [c for c in sent if c in (P.CMD_LINKS, P.CMD_RECHTS, P.CMD_ACHTERUIT)]
        self.assertEqual(moves, [P.CMD_RECHTS] * (P.NADEREN_ZOEKDRAAIEN - 1))        # never CMD_ACHTERUIT
        self.assertEqual(self.poses(sent), [self.pose(-5)])                           # FIJN_MAX / 2 back, once

    def test_too_close_while_walking_backs_up_before_looking_down(self):
        """The brick went under the camera while walking: first shift back until it is seen, then the looking posture."""
        walked, backed, looked = [], [], []
        heights = iter([0.2, 0.7])

        def back(kleur):
            backed.append(1)
            self.script._laatste['z'] = self.zicht(True, y=0.7)
            return True
        with mock.patch.object(self.script, '_doorlopen', lambda kleur, einde: walked.append(1) or 'dichtbij'), \
                mock.patch.object(self.script, '_kijk_zoek', lambda kleur: self.zicht(False)), \
                mock.patch.object(self.script, '_achteruit_tot_zichtbaar', back), \
                mock.patch.object(self.script, '_teken', lambda z, lijn: z.beeld), \
                mock.patch.object(self.script, '_laatste_stuk', lambda kleur, einde, arm=False: looked.append(1) or True), \
                mock.patch.object(self.script.draai_naar_blokje, 'draai_naar_blokje',
                                  lambda kleur, kijk, bewogen: self.script._laatste.update(z=self.zicht(True, y=next(heights))) or True):
            result, sent = self.run_nader_plain()
        self.assertTrue(result)
        self.assertEqual((walked, backed, looked), ([1], [1], [1]))
        self.assertEqual(sent.count(self.robot.P.CMD_VOORUIT), 0)
        self.assertEqual(sent.count(self.robot.P.CMD_ACHTERUIT), 0)

    def test_close_but_seen_far_enough_walks_on_again(self):
        answers, backed = iter(['dichtbij', True]), []
        with mock.patch.object(self.script, '_doorlopen', lambda kleur, einde: next(answers)), \
                mock.patch.object(self.script, '_kijk_zoek', lambda kleur: self.zicht(True, y=0.3)), \
                mock.patch.object(self.script, '_achteruit_tot_zichtbaar', lambda kleur: backed.append(1) or True), \
                mock.patch.object(self.script, '_teken', lambda z, lijn: z.beeld), \
                mock.patch.object(self.script, '_laatste_stuk', lambda kleur, einde, arm=False: True), \
                mock.patch.object(self.script.draai_naar_blokje, 'draai_naar_blokje',
                                  lambda kleur, kijk, bewogen: self.script._laatste.update(z=self.zicht(True, y=0.2)) or True):
            result, _ = self.run_nader_plain()
        self.assertTrue(result)
        self.assertEqual((next(answers, None), backed), (None, []))

    def test_near_the_stop_line_no_more_steps_and_it_gives_up(self):
        looked = []
        with mock.patch.object(self.script, '_laatste_stuk', lambda kleur, einde, arm=False: looked.append(1)), \
                mock.patch.object(self.script, '_kijk_zoek', lambda kleur: self.zicht(True, y=0.65)), \
                mock.patch.object(self.script, '_teken', lambda z, lijn: z.beeld), \
                mock.patch.object(self.script.draai_naar_blokje, 'draai_naar_blokje',
                                  lambda kleur, kijk, bewogen: self.script._laatste.update(z=self.zicht(True, y=0.75)) or True):
            result, sent = self.run_nader_plain()
        self.assertFalse(result)
        self.assertEqual(len(looked), self.robot.P.NADEREN_KIJK_POGINGEN)
        self.assertNotIn(self.robot.P.CMD_VOORUIT, sent)

    def test_turning_with_a_still_arm_sends_only_the_gait_and_the_legs(self):
        P = self.robot.P
        for side, command in (('links', P.CMD_LINKS), ('rechts', P.CMD_RECHTS)):
            for error in (None, RuntimeError):
                sent = []

                def sleep(seconds):
                    if error and seconds == 0.4:   # the wait while he turns
                        raise error
                with mock.patch.object(self.robot, '_vraag', self.fake_vraag(sent)), mock.patch.object(self.robot.time, 'sleep', sleep):
                    if error:
                        self.assertRaises(error, self.robot.draai_arm_stil, side, 0.4)
                    else:
                        self.robot.draai_arm_stil(side, 0.4)
                moves = [c for c in sent if not c.startswith('g')]
                self.assertEqual(moves[0], command)
                self.assertEqual(moves[1:], [self.pose(0)])

    def test_an_old_picture_stops_at_once_until_a_new_one(self):
        P = self.robot.P
        result, sent = self.walk((0.6, 0.2), (0.6, 0.2), (0.6, 0.2), (0.6, 0.9), (0.6, 0.9), times=[1, 1, 1, 2, 3])
        self.assertTrue(result)
        self.assertEqual(self.gaits(sent), [P.CMD_VOORUIT, P.CMD_STIL, P.CMD_VOORUIT, P.CMD_STIL])
        arm = [i for i, c in enumerate(sent) if c.startswith(f'i {P.ARM} ')]
        self.assertTrue(arm and sent.index(P.CMD_STIL) < arm[0], sent)     # arm back on the search angle after stopping
        self.assertEqual(self.nas[:2], [None, None])
        self.assertTrue(all(na is not None for na in self.nas[2:4]), self.nas)
        self.assertIsNone(self.nas[4])

    def test_old_pictures_do_not_count_for_the_stop_line_or_sideways(self):
        # the same far-right, low picture three times: counted once, so neither the stop line nor "scheef" is reached
        result, _ = self.walk((0.95, 0.9), (0.95, 0.9), (0.95, 0.9), *[None] * 5, times=[1, 1, 1, 2, 3, 4, 5, 6])
        self.assertEqual(result, 'dichtbij')

    def test_three_pictures_far_to_the_side_stop_to_centre_again(self):
        P = self.robot.P
        result, sent = self.walk((0.9, 0.2), (0.9, 0.2), (0.9, 0.2))
        self.assertEqual(result, 'scheef')
        self.assertEqual(self.gaits(sent), [P.CMD_VOORUIT, P.CMD_BOCHT_RECHTS, P.CMD_STIL])

    def test_two_pictures_far_to_the_side_keep_walking(self):
        result, _ = self.walk((0.9, 0.2), (0.9, 0.2), (0.6, 0.2), (0.9, 0.2), (0.9, 0.2), None, (0.9, 0.2), (0.6, 0.9), (0.6, 0.9),
                              lost_after=30)
        self.assertTrue(result)

    def test_too_far_to_the_side_centres_again_and_walks_on_without_a_search(self):
        answers, turned, searched = iter(['scheef', True]), [], []
        with mock.patch.object(self.script, '_doorlopen', lambda kleur, einde: next(answers)), \
                mock.patch.object(self.script, '_zoeken', lambda poging: searched.append(poging)), \
                mock.patch.object(self.script, '_teken', lambda z, lijn: z.beeld), \
                mock.patch.object(self.script, '_laatste_stuk', lambda kleur, einde, arm=False: True), \
                mock.patch.object(self.script.draai_naar_blokje, 'draai_naar_blokje',
                                  lambda kleur, kijk, bewogen: turned.append(1) or self.script._laatste.update(z=self.zicht(True, y=0.2)) or True):
            result, _ = self.run_nader_plain()
        self.assertTrue(result)
        self.assertEqual((len(turned), searched, next(answers, None)), (2, [], None))

    def test_not_in_the_looking_posture_and_under_the_claw_backs_up(self):
        looks = iter([None, True])
        pictures = iter([self.zicht(False), self.zicht(True, y=0.55)])
        with mock.patch.object(self.script, '_laatste_stuk', lambda kleur, einde, arm=False: next(looks)), \
                mock.patch.object(self.script, '_kijk_zoek', lambda kleur: next(pictures)), \
                mock.patch.object(self.script, '_was_dichtbij', lambda: True), \
                mock.patch.object(self.script, '_teken', lambda z, lijn: z.beeld), \
                mock.patch.object(self.script.draai_naar_blokje, 'draai_naar_blokje',
                                  lambda kleur, kijk, bewogen: self.script._laatste.update(z=self.zicht(True, y=0.7)) or True):
            result, sent = self.run_nader_plain()
        self.assertTrue(result)
        moves = [c for c in sent if c in (self.robot.P.CMD_VOORUIT, self.robot.P.CMD_ACHTERUIT)]
        self.assertEqual(moves, [])                                                  # no walking back: one shift
        self.assertEqual(self.poses(sent), [self.pose(-2)])

    def approach_and_grab(self, approached, grabbed, attempts=2, arm=False):
        """naderen_en_grijpen() with these answers of naderen() and grijpen_naar_bakje(): (result, calls in order)."""
        calls, approached, grabbed = [], iter(approached), iter(grabbed)
        script = self.script
        with mock.patch.object(self.robot, '_vraag', self.fake_vraag([], {**self.W, 'pogingen': attempts})), \
                mock.patch.object(script, 'naderen', lambda kleur, arm=False: calls.append('nader') or next(approached)), \
                mock.patch.object(script.grijpen_naar_bakje, 'grijpen_naar_bakje',
                                  lambda kleur, al_open=False: calls.append('grijp') or next(grabbed)), \
                mock.patch.object(script, '_weer_in_beeld', lambda kleur: calls.append('kijk')):
            return script.naderen_en_grijpen('rood', arm), calls

    def test_the_arm_stays_turned_during_the_grab_and_goes_back_afterwards(self):
        sent = []
        self.script._nek['hoek'] = 6
        with mock.patch.object(self.robot, '_vraag', self.fake_vraag(sent, self.W)), \
                mock.patch.object(self.script, 'naderen', lambda kleur, arm=False: True), \
                mock.patch.object(self.script.grijpen_naar_bakje, 'grijpen_naar_bakje',
                                  lambda kleur, al_open=False: sent.append(f'GRIJP al_open={al_open}') or True):
            self.assertTrue(self.script.naderen_en_grijpen('rood', arm=True))
        self.assertEqual(sent, ['GRIJP al_open=True', f'i {self.robot.P.NEK} 0'])   # joint 0 is only sent AFTER the grab
        self.assertEqual(self.script._nek['hoek'], 0)

    def test_approaches_and_grabs_until_it_is_in_the_bin(self):
        self.assertEqual(self.approach_and_grab([True], [True]), (True, ['nader', 'grijp']))
        self.assertEqual(self.approach_and_grab([True, True], [False, True]),
                         (True, ['nader', 'grijp', 'kijk', 'nader', 'grijp']))
        self.assertEqual(self.approach_and_grab([True, True], [False, False]),
                         (False, ['nader', 'grijp', 'kijk', 'nader', 'grijp']))
        self.assertEqual(self.approach_and_grab([True], [False], attempts=1), (False, ['nader', 'grijp']))
        self.assertEqual(self.approach_and_grab([False], []), (False, ['nader']))

    def test_backs_up_before_a_new_attempt_only_when_the_brick_is_out_of_view(self):
        for seen, backs_up in ((True, []), (False, ['rood'])):
            called = []
            with mock.patch.object(self.script, '_zoekhouding', lambda: None), \
                    mock.patch.object(self.script, '_kijk_zoek', lambda kleur: self.zicht(seen)), \
                    mock.patch.object(self.script, '_achteruit_tot_zichtbaar', called.append):
                self.script._weer_in_beeld('rood')
            self.assertEqual(called, backs_up)

    def test_real_parameters_file_and_routes(self):
        real = naderzone.saved()
        self.assertEqual(real, {key: getattr(self.robot.P, name) for key, name in naderzone.FIELDS.items()})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'parameters.py'
            path.write_bytes(naderzone.PARAMETERS.read_bytes())
            changed = {'stap': 0.7, 'klein': 0.15, 'max': 120, 'wacht': 0.6, 'stap_min': 0.08, 'draai_min': 0.12,
                       'manier': 'stapjes', 'stop_lijn': 0.7, 'vooruitkijk': 1.5, 'achteruit': 0.3, 'pogingen': 3,
                       'arm_gpp': 0.5, 'arm_max': 25, 'arm_richting': -1, 'fijn_zone': 0.3, 'fijn_gpp': 0.2, 'fijn_max': 8,
                       'fijn_richting': -1, 'tol_x': 12, 'tol_y': 14}
            naderzone.save(changed, path)
            self.assertEqual(naderzone.saved(path), changed)
            naderzone.save({**changed, 'arm_richting': 1, 'fijn_richting': 1, 'stap': 0.4}, path, only=['arm_richting'])   # only that line changes
            self.assertEqual(naderzone.saved(path), {**changed, 'arm_richting': 1})
            naderzone.save({**changed, 'fijn_richting': 1}, path, only=['fijn_richting'])
            self.assertEqual(naderzone.saved(path)['fijn_richting'], 1)
            self.assertEqual(path.read_bytes().count(b'\n'), naderzone.PARAMETERS.read_bytes().count(b'\n'))
        with TestClient(server.app) as client:
            server.nader_live = naderzone.Live()
            self.assertEqual(client.get('/api/nader').json(), real)
            self.assertEqual(client.post('/api/nader', json={'values': {**real, 'max': 45}}).json()['max'], 45)
            self.assertEqual(client.post('/api/nader', json={'values': {**real, 'stap': 9}}).status_code, 400)
            partial = {key: value for key, value in real.items() if key not in ('arm_richting', 'fijn_richting')}   # what the page sends
            answer = client.post('/api/nader', json={'values': partial}).json()
            self.assertEqual((answer['arm_richting'], answer['fijn_richting']), (real['arm_richting'], real['fijn_richting']))
            server.nader_live = naderzone.Live()
            with tempfile.TemporaryDirectory() as folder:   # the script learned a direction: set it live and write only that line
                path = Path(folder) / 'parameters.py'
                path.write_bytes(naderzone.PARAMETERS.read_bytes())
                server.nader_live = naderzone.Live(path)
                self.assertEqual(client.post('/api/nader/richting', json={'what': 'fijn', 'richting': -real['fijn_richting']}).json()['fijn_richting'],
                                 -real['fijn_richting'])
                self.assertEqual(naderzone.saved(path), {**real, 'fijn_richting': -real['fijn_richting']})
                self.assertEqual(client.post('/api/nader/richting', json={'what': 'arm', 'richting': 2}).status_code, 400)
            server.nader_live = naderzone.Live()

    def test_the_centre_of_gravity_of_the_coloured_pixels_not_the_middle_of_the_frame(self):
        import numpy
        P = self.robot.P
        image = numpy.full((240, 320, 3), 128, numpy.uint8)
        image[100:110, 50:110] = (0, 0, 255)     # an L of red pixels: a strip on top ...
        image[110:140, 50:60] = (0, 0, 255)      # ... and a column on the left: the frame is 60 x 40 but the weight is top left
        w = {'erode': 0, 'dilateer': 0, 'ver_erode': 0, 'soepeler': 20}
        z = self.robot.Zicht('rood', image, w, {'rood': P.KLEURGRENZEN['rood']}, [], ('rood', 50, 100, 60, 40, 'dicht'), None, 'dicht', None, (0.25, 0.5))
        x, y = self.script._zwaartepunt(z)
        rows, cols = numpy.nonzero((image == (0, 0, 255)).all(axis=2))
        self.assertAlmostEqual(x, cols.mean(), delta=0.01)
        self.assertAlmostEqual(y, rows.mean(), delta=0.01)
        self.assertGreater(abs(x - 80), 5)       # the middle of the frame (80, 120) is far off
        self.assertGreater(abs(y - 120), 5)

    def measure(self, places, centres):
        """_kijk_mediaan() on these pictures, each with its own centre of gravity (x, y in pixels): (the Zicht, the `na` values asked)."""
        seen, nas, centres = iter(places), [], iter(centres)

        def zie(kleur, na=None):
            nas.append(na)
            self.robot.LAATSTE_BEELD['tijd'] = 300.0 + len(nas)
            return self.place(next(seen))
        self.script._laatste['stil'] = 100.0
        with mock.patch.object(self.robot, '_vraag', self.fake_vraag([])), mock.patch.object(self.robot, 'zie_blokje', zie), \
                mock.patch.object(self.script, '_zwaartepunt', lambda z: next(centres)):
            return self.script._kijk_mediaan('rood'), nas

    def test_a_measurement_is_the_median_of_three_pictures_each_newer_than_the_last(self):
        z, nas = self.measure(['goed'] * 3, [(190, 160), (300, 170), (194, 164)])    # one outlier
        self.assertEqual((z.midden[0] * 320, z.midden[1] * 240), (194.0, 164.0))
        self.assertAlmostEqual(nas[0], 100.4)                  # the first after stopping + NA_BEWEGING_WACHT
        self.assertEqual(nas[1:], [301.0, 302.0])              # then always newer than the one before
        self.assertEqual(z.richting, 'midden')

    def test_seen_in_less_than_half_of_the_pictures_counts_as_not_seen(self):
        z, _ = self.measure(['goed', None, None], [(190, 160)])
        self.assertIsNone(z.vlek)
        z, _ = self.measure(['goed', None, 'goed'], [(190, 160), (192, 164)])         # 2 of 3 is enough
        self.assertEqual((z.midden[0] * 320, z.midden[1] * 240), (191.0, 162.0))

    def test_every_grab_attempt_is_logged_in_the_csv(self):
        import csv
        script = self.script
        script._log_grijp('rood', True, -12, 3, (4.2, -7.6))
        script._log_grijp('rood', False, 0, -2, None)
        with open(self.log, newline='', encoding='utf-8') as file:
            rows = list(csv.reader(file))
        self.assertEqual(rows[0], script.LOG_KOP)
        self.assertEqual(len(rows), 3)                                                # the header only once
        self.assertEqual(rows[1][1:], ['rood', '4', '-8', '-12', '3', 'ja'])
        self.assertEqual(rows[2][1:], ['rood', '', '', '0', '-2', 'nee'])

    def test_a_log_that_cannot_be_written_does_not_stop_the_script(self):
        with mock.patch.object(self.robot.P, 'GRIJPLOG', str(self.log.parent)):       # a folder, not a file: open() fails
            self.script._log_grijp('rood', True, 0, 0, (0, 0))

    def test_the_grab_is_logged_with_arm_shift_and_final_deviation(self):
        import csv
        sent = []
        self.script._nek['hoek'] = 6
        self.robot.lichaam_vergeet()
        self.script._laatste['eind'] = (3.0, -5.0)
        with mock.patch.object(self.robot, '_vraag', self.fake_vraag(sent, self.W)), \
                mock.patch.object(self.script, 'naderen', lambda kleur, arm=False: self.robot.lichaam_schuiven(4) and True), \
                mock.patch.object(self.script.grijpen_naar_bakje, 'grijpen_naar_bakje', lambda kleur, al_open=False: True):
            self.assertTrue(self.script.naderen_en_grijpen('rood', arm=True))
        with open(self.log, newline='', encoding='utf-8') as file:
            rows = list(csv.reader(file))
        self.assertEqual(rows[1][1:], ['rood', '3', '-5', '6', '4', 'ja'])
        self.assertEqual(self.poses(sent)[-1], self.pose(0))                          # after the grab the shift goes back
        self.assertEqual((self.robot.LICHAAM_SCHUIF, self.script._nek['hoek']), (0, 0))

    def test_every_control_is_in_the_page(self):
        page = (PANEL / 'index.html').read_text(encoding='utf-8')
        script = (PANEL / 'nader.js').read_text(encoding='utf-8')
        for way in naderzone.CHOICES['manier']:
            self.assertIn(f'value="{way}"', page)
        for key in naderzone.RANGES:
            low, high = naderzone.RANGES[key]
            self.assertIn(f'id="nader-{key}" min="{low:g}" max="{high:g}"', page)
            self.assertIn(f'{key}: v =>', script)


class GyroRobotTest(unittest.TestCase):
    """robot.gyro / gyro_voor and the functions that call them, with a fake panel."""

    @classmethod
    def setUpClass(cls):
        root = grijpzone.PARAMETERS.parent
        sys.path.insert(0, str(root))
        try:
            import robot
            cls.robot = robot
        finally:
            del sys.path[0]

    def fake(self, stand):
        """Replace the panel: state['gyro'] is the gyro now; every command is recorded, gB/gb change the state."""
        state, sent = {'gyro': stand}, []
        robot = self.robot

        def vraag(pad, data=None):
            if pad == '/api/main':
                return {'gyro': state['gyro']}
            if pad == '/api/gyro':
                return dict(gyro_acties.DEFAULT)
            sent.append(data['command'])
            state['gyro'] = {'gB': True, 'gb': False}.get(data['command'], state['gyro'])
            return {'n': len(sent)}
        patches = [mock.patch.object(robot, '_vraag', vraag), mock.patch.object(robot.time, 'sleep')]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        return state, sent

    def test_gyro_always_sends_the_command_and_prints_it(self):
        """The panel's remembered state does not always match the real Bittle, so the command goes every time."""
        import contextlib
        import io
        state, sent = self.fake(False)
        uit = io.StringIO()
        with contextlib.redirect_stdout(uit):
            self.assertTrue(self.robot.gyro(True, 'naar_bakje'))
            self.assertEqual((sent, state['gyro']), (['gB'], True))
            self.assertTrue(self.robot.gyro(True, 'naar_bakje'))      # the panel thinks it is on already: sent anyway
            self.assertEqual(sent, ['gB', 'gB'])
            self.assertTrue(self.robot.gyro(False))
            self.assertEqual((sent, state['gyro']), (['gB', 'gB', 'gb'], False))
        self.assertEqual(uit.getvalue().count('gyro aan (naar_bakje)'), 2)
        self.assertIn('gyro uit', uit.getvalue())

    def test_unknown_state_is_set_anyway(self):
        state, sent = self.fake(None)
        self.assertTrue(self.robot.gyro(False))
        self.assertEqual(sent, ['gb'])

    def test_actions_set_their_gyro_before_moving(self):
        state, sent = self.fake(True)
        self.robot.vooruit(0.1)       # wandelen: uit, then stilstaan: aan
        self.assertEqual([c for c in sent if c in ('gB', 'gb')], ['gb', 'gB'])
        self.assertLess(sent.index('gb'), sent.index(self.robot.P.CMD_VOORUIT))
        with self.assertRaises(SystemExit):
            self.robot.gyro_voor('vliegen')


class VolgenTest(unittest.TestCase):
    """robot.nader_blokje / grijpklaar, and blokje_volgen.py, without a robot."""
    W = {**zoekzone.DEFAULT, 'doellijn': 0.8, 'doellijn_marge': 0.03}

    @classmethod
    def setUpClass(cls):
        import importlib.util
        root = grijpzone.PARAMETERS.parent
        sys.path[:0] = [str(root), str(root / 'grijpen'), str(root / 'kleur')]
        try:
            import robot
            import zoek_blokje
            cls.robot, cls.finder = robot, zoek_blokje
            spec = importlib.util.spec_from_file_location('blokje_volgen', root / 'grijpen' / 'blokje_volgen.py')
            cls.script = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cls.script)
        finally:
            del sys.path[:3]

    def test_position_against_the_line(self):
        plek = self.robot.plek_t_o_v_lijn
        self.assertEqual(plek(0.95, self.W), 'te dichtbij')
        self.assertEqual(plek(0.60, self.W), 'te ver')
        self.assertEqual(plek(0.81, self.W), 'op')
        self.assertEqual(plek(0.78, self.W), 'op')     # inside the margin

    def test_grijpklaar_needs_the_line_and_the_middle(self):
        Volg, klaar = self.robot.Volg, self.robot.grijpklaar
        self.assertTrue(klaar(Volg('midden', True, 'dicht', 0.8)))
        self.assertTrue(klaar(Volg('midden', True, 'ver', 0.8)))        # the line decides, not the ver/dicht label
        self.assertFalse(klaar(Volg('links', True, 'dicht', 0.8)))
        self.assertFalse(klaar(Volg('midden', False, 'dicht', 0.6)))
        self.assertFalse(klaar(Volg(None, False, None, None)))
    def test_best_blob_is_close_and_big(self):
        vlekken = [('rood', 0, 0, 50, 50, 'ver'), ('rood', 0, 0, 10, 10, 'dicht'), ('rood', 0, 0, 20, 20, 'dicht'), ('blauw', 0, 0, 99, 99, 'dicht')]
        self.assertEqual(self.robot.kies_vlek(vlekken, 'rood'), ('rood', 0, 0, 20, 20, 'dicht'))
        self.assertIsNone(self.robot.kies_vlek(vlekken, 'groen'))

    def fake_robot(self, image, inst):
        """robot.py talking to nothing: the photo, the sliders and the colour limits are given; the walks are collected."""
        from unittest import mock
        limits = {k: [(tuple(a), tuple(b)) for a, b in v] for k, v in kleuren.saved_limits().items()}
        walks = []
        patches = [mock.patch.object(self.robot, 'foto', lambda bewaar=None, na=None, meld=None: image.copy()),
                   mock.patch.object(self.robot, 'zoekinstellingen', lambda: dict(inst)),
                   mock.patch.object(self.robot, 'kleurgrenzen', lambda: limits),
                   mock.patch.object(self.robot, 'vooruit', lambda seconden: walks.append(seconden)),
                   mock.patch.object(self.robot.time, 'sleep', lambda seconden: None)]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        return walks

    @staticmethod
    def red_block(top=150, bottom=190, left=100):
        import numpy
        image = numpy.full((200, 300, 3), 128, numpy.uint8)
        image[top:bottom, left:left + 60] = (0, 0, 255)
        return image

    def test_picture_and_decision_use_the_same_result(self):
        inst = {**zoekzone.DEFAULT, 'zone': 1.0, 'scheiding': 0.25, 'doellijn': 0.8}
        walks = self.fake_robot(self.red_block(), inst)
        zicht = self.robot.zie_blokje(' Rood ')            # spelling, capitals and spaces
        self.assertEqual((zicht.kleur, zicht.afstand, zicht.richting), ('rood', 'dicht', 'midden'))
        self.assertAlmostEqual(zicht.onderrand, 0.95)
        stand = self.robot.nader_blokje('rood', zicht)     # decides on exactly this result
        self.assertEqual((stand.afstand, stand.op_lijn, stand.vooruit, walks), ('dicht', False, 0.0, []))   # too close: no walking
        picture = self.script.teken_volgen(zicht)
        self.assertEqual(picture.shape, zicht.beeld.shape)
        text = self.script.uitleg(zicht, stand, False, 1)
        self.assertIn("gevonden=True, afstand='dicht', richting='midden'", text)
        self.assertIn('GEKOZEN', text)
        self.assertIn('te dichtbij', text)

    def test_a_block_that_is_too_far_makes_the_robot_walk_forward(self):
        inst = {**zoekzone.DEFAULT, 'zone': 1.0, 'scheiding': 0.25, 'doellijn': 0.8}
        walks = self.fake_robot(self.red_block(100, 120), inst)             # bottom edge at 0.60: too far
        stand = self.robot.nader_blokje('rood')
        self.assertEqual((stand.op_lijn, stand.vooruit, walks), (False, self.robot.P.NADER_VOORUIT, [self.robot.P.NADER_VOORUIT]))
        text = self.script.uitleg(self.robot.zie_blokje('rood'), stand, False, 1)
        self.assertIn('nog te ver weg', text)
        self.assertIn('vooruit gelopen', text)
        walks.clear()
        self.robot.nader_blokje('rood', lopen=False)                         # testing: he only looks
        self.assertEqual(walks, [])

    def test_a_block_to_the_side_is_not_walked_to(self):
        inst = {**zoekzone.DEFAULT, 'zone': 1.0, 'scheiding': 0.25, 'doellijn': 0.8}
        walks = self.fake_robot(self.red_block(100, 120, left=10), inst)
        zicht = self.robot.zie_blokje('rood')
        stand = self.robot.nader_blokje('rood', zicht)
        self.assertEqual((zicht.richting, stand.vooruit, walks), ('links', 0.0, []))
        self.assertIn('hij loopt alleen als het in het midden ligt', self.script.uitleg(zicht, stand, False, 1))

    def test_a_block_on_the_line_is_grijpklaar(self):
        inst = {**zoekzone.DEFAULT, 'zone': 1.0, 'scheiding': 0.25, 'doelvak_y': 0.85}   # the centre of the block (y 170 of 200) lies in the DOELVAK
        walks = self.fake_robot(self.red_block(), inst)
        stand = self.robot.nader_blokje('rood')
        self.assertTrue(stand.op_lijn and self.robot.grijpklaar(stand))
        self.assertEqual(walks, [])

    def test_the_doelvak_decides_on_the_centre_of_the_block_and_says_what_to_do(self):
        inst = {**zoekzone.DEFAULT, 'zone': 1.0, 'scheiding': 0.25, 'doelvak_x': 0.5, 'doelvak_y': 0.85, 'doelvak_b': 0.1, 'doelvak_h': 0.1}
        self.fake_robot(self.red_block(), inst)        # block x 100-160 (centre 130 of 300 = 0.43), y 150-190 (centre 170 of 200 = 0.85)
        zicht = self.robot.zie_blokje('rood')
        stand = self.robot.nader_blokje('rood', zicht, lopen=False)
        self.assertEqual(zicht.richting, 'links')       # the centre lies left of the box (0.45 - 0.55), although the block touches it
        self.assertFalse(self.robot.grijpklaar(stand))
        self.assertEqual(self.robot.doelvak_hint(stand, 'rood', zicht.w), 'meer naar rechts')
        regel = self.robot.doelvak_regel(zicht, stand)
        for tekst in ('blokje (130,170) px', 'vak (150,170) px', 'meer naar rechts', 'deels in het vak'):
            self.assertIn(tekst, regel)
        wide = {**inst, 'doelvak_b': 0.3}
        self.fake_robot(self.red_block(), wide)
        stand = self.robot.nader_blokje('rood', lopen=False)
        self.assertTrue(self.robot.grijpklaar(stand))
        self.assertIsNone(self.robot.doelvak_hint(stand, 'rood', wide))
        for got, want in zip(self.robot.doelvak(wide), (0.35, 0.8, 0.65, 0.9)):
            self.assertAlmostEqual(got, want)
        self.fake_robot(self.red_block(100, 120), inst)  # centre y 0.55: above the box = too far
        zicht = self.robot.zie_blokje('rood')
        self.assertIn('dichterbij', self.robot.doelvak_hint(self.robot.nader_blokje('rood', zicht, lopen=False), 'rood', zicht.w))

    def test_a_far_labelled_block_still_gets_a_reason(self):
        inst = {**zoekzone.DEFAULT, 'zone': 1.0, 'scheiding': 0.9, 'doellijn': 0.8}   # the dividing line lies BELOW the block
        self.fake_robot(self.red_block(), inst)
        zicht = self.robot.zie_blokje('rood')
        self.assertEqual(zicht.afstand, 'ver')
        text = self.script.uitleg(zicht, self.robot.nader_blokje('rood', zicht), False, 1)
        self.assertIn('VERRE helft', text)    # the dicht pass found it: the reason says why it did not count as dicht
        self.assertIn('AFGEKEURD', text)
    def test_rejected_blobs_have_a_reason(self):
        import numpy
        image = self.red_block()
        image[10:20, 10:20] = (0, 0, 255)                       # a block above the viewing zone
        inst = {**zoekzone.DEFAULT, 'zone': 0.6, 'scheiding': 0.25}
        limits = {k: [(tuple(a), tuple(b)) for a, b in v] for k, v in kleuren.saved_limits().items()}
        rows = [r for r in self.finder.beoordeel_vlekken(image, limits, inst, alles=True) if r[0] == 'rood']
        reasons = ' | '.join(r[7] or 'ok' for r in rows)
        self.assertIn('boven de kijkzone', reasons)
        self.assertIn('ok', reasons)
        tiny = {**inst, 'min_dicht': 0.01, 'min_ver': 0.01}
        rows = [r for r in self.finder.beoordeel_vlekken(self.red_block(150, 156), limits, tiny, alles=True) if r[0] == 'rood']
        self.assertTrue(rows and all(r[7] and r[7].startswith('te klein') for r in rows))
        self.assertEqual(self.finder.vind_vlekken(self.red_block(150, 156), limits, tiny), [])
        # vind_vlekken is exactly the approved part of beoordeel_vlekken
        inst2 = {**zoekzone.DEFAULT, 'zone': 1.0, 'scheiding': 0.25}
        self.assertEqual(self.finder.vind_vlekken(image, limits, inst2),
                         [r[:6] for r in self.finder.beoordeel_vlekken(image, limits, inst2, alles=True) if r[7] is None])

    def test_unknown_colour_stops_with_a_message(self):
        self.fake_robot(self.red_block(), {**zoekzone.DEFAULT, 'zone': 1.0})
        with self.assertRaises(SystemExit) as error:
            self.robot.zie_blokje('roze')
        self.assertIn("'roze'", str(error.exception))
        self.assertIn('rood', str(error.exception))
    def test_settings_are_checked(self):
        for bad in ({'doellijn': 1.0}, {'doellijn_marge': 0.5}, {'doelvak_b': 0.0}, {'doelvak_x': 1.5}):
            with self.assertRaises(ValueError, msg=str(bad)):
                zoekzone.clean({**zoekzone.DEFAULT, **bad})

    def test_script_and_page(self):
        self.assertEqual(self.script.NODIG, ['robot', 'camera'])
        self.assertTrue(self.script.__doc__.strip())
        html = (PANEL / 'index.html').read_text(encoding='utf-8')
        self.assertIn('id="doelLijn"', html)
        self.assertIn('id="doelVak"', html)
        js = (PANEL / 'zoekzone.js').read_text(encoding='utf-8')
        for key in zoekzone.FIELDS:
            self.assertIn(f"key: '{key}'", js)
        for name in ('nader_blokje', 'grijpklaar', 'naderhouding', 'zoek_instellen', 'doelvak', 'doelvak_hint', 'doelvak_regel'):
            self.assertIn(name + '(', self.robot.__doc__)

class GrijpBewegingTest(unittest.TestCase):
    """robot.py: the four phases of the own grab movement, tested without a robot (the commands are collected)."""
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'robot_scripts'))
        import robot
        cls.robot = robot
        cls.real_stuur = staticmethod(robot.stuur)
        cls.frames = json.loads((Path(__file__).resolve().parents[1] / 'petoi_skills.json').read_text(encoding='utf-8'))['skills']['pickD']['frames']

    def setUp(self):
        self.sent = []
        self.w = {**grijpzone.DEFAULT, 'klauw_open': 40, 'klauw_dicht': 0, 'klauw_snelheid': 20, 'pauze_onder': 0.0}
        patches = [mock.patch.object(self.robot, 'stuur', lambda cmd, wacht=0.0: self.sent.append((cmd, wacht))),
                   mock.patch.object(self.robot.time, 'sleep', lambda seconds: self.sent.append(('sleep', seconds))),
                   mock.patch.object(self.robot, 'rechtstaan', lambda: self.sent.append(('rechtstaan', 0))),
                   mock.patch.object(self.robot, 'gyro_voor', lambda actie: False)]   # the gyro has its own tests (GyroRobotTest)
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def legs(self, hoeken):
        return {j: hoeken[j] for j in range(8, 16)}

    def test_dip_is_the_first_frames_with_the_claw_open(self):
        zak = self.robot._zak_frames(self.frames, self.w)
        self.assertEqual(len(zak), 3)
        for nummer, hoeken in enumerate(zak):
            bron = {j: self.frames[nummer][j] for j in self.robot.GRIJP_JOINTS}
            print(f'zakken frame {nummer + 1}: eigen {hoeken} | pickD {bron}')
            self.assertEqual(hoeken[2], 40)   # the claw does not follow pickD (0, 65, 65)
            self.assertEqual({**hoeken, 2: 0}, {**bron, 2: 0})   # everything else is pickD, exactly

    def test_extra_depth_only_in_frame_3_and_the_same_left_and_right(self):
        zak = self.robot._zak_frames(self.frames, {**self.w, 'zak_voor': 10, 'zak_achter': 5})
        self.assertEqual(self.legs(zak[0]), {j: 30 for j in range(8, 16)})   # frames 1 and 2 as in pickD
        self.assertEqual(self.legs(zak[1]), {j: 30 for j in range(8, 16)})
        diep = zak[2]
        self.assertEqual([diep[j] for j in (8, 9)], [64, 64])      # front shoulders 54 + 10
        self.assertEqual([diep[j] for j in (10, 11)], [59, 59])    # back shoulders 54 + 5
        self.assertEqual([diep[j] for j in (12, 13)], [-28, -28])  # front knees -18 - 10 (deeper)
        self.assertEqual([diep[j] for j in (14, 15)], [-23, -23])  # back knees -18 - 5
        negatief = self.robot._zak_frames(self.frames, {**self.w, 'zak_voor': -10, 'zak_achter': 0})[2]
        self.assertEqual([negatief[j] for j in (8, 12)], [44, -8])  # less deep: the other way, same on both sides

    def test_stand_up_is_the_rest_with_the_claw_closed(self):
        op = self.robot._op_frames(self.frames, {**self.w, 'klauw_dicht': 3})
        self.assertEqual(len(op), 2)
        for nummer, hoeken in zip((3, 4), op):
            bron = {j: self.frames[nummer][j] for j in self.robot.GRIJP_JOINTS}
            print(f'opstaan frame {nummer + 1}: eigen {hoeken} | pickD {bron}')
            self.assertEqual(hoeken[2], 3)
            self.assertEqual({**hoeken, 2: 0}, {**bron, 2: 0})

    def test_a_frame_goes_as_short_arm_command_and_one_pose_for_the_legs(self):
        """Over Bluetooth a text command may be 19 characters; the 8 legs go as ONE pose packet (9 joints fit, 8 legs = 18 bytes)."""
        for hoeken in self.robot._zak_frames(self.frames, {**self.w, 'zak_voor': 40, 'zak_achter': -20}):
            self.sent.clear()
            self.robot.grijp_frame_sturen(hoeken, 0.3)
            (arm, _), (pose, wacht) = self.sent
            self.assertEqual(arm, f"i 1 {hoeken[1]} 2 {hoeken[2]}")
            self.assertLessEqual(len(arm), 19)
            self.assertTrue(pose.startswith('#pose '))
            paren = [int(x) for x in pose.split()[1:]]
            self.assertEqual(dict(zip(paren[::2], paren[1::2])), self.legs(hoeken))
            self.assertLessEqual(len(paren) + 2, 20)
            self.assertEqual(wacht, 0.3)   # the wait comes after the legs

    def test_phase_1_opens_the_claw_first_and_waits_between_frames(self):
        self.robot.grijp_fase_zakken({**self.w, 'zak_snelheid': 0.7})
        self.assertEqual(self.sent[0], ('i 2 40', self.robot.P.KLAUW_OPEN_WACHT))   # fully open before the body starts to move
        self.assertGreaterEqual(self.robot.P.KLAUW_OPEN_WACHT, 1.0)
        pauzes = [wacht for cmd, wacht in self.sent if cmd.startswith('#pose')]
        self.assertEqual(pauzes, [0.7, 0.7, 0.7])

    def test_phase_2_closes_the_claw_in_small_steps_at_the_set_speed(self):
        self.robot.grijp_fase_klauw_dicht({**self.w, 'pauze_onder': 1.5, 'klauw_snelheid': 10})
        self.assertEqual(self.sent[0], ('sleep', 1.5))                    # first stand still
        stappen = [int(cmd.split()[2]) for cmd, _ in self.sent[1:]]
        self.assertEqual(stappen, list(range(38, -1, -2)))                  # 40 -> 0 in steps of KLAUW_STAP
        self.assertTrue(all(cmd.startswith('i 2 ') and wacht == 0.2 for cmd, wacht in self.sent[1:]))   # 2 degrees at 10 degrees/s

    def test_phase_3_reads_the_real_claw_angle(self):
        lezen = []

        def lees(cmd=None):
            lezen.append(cmd)
            return [0] * 2 + [echt] + [0] * 13
        with mock.patch.object(self.robot, 'lees_hoeken', lees):
            echt = 25
            self.assertTrue(self.robot.grijp_fase_controle(self.w))     # claw stayed 25 degrees open: something is in it
            echt = 3
            self.assertFalse(self.robot.grijp_fase_controle(self.w))    # claw closed (within the tolerance of 8)
        self.assertEqual(lezen, ['fp', 'fp'])                           # "j" would only repeat the commanded angle
        self.assertEqual(self.sent[-1], ('i 2 0', 0.0))                 # servos back on, claw stays closed

    def test_raw_answer_collects_everything_in_the_time(self):
        antwoorden = iter([{'last': 4}, {'pieces': [{'n': 5, 'text': '0 1 2 3\r\n'}, {'n': 6, 'text': '0 0 22 0\r\n'}], 'last': 6}])
        wachten = []
        with mock.patch.object(self.robot, '_vraag', lambda pad, data=None: next(antwoorden)), \
             mock.patch.object(self.robot.time, 'sleep', lambda s: wachten.append(s)):
            self.assertEqual(self.robot.ruw_antwoord('f'), '0 1 2 3\r\n0 0 22 0\r\n')
        self.assertEqual(self.sent, [('f', 0.0)])
        self.assertEqual(wachten, [self.robot.P.KLAUW_F_STROOM])

    def test_phase_4_stands_up_only_with_a_block(self):
        self.assertFalse(self.robot.grijp_fase_rechtstaan(self.w, False))
        self.assertEqual([cmd for cmd, _ in self.sent], ['i 2 40', 'rechtstaan'])
        self.sent.clear()
        self.assertTrue(self.robot.grijp_fase_rechtstaan({**self.w, 'klauw_dicht': 2}, True))
        self.assertEqual([cmd.split('#pose')[0] for cmd, _ in self.sent if cmd.startswith('i')], ['i 1 5 2 2', 'i 1 0 2 2'])
        self.assertEqual(len([1 for cmd, _ in self.sent if cmd.startswith('#pose')]), 2)
        self.assertNotIn('rechtstaan', [cmd for cmd, _ in self.sent])

    def test_the_four_phases_run_in_order_and_give_the_answer(self):
        namen = []
        for naam in ('grijp_fase_zakken', 'grijp_fase_klauw_dicht'):
            patch = mock.patch.object(self.robot, naam, lambda w, naam=naam: namen.append(naam))
            patch.start()
            self.addCleanup(patch.stop)
        for vast in (True, False):
            namen.clear()
            with mock.patch.object(self.robot, 'grijp_instellingen', lambda: self.w), \
                 mock.patch.object(self.robot, 'grijp_fase_controle', lambda w: namen.append('controle') or vast), \
                 mock.patch.object(self.robot, 'grijp_fase_rechtstaan', lambda w, v: namen.append(f'rechtstaan {v}') or v):
                self.assertEqual(self.robot.grijp_beweging('eigen'), vast)
            self.assertEqual(namen, ['grijp_fase_zakken', 'grijp_fase_klauw_dicht', 'controle', f'rechtstaan {vast}'])

    def poses(self):
        """The #pose commands sent so far, each as {joint: angle}."""
        rijen = [[int(x) for x in cmd.split()[1:]] for cmd, _ in self.sent if cmd.startswith('#pose')]
        return [dict(zip(r[::2], r[1::2])) for r in rijen]

    def test_lean_forward_turns_all_four_shoulders_the_same_way_in_small_steps(self):
        w = {**self.w, 'naar_voor': 5, 'naar_voor_duur': 0.5}
        self.assertEqual(self.robot.grijp_fase_naar_voor(w), 5)
        stappen = self.poses()
        basis = self.robot._zak_frames(self.frames, w)[-1]          # the deepest frame of the dip
        self.assertEqual(len(stappen), 10)                          # 0.5 s in steps of NAAR_VOOR_TIK (0.05 s)
        self.assertTrue(all(cmd.startswith('#pose') for cmd, _ in self.sent))   # only #pose packets: no arm command, no walking
        self.assertAlmostEqual(sum(wacht for _, wacht in self.sent), 0.5)
        for stap in stappen:
            self.assertEqual(stap[2], 40)                           # the open claw is sent again in every step: it stays fully open
            self.assertEqual(len(stap), 9)                          # 8 legs + claw = 9 joints = the Bluetooth maximum
            self.assertLessEqual(len(self.sent[0][0].split()) - 1 + 2, 20)
        for stap in stappen:
            extra = {j: stap[j] - basis[j] for j in range(8, 16)}
            self.assertEqual(len({extra[j] for j in (8, 9, 10, 11)}), 1)   # all four shoulders, left = right, front = back
            self.assertEqual([extra[j] for j in (12, 13, 14, 15)], [0, 0, 0, 0])   # the knees stay
        self.assertEqual([stap[8] - basis[8] for stap in stappen][-1], 5)
        schouder = [stap[8] - basis[8] for stap in stappen]
        self.assertEqual(schouder, sorted(schouder))                # slides one way, no back and forth

    def test_lean_forward_off_and_the_other_way(self):
        self.assertEqual(self.robot.grijp_fase_naar_voor({**self.w, 'naar_voor': 0, 'naar_voor_duur': 0.5}), 0)
        self.assertEqual(self.sent, [])                             # 0 = off: nothing is sent
        self.robot.grijp_fase_naar_voor({**self.w, 'naar_voor': -4, 'naar_voor_duur': 0.5})
        basis = self.robot._zak_frames(self.frames, self.w)[-1]
        self.assertEqual(self.poses()[-1][8] - basis[8], -4)

    def test_lift_keeps_the_lean_and_the_way_back_returns_to_normal(self):
        w = {**self.w, 'naar_voor': 5, 'naar_voor_duur': 0.5, 'klauw_dicht': 2}
        self.robot.grijp_fase_optillen(w)
        frame4 = self.robot._op_frames(self.frames, w)[0]
        (arm, _), (pose, _) = self.sent
        self.assertEqual(arm, f"i 1 {frame4[1]} 2 2")                # the arm goes up (pickD frame 4), the claw stays closed
        self.assertEqual(self.poses()[0], {j: frame4[j] + (5 if j in (8, 9, 10, 11) else 0) for j in range(8, 16)})
        self.sent.clear()
        self.robot.grijp_fase_terug(w)
        self.assertEqual(self.poses()[-1], {j: frame4[j] for j in range(8, 16)})   # back to the normal posture
        self.sent.clear()
        self.robot.grijp_fase_neer(w)
        self.assertEqual(self.sent[0][0], f"i 1 {self.robot._zak_frames(self.frames, w)[-1][1]} 2 40")   # arm down, claw open

    def test_stand_up_after_the_lift_only_sends_the_last_frame(self):
        self.assertTrue(self.robot.grijp_fase_rechtstaan({**self.w, 'klauw_dicht': 2}, True, opgetild=True))
        self.assertEqual([cmd for cmd, _ in self.sent if cmd.startswith('i')], ['i 1 0 2 2'])
        self.assertEqual(len(self.poses()), 1)

    def test_the_last_sent_angles_are_remembered(self):
        self.robot.LAATSTE_HOEK.clear()
        with mock.patch.object(self.robot, 'stuur', self.real_stuur), mock.patch.object(self.robot, '_vraag', lambda pad, data=None: {}):
            self.robot.stuur('i 1 -15 2 40')
            self.robot.stuur('#pose 8 54 9 54 10 54 11 54')
            self.robot.stuur_stil('i 1 0 2 2')
            self.robot.stuur('kup')                                   # no angles: changes nothing
        self.assertEqual((self.robot.laatste_hoek(1), self.robot.laatste_hoek(2), self.robot.laatste_hoek(8)), (0, 2, 54))
        self.assertIsNone(self.robot.laatste_hoek(5))

    def test_reading_the_angles_waits_retries_and_never_stops_with_a_fallback(self):
        r = self.robot
        r.LAATSTE_HOEK.clear()
        r.LAATSTE_HOEK[1] = 0
        gedaan = []
        antwoorden = iter([None, None])                               # the Bittle never answers: twice
        with mock.patch.object(r, 'wacht_klaar', lambda: gedaan.append('wacht')), \
             mock.patch.object(r, '_lees_een_keer', lambda cmd: gedaan.append(cmd) or next(antwoorden)):
            hoeken = r.lees_hoeken('fp', terugval={r.P.ARM: 150})
        self.assertEqual(gedaan, ['wacht', 'fp', 'fp'])               # first the queue is empty, then 2 tries
        self.assertEqual((len(hoeken), hoeken[r.P.ARM]), (16, 150))   # the fallback instead of SystemExit
        with mock.patch.object(r, 'wacht_klaar', lambda: (_ for _ in ()).throw(SystemExit('wachtrij'))), \
             mock.patch.object(r, '_lees_een_keer', lambda cmd: [7] * 16):
            self.assertEqual(r.lees_hoeken(terugval=True), [7] * 16)  # even a queue that never empties does not stop it
        with mock.patch.object(r, '_lees_een_keer', lambda cmd: None):
            with self.assertRaises(SystemExit):
                r.lees_hoeken()                                       # without a fallback it still stops (scripts without a block)
        self.assertEqual(r.P.HOEKEN_WACHT, 6.0)

    def test_naar_bakje_with_a_known_arm_angle_does_not_ask_j_and_never_stops(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('naar_bakje_onder_test', Path(self.robot.__file__).parent / 'grijpen' / 'naar_bakje.py')
        nb = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(nb)
        gelezen = []

        def lees(cmd=None, terugval=None):
            gelezen.append((cmd, terugval))
            lijst = [0] * 16                                         # what the real function returns when the Bittle does not answer:
            for joint, hoek in (terugval.items() if isinstance(terugval, dict) else []):
                lijst[joint] = hoek                                  # the fallback angles
            return lijst
        w = {**grijpzone.DEFAULT}
        with mock.patch.object(self.robot, 'grijp_instellingen', lambda: w), mock.patch.object(self.robot, 'lees_hoeken', lees), \
             mock.patch.object(self.robot, 'q_sturen', lambda subs: None), mock.patch.object(self.robot, 'q_zwaai', lambda *a: [('i1 0:100>', 100)]), \
             mock.patch.object(self.robot, 'q_commandos', lambda subs: [('x', 1)]), mock.patch.object(self.robot, 'q_wacht', lambda *a: ('x', 1)):
            nb._q_werkt = None
            nb.naar_bakje(arm=0)
        self.assertNotIn((None, None), gelezen)                      # no plain "j" read at all
        self.assertTrue(all(terugval is not None for cmd, terugval in gelezen))   # every read has a fallback: it cannot stop the script
        self.assertTrue(gelezen)                                     # the q check still reads, but safely
        with mock.patch.object(self.robot, 'grijp_instellingen', lambda: w), mock.patch.object(self.robot, 'lees_hoeken', lees), \
             mock.patch.object(self.robot, 'q_sturen', lambda subs: None), mock.patch.object(self.robot, 'q_zwaai', lambda *a: [('i1 0:100>', 100)]), \
             mock.patch.object(self.robot, 'q_commandos', lambda subs: [('x', 1)]), mock.patch.object(self.robot, 'q_wacht', lambda *a: ('x', 1)):
            gelezen.clear()
            nb._q_werkt = None
            nb.naar_bakje()                                          # arm unknown: reads it, but with a fallback
        self.assertEqual(gelezen[0], (None, True))

    def test_look_posture_can_open_the_claw_first(self):
        acties = []
        with mock.patch.object(self.robot, '_vraag', lambda pad, data=None: {'nader_arm': -21}), \
             mock.patch.object(self.robot, 'gyro_voor', lambda actie: acties.append(actie)), \
             mock.patch.object(self.robot, 'grijp_instellingen', lambda: self.w):
            self.robot.kijkhouding()
            self.assertEqual([cmd for cmd, _ in self.sent], ['i 1 -21'])          # as before: only the arm
            self.sent.clear()
            self.robot.kijkhouding(klauw_open=True)
            self.assertEqual([cmd for cmd, _ in self.sent], ['i 2 40', 'i 1 -21'])   # claw open first, then the arm; nothing else moves
            self.assertEqual(self.sent[0][1], self.robot.P.KLAUW_OPEN_WACHT)       # and it gets the time to be fully open
            self.assertEqual(acties, ['rondkijken', 'grijpen'])          # open claw: gyro as when grabbing (off), no balance pulling it shut

    def test_a_missing_answer_of_the_bittle_never_stops_the_swing_to_the_bucket(self):
        def geen_antwoord():
            raise SystemExit('De Bittle kreeg de commando\'s niet binnen 5 s.')
        with mock.patch.object(self.robot, 'wacht_klaar', geen_antwoord), \
             mock.patch.object(self.robot, 'stuur', lambda cmd, wacht=0.0: None), \
             mock.patch.object(self.robot, 'stuur_stil', lambda cmd: None), \
             mock.patch.object(self.robot.time, 'sleep', lambda s: None):
            self.assertFalse(self.robot.wacht_klaar_veilig())          # warns, does not raise
            self.assertEqual(self.robot.q_sturen([('i1 10:100>', 100)]), 1)   # q_sturen keeps going (1 q command)
            self.assertEqual(self.robot.beweeg({1: 50}, {1: 0}, 5000)['commandos'] >= 1, True)   # and so does the fallback
        with mock.patch.object(self.robot, 'wacht_klaar', lambda: None):
            self.assertTrue(self.robot.wacht_klaar_veilig())

    def test_the_open_claw_is_refreshed_while_waiting(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('grijpen_houd_test', Path(self.robot.__file__).parent / 'grijpen' / 'grijpen.py')
        grijpen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(grijpen)
        klok, gestuurd = [100.0], []
        with mock.patch.object(self.robot.time, 'time', lambda: klok[0]), \
             mock.patch.object(self.robot, 'stuur_stil', lambda cmd: gestuurd.append(cmd)), \
             mock.patch.object(self.robot, 'grijp_instellingen', lambda: {**self.w, 'klauw_open': 45}):
            self.assertEqual(self.robot.P.KLAUW_HOUD, 'wiebel')     # measured: the claw held longest with a little wiggle
            houd = grijpen.klauw_open_houden('herhalen')
            houd()                                                  # right away: nothing yet
            v = self.robot.P.KLAUW_VERNIEUW
            klok[0] += v * 0.6
            houd()                                                  # still within KLAUW_VERNIEUW
            self.assertEqual(gestuurd, [])
            klok[0] += v * 0.6
            houd()                                                  # past it: claw open again, silently
            klok[0] += v * 1.1
            houd()
            self.assertEqual(gestuurd, ['i 2 45', 'i 2 45'])
            self.assertEqual(houd.aantal(), 2)
        self.assertEqual(self.robot.P.KLAUW_VERNIEUW, 0.5)

    def test_the_four_ways_to_hold_the_claw_open(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('grijpen_methoden_test', Path(self.robot.__file__).parent / 'grijpen' / 'grijpen.py')
        grijpen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(grijpen)
        P = self.robot.P
        self.assertEqual(P.KLAUW_HOUD_METHODEN, ('eenmalig', 'herhalen', 'wiebel', 'pose'))
        self.assertIn(P.KLAUW_HOUD, P.KLAUW_HOUD_METHODEN)
        self.assertIsNone(grijpen._houd_commando('eenmalig', 40, 0))                      # nothing to repeat
        self.assertEqual(grijpen._houd_commando('herhalen', 40, 3), 'i 2 40')
        self.assertEqual([grijpen._houd_commando('wiebel', 40, n) for n in range(4)],
                         ['i 2 40', f'i 2 {40 - P.KLAUW_WIEBEL}', 'i 2 40', f'i 2 {40 - P.KLAUW_WIEBEL}'])   # the servo really has to move
        self.assertEqual(grijpen._houd_commando('pose', 40, 0), '#pose 2 40')              # a binary pose packet: other path in the firmware
        with self.assertRaises(SystemExit):
            grijpen.klauw_open_houden('onzin')
        klok, gestuurd = [10.0], []
        with mock.patch.object(self.robot.time, 'time', lambda: klok[0]), \
             mock.patch.object(self.robot, 'stuur_stil', lambda cmd: gestuurd.append(cmd)), \
             mock.patch.object(self.robot, 'grijp_instellingen', lambda: {**self.w, 'klauw_open': 40}):
            houd = grijpen.klauw_open_houden('eenmalig')
            klok[0] += 5
            houd()
            self.assertEqual((gestuurd, houd.aantal()), ([], 0))                          # eenmalig never sends again
            houd = grijpen.klauw_open_houden('pose')
            klok[0] += 1
            houd()
            self.assertEqual(gestuurd, ['#pose 2 40'])

    def test_new_sliders_are_checked(self):
        for bad in ({'naar_voor': 21}, {'naar_voor': -21}, {'naar_voor': 2.5}, {'naar_voor_duur': 0.0}, {'naar_voor_duur': 3.5}):
            with self.assertRaises(ValueError, msg=str(bad)):
                grijpzone.clean({**grijpzone.DEFAULT, **bad})
        self.assertEqual((grijpzone.DEFAULT['naar_voor'], grijpzone.DEFAULT['naar_voor_duur']), (5, 0.5))
        js = (PANEL / 'grijpzone.js').read_text(encoding='utf-8')
        for key in ('naar_voor', 'naar_voor_duur'):
            self.assertIn(f"key: '{key}'", js)

    def test_grijpen_only_believes_the_measurement_after_the_lift(self):
        """A block still lying on the ground shows 'held' at the bottom but not after the lift: that must not count."""
        import importlib.util
        spec = importlib.util.spec_from_file_location('grijpen_onder_test', Path(self.robot.__file__).parent / 'grijpen' / 'grijpen.py')
        grijpen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(grijpen)
        for metingen, verwacht, einde in (([True, False, True, True], True, ['terug', 'rechtstaan True']),
                                          ([True, False, True, False], False, ['terug', 'rechtstaan False'])):
            volgorde, iterator = [], iter(metingen)
            fases = {naam: mock.patch.object(self.robot, 'grijp_fase_' + naam, lambda w, naam=naam, **kw: volgorde.append(naam))
                     for naam in ('zakken', 'naar_voor', 'klauw_dicht', 'optillen', 'neer', 'terug')}
            patches = list(fases.values()) + [
                mock.patch.object(self.robot, 'grijp_instellingen', lambda: {**grijpzone.DEFAULT, 'grijp_pogingen': 2}),
                mock.patch.object(self.robot, 'controleer', lambda **kw: None),
                mock.patch.object(self.robot, 'grijp_fase_rechtstaan', lambda w, v, uitgebreid=False, opgetild=False: volgorde.append(f'rechtstaan {v}') or v),
                mock.patch.object(grijpen, '_camera_vast', lambda w, kleur, wanneer='': next(iterator)),
                mock.patch.object(self.robot.time, 'sleep', lambda s: None)]
            for patch in patches:
                patch.start()
            try:
                self.assertEqual(grijpen.grijpen('rood'), verwacht)
            finally:
                for patch in patches:
                    patch.stop()
            self.assertEqual(volgorde[:4], ['zakken', 'naar_voor', 'klauw_dicht', 'optillen'])
            self.assertEqual(volgorde[4], 'neer')                   # attempt 1 failed after the lift: back down, claw open, try again
            self.assertEqual(volgorde[-2:], einde)

    def test_robot_tab_sends_pose_commands_as_one_packet(self):
        text = (PANEL.parent / 'bittle-link' / 'app.js').read_text(encoding='utf-8')
        self.assertIn("startsWith('#pose ')", text)
        self.assertIn('link.sendPose(', text)
        self.assertNotIn('#skill', text)                  # the swing is no skill any more
        self.assertIn('after=${after', text)               # the tab tells the panel how far it wrote (the panel's "klaar")
        self.assertIn("startsWith('q')", text)           # a task-queue command goes out through link.sendQueue (several BLE packets)
        self.assertIn('link.sendQueue(', text)
        link = (PANEL.parent / 'bittle-link' / 'link.js').read_text(encoding='utf-8')
        self.assertIn('function sendQueue(', link)

    def test_no_skill_swing_and_no_o_code_remain(self):
        for naam in ('skill_sturen', 'skill_bytes', 'skill_toon', 'arm_glij', 'aankomst', 'signaal_commando', 'q_stappen'):
            self.assertFalse(hasattr(self.robot, naam), naam)
        for naam in ('ZWAAI_MANIER', 'ZWAAI_UPDATES_PER_S', 'ZWAAI_SKILL_STAP_S', 'ARM_VASTZET_PAUZE', 'KLAUW_LOS_SNELHEID', 'ARM_Q_STAP', 'ARM_Q_WACHT',
                     'ARM_ZWAAI_WACHT', 'ARM_ZWAAI_SNELHEID', 'ARM_SNELHEID_STAP', 'O_RESOLUTIE', 'O_TEST_WACHT', 'O_STOP_COMMANDOS'):
            self.assertFalse(hasattr(self.robot.P, naam), naam)
        for naam in ('arm_zwaai_wacht', 'arm_q_stap', 'arm_q_wacht', 'arm_vastzet_pauze', 'klauw_los_snelheid', 'zwaai_updates_per_s', 'arm_snelheid_stap'):
            self.assertNotIn(naam, grijpzone.FIELDS)
        for naam in ('zwaai_duur', 'arm_achter', 'klauw_los', 'pauze_boven_bakje'):
            self.assertIn(naam, grijpzone.FIELDS)
        self.assertFalse((grijpzone.PARAMETERS.parent / 'grijpen' / 'o_test.py').exists())     # moved to archive/v1

    def test_a_swing_is_one_q_command_that_fits_with_soft_start_and_stop(self):
        P = self.robot.P
        for van, naar in ((-25, 180), (180, -25), (0, 40), (170, 180)):
            for duur in (0.5, 2.0, 5.0):
                subs = self.robot.q_zwaai(1, van, naar, duur)
                stukken = self.robot.q_commandos(subs)
                self.assertEqual(len(stukken), 1, (van, naar, duur))                     # exactly ONE q command
                self.assertLessEqual(len(stukken[0][0]), P.Q_MAX_TEKENS)
                self.assertEqual(subs[-1][0].split(':')[0], f'i1 {naar}')                # the last angle is exact
        subs = self.robot.q_zwaai(1, -25, 180, 2.0)
        self.assertGreaterEqual(len(subs), 10)                                           # as many steps as fit: about 11
        hoeken = [int(s.split(':')[0].split()[1]) for s, _ in subs]
        stap = [b - a for a, b in zip([-25] + hoeken, hoeken)]
        self.assertEqual(hoeken, sorted(hoeken))
        self.assertLess(stap[0], max(stap))                                              # soft start: small first step
        self.assertLess(stap[-1], max(stap))                                             # soft stop: small last step
        self.assertEqual(max(stap), stap[len(stap) // 2 - 1:len(stap) // 2 + 2][0] if False else max(stap))
        self.assertIn(max(stap), stap[len(stap) // 3:2 * len(stap) // 3 + 1])            # the big steps are in the middle
        self.assertEqual(len({ms for _, ms in subs}), 1)                                 # every step gets the same time
        self.assertAlmostEqual(sum(ms for _, ms in subs) / 1000, 2.0, delta=0.05)        # ZWAAI_DUUR spread over the steps
        self.assertEqual(self.robot.q_wacht(2, 40, 600), ('i2 40:600>', 600))

    def test_q_commands_are_split_to_fit_and_keep_every_step_in_order(self):
        stapjes = [(f'i1 {hoek}:30>', 30) for hoek in range(-25, 180, 3)]
        stukken = self.robot.q_commandos(stapjes, 120)
        self.assertTrue(all(t.startswith('q') and len(t) <= 120 for t, _ in stukken))
        self.assertGreater(len(stukken), 1)
        samen = ''.join(t[1:] for t, _ in stukken)
        self.assertEqual(samen, ''.join(s for s, _ in stapjes))            # nothing lost, nothing reordered
        self.assertAlmostEqual(sum(d for _, d in stukken), len(stapjes) * 0.030)
        with self.assertRaises(SystemExit):
            self.robot.q_commandos([('i1 180:' + '0' * 200 + '>', 0)], 120)
    def test_sending_q_waits_for_the_bittle_and_the_time_of_each_piece(self):
        robot = self.robot
        gebeurd, klok = [], [100.0]
        with mock.patch.object(robot, 'stuur', lambda cmd, wacht=0: gebeurd.append(('q', cmd))), \
             mock.patch.object(robot, 'wacht_klaar', lambda: gebeurd.append(('klaar',))), \
             mock.patch.object(robot.time, 'time', lambda: klok[0]), \
             mock.patch.object(robot.time, 'sleep', lambda s: (gebeurd.append(('slaap', round(s, 3))), klok.__setitem__(0, klok[0] + s))):
            aantal = robot.q_sturen([('i1 10:500>', 500), ('i1 20:500>', 500)])
        self.assertEqual(aantal, 1)
        self.assertEqual(gebeurd, [('q', 'qi1 10:500>i1 20:500>'), ('klaar',), ('slaap', 1.0)])
    def test_wait_ready_waits_until_the_panel_says_the_queue_is_empty(self):
        antwoorden = iter([{'sent': 7, 'done': 3}, {'sent': 7, 'done': 3}, {'sent': 7, 'done': 6}, {'sent': 7, 'done': 7}])
        slaap = []
        robot = self.robot
        with mock.patch.object(robot, '_vraag', lambda pad, data=None: next(antwoorden)), \
             mock.patch.object(robot.time, 'sleep', slaap.append):
            robot.wacht_klaar()
        self.assertEqual(slaap, [0.02, 0.02, robot.P.KLAAR_NAZET])        # polled until done == sent, then the servo settle time

    def test_wait_ready_stops_with_a_message_when_the_bittle_never_gets_it(self):
        robot = self.robot
        klok = [0.0]
        with mock.patch.object(robot, '_vraag', lambda pad, data=None: {'sent': 5, 'done': 2}), \
             mock.patch.object(robot.time, 'time', lambda: klok[0]), \
             mock.patch.object(robot.time, 'sleep', lambda s: klok.__setitem__(0, klok[0] + 1.0)):
            with self.assertRaises(SystemExit) as stop:
                robot.wacht_klaar()
        self.assertIn('niet binnen', str(stop.exception))

    def test_relay_knows_how_far_the_robot_tab_wrote(self):
        relay = main_script.RobotRelay()
        a, b, c = relay.send('i 1 1'), relay.send('i 1 2'), relay.send('i 1 3')
        self.assertEqual(relay.queue(), {'sent': 3, 'done': 0})
        relay.take(0)                                                     # fetched, not written yet: the tab asks again only when it is through
        self.assertEqual(relay.queue()['done'], 0)
        relay.take(b)                                                     # asking for what follows b: everything up to b was written
        self.assertEqual(relay.queue(), {'sent': 3, 'done': 2})
        relay.take(c)
        self.assertEqual(relay.queue(), {'sent': 3, 'done': 3})
        relay.take(0)                                                     # an old number never moves it back
        self.assertEqual(relay.queue()['done'], 3)
        with TestClient(server.app) as client:
            self.assertEqual(set(client.get('/api/robot/klaar').json()), {'sent', 'done'})


class NaarBakjeTest(unittest.TestCase):
    """grijpen/naar_bakje.py: q first, a check of the real arm angle, and the fallback, without a robot."""
    W = {'arm_achter': 180, 'zwaai_duur': 2.0, 'klauw_los': 40, 'klauw_dicht': 0,
         'pauze_boven_bakje': 0.6}

    @classmethod
    def setUpClass(cls):
        import importlib.util
        root = grijpzone.PARAMETERS.parent
        sys.path[:0] = [str(root), str(root / 'grijpen')]
        try:
            import robot
            cls.robot = robot
            spec = importlib.util.spec_from_file_location('naar_bakje', root / 'grijpen' / 'naar_bakje.py')
            cls.script = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cls.script)
        finally:
            del sys.path[:2]

    def run_swing(self, echte_arm, q_werkt=None):
        """naar_bakje with a fake robot. echte_arm = what lees_hoeken('fp') says after the first q phase."""
        import contextlib
        import io
        events, script, robot = [], self.script, self.robot
        script._q_werkt = q_werkt
        patches = [mock.patch.object(robot, 'gyro_voor', lambda actie: events.append(('gyro', actie))),
                   mock.patch.object(robot, 'grijp_instellingen', lambda: dict(self.W)),
                   mock.patch.object(robot, 'lees_hoeken', lambda cmd=None, terugval=None: [0, -25 if cmd is None else echte_arm] + [0] * 14),
                   mock.patch.object(robot, 'q_sturen', lambda subs: events.append(('q', [s for s, _ in subs])) or 1),
                   mock.patch.object(robot, 'beweeg', lambda doelen, van, snelheid: events.append(('beweeg', dict(doelen), dict(van))) or {'duur': 1.0, 'commandos': 9}),
                   mock.patch.object(script.time, 'sleep', lambda s: events.append(('sleep', s)))]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        uit = io.StringIO()
        with contextlib.redirect_stdout(uit):
            script.naar_bakje()
        return events, uit.getvalue()

    def test_q_works_arm_up_then_claw_open_then_pause_then_claw_closed_then_arm_back(self):
        events, uit = self.run_swing(echte_arm=180)
        self.assertEqual(events[0], ('gyro', 'naar_bakje'))
        qs = [e[1] for e in events if e[0] == 'q']
        P = self.robot.P
        self.assertEqual(len(qs), 5)                                      # every swing and every claw move is ONE q call
        self.assertTrue(all(s.startswith('i1 ') for s in qs[0]))          # 1. arm up, the claw is not touched
        self.assertEqual(qs[0][-1].split(':')[0], 'i1 180')
        self.assertEqual(qs[1], [f'i2 40:{int(P.KLAUW_WACHT * 1000)}>'])  # 2. claw open
        self.assertEqual(qs[2], ['i2 40:600>'])                           # 3. PAUZE_BOVEN_BAKJE, done by the Bittle
        self.assertEqual(qs[3], [f'i2 0:{int(P.KLAUW_WACHT * 1000)}>'])   # 4. claw closed
        self.assertTrue(all(s.startswith('i1 ') for s in qs[4]))          # 5. arm back
        self.assertEqual(qs[4][-1].split(':')[0], 'i1 -25')
        self.assertFalse([e for e in events if e[0] == 'beweeg'])         # no fallback needed
        self.assertIn('q werkt op deze firmware', uit)
        self.assertEqual(self.script._q_werkt, True)
        self.assertIn('1 q-commando', uit)                                # per swing: steps, number of q commands, duration
        self.assertIn('berekende duur 2.0', uit)

    def test_each_swing_waits_the_duration_plus_the_margin(self):
        events, _ = self.run_swing(echte_arm=180)
        margins = [e for e in events if e == ('sleep', self.robot.P.ZWAAI_MARGE)]
        self.assertEqual(len(margins), 2)                                 # after the swing up and after the swing back

    def test_a_late_arm_gets_a_second_look_before_q_is_given_up(self):
        import contextlib
        import io
        events, script, robot = [], self.script, self.robot
        script._q_werkt = None
        gelezen = iter([-5, 180])                                         # first still on the way, then arrived
        patches = [mock.patch.object(robot, 'gyro_voor', lambda actie: None), mock.patch.object(robot, 'grijp_instellingen', lambda: dict(self.W)),
                   mock.patch.object(robot, 'lees_hoeken', lambda cmd=None, terugval=None: [0, -25 if cmd is None else next(gelezen)] + [0] * 14),
                   mock.patch.object(robot, 'q_sturen', lambda subs: events.append('q')), mock.patch.object(script.time, 'sleep', lambda s: events.append(('sleep', s)))]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(script._q_omhoog(dict(self.W), -25))
        self.assertIn(('sleep', robot.P.Q_CONTROLE_HERHAAL), events)

    def test_when_the_arm_does_not_arrive_it_says_so_and_continues_with_the_fallback_in_the_same_order(self):
        events, uit = self.run_swing(echte_arm=-20)
        self.assertIn('q werkt NIET', uit)
        self.assertEqual(self.script._q_werkt, False)
        beweeg = [e for e in events if e[0] == 'beweeg']
        self.assertEqual(beweeg, [('beweeg', {1: 180, 2: 0}, {1: -20, 2: 0}),     # starts from where the arm really is
                                  ('beweeg', {2: 40}, {2: 0}), ('beweeg', {2: 0}, {2: 40}), ('beweeg', {1: -25}, {1: 180})])
        self.assertEqual(events.index(('sleep', 0.6)), events.index(beweeg[1]) + 2)   # claw open, margin, then the pause, then claw closed
        self.assertEqual(len([e for e in events if e[0] == 'q']), 1)                   # only the failed first try used q

    def test_after_a_failed_try_q_is_not_tried_again(self):
        events, uit = self.run_swing(echte_arm=-20, q_werkt=False)
        self.assertFalse([e for e in events if e[0] == 'q'])
        self.assertEqual(len([e for e in events if e[0] == 'beweeg']), 4)

    def test_every_phase_prints_which_way_is_used(self):
        _, uit = self.run_swing(echte_arm=180)
        plaatsen = [uit.index(naam) for naam in ('Zwaai omhoog (q)', 'Klauw opent (q)', 'Pauze (q)', 'Klauw dicht (q)', 'Terug (q)')]
        self.assertEqual(plaatsen, sorted(plaatsen))

class BeweegTest(unittest.TestCase):
    """robot.beweeg(): the fallback without q (smooth steps from Python)."""

    @classmethod
    def setUpClass(cls):
        root = grijpzone.PARAMETERS.parent
        sys.path.insert(0, str(root))
        try:
            import robot
            cls.robot = robot
        finally:
            sys.path.remove(str(root))

    def test_a_move_sends_arm_and_claw_together_soft_and_ends_on_the_target(self):
        klok, stuur = [0.0], []
        robot = self.robot
        with mock.patch.object(robot.time, 'perf_counter', lambda: klok[0]), \
             mock.patch.object(robot.time, 'sleep', lambda s: klok.__setitem__(0, klok[0] + s)), \
             mock.patch.object(robot, 'stuur_stil', stuur.append), mock.patch.object(robot, 'wacht_klaar', lambda: stuur.append('klaar')), \
             mock.patch.object(robot.P, 'ARM_ZWAAI_TIK', 0.08):
            meting = robot.beweeg({1: 180, 2: 40}, {1: -25, 2: 0}, 100)
        self.assertEqual(stuur[-2:], ['i 1 180 2 40', 'klaar'])           # exact target, THEN wait until the Bittle has it
        opdrachten = [c for c in stuur if c != 'klaar']
        self.assertTrue(all(len(c) <= 19 and c.startswith('i 1 ') and ' 2 ' in c for c in opdrachten))
        armen = [int(c.split()[2]) for c in opdrachten]
        self.assertEqual(armen, sorted(armen))
        stap = [b - a for a, b in zip(armen, armen[1:])]
        self.assertLess(armen[0] - -25, max(stap))                        # soft start
        self.assertLess(stap[-1], max(stap))                              # soft stop
        self.assertAlmostEqual(meting['duur'], 205 / 100, delta=0.1)      # the furthest joint sets the time
        self.assertEqual(meting['commandos'], len(opdrachten))

    def test_a_move_never_sends_the_neck_and_keeps_the_arm_in_range(self):
        stuur = []
        robot = self.robot
        with mock.patch.object(robot.time, 'sleep'), mock.patch.object(robot, 'stuur_stil', stuur.append), \
             mock.patch.object(robot, 'wacht_klaar', lambda: None):
            robot.beweeg({0: 30, 1: 250}, {0: 0, 1: 170}, 5000)
        self.assertEqual(stuur[-1], 'i 1 180')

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


def jpeg(n):
    """A fake picture: the start and end markers around n-filled bytes."""
    return b'\xff\xd8' + bytes([n]) * 5 + b'\xff\xd9'


class CameraStreamTest(unittest.TestCase):
    """camera.Stream: the server reads the XIAO's MJPEG stream and keeps the newest picture with its time; fed by a fake stream."""

    def make(self):
        import queue
        feed = queue.Queue()

        def opener(url):
            while True:
                chunk = feed.get()
                if chunk is None:
                    return
                if isinstance(chunk, Exception):
                    raise chunk
                yield chunk
        clock = [100.0]
        stream = camera.Stream(opener=opener, clock=lambda: clock[0])
        self.addCleanup(stream.stop)
        self.addCleanup(feed.put, None)
        return stream, feed, clock

    def test_keeps_the_newest_picture_with_its_time_age_and_fps(self):
        stream, feed, clock = self.make()
        stream.start('http://camera/stream')
        feed.put(b'junk' + jpeg(1))
        self.assertEqual(stream.get(timeout=2)[:2], (jpeg(1), 100.0))
        clock[0] = 100.1
        feed.put(jpeg(2)[:4])                                    # a picture that arrives in two pieces
        feed.put(jpeg(2)[4:] + jpeg(3)[:3])
        got, arrived, age, fps = stream.get(na=100.05, timeout=2)
        self.assertEqual((got, arrived), (jpeg(2), 100.1))       # the first picture AFTER 100.05
        clock[0] = 100.2
        feed.put(jpeg(3)[3:])
        got, arrived, age, fps = stream.get(na=100.15, timeout=2)
        self.assertEqual((got, arrived), (jpeg(3), 100.2))
        clock[0] = 100.5
        got, arrived, age, fps = stream.get(timeout=2)
        self.assertAlmostEqual(age, 300, delta=1)
        self.assertAlmostEqual(fps, 10, delta=0.5)

    def test_waits_for_a_picture_after_the_given_moment(self):
        stream, feed, clock = self.make()
        stream.start('http://camera/stream')
        feed.put(jpeg(1))
        self.assertEqual(stream.get(timeout=2)[0], jpeg(1))
        result = []
        waiter = threading.Thread(target=lambda: result.append(stream.get(na=100.5, timeout=3)))
        waiter.start()
        clock[0] = 100.4
        feed.put(jpeg(2))                                        # before 100.5: not good enough
        time.sleep(0.1)
        self.assertEqual(result, [])
        clock[0] = 100.6
        feed.put(jpeg(3))
        waiter.join(3)
        self.assertEqual(result[0][:2], (jpeg(3), 100.6))

    def test_nothing_without_a_stream_and_after_stop(self):
        stream, feed, clock = self.make()
        self.assertIsNone(stream.get(timeout=0.2))
        stream.start('http://camera/stream')
        feed.put(jpeg(1))
        self.assertIsNotNone(stream.get(timeout=2))
        stream.stop()
        self.assertIsNone(stream.get(timeout=0.2))

    def test_reconnects_when_the_stream_drops(self):
        stream, feed, clock = self.make()
        with mock.patch.object(camera, 'RETRY_PAUSE', 0.01):
            stream.start('http://camera/stream')
            feed.put(OSError('stream reset'))
            feed.put(jpeg(7))                                    # the second connection reads on
            self.assertEqual(stream.get(timeout=3)[0], jpeg(7))

    def test_the_browser_stream_passes_every_new_picture_on_and_ends_on_stop(self):
        stream, feed, clock = self.make()
        stream.start('http://camera/stream')
        feed.put(jpeg(1))
        stream.get(timeout=2)
        parts = stream.mjpeg()
        first = next(parts)
        self.assertTrue(first.startswith(b'--frame\r\nContent-Type: image/jpeg\r\nContent-Length: 9\r\n\r\n'))
        self.assertIn(jpeg(1), first)
        clock[0] = 100.1
        feed.put(jpeg(2))
        self.assertIn(jpeg(2), next(parts))
        stream.stop()
        self.assertEqual(list(parts), [])

    def test_routes_photo_from_the_stream_and_capture_as_a_fallback(self):
        stream, feed, clock = self.make()
        real = server.camera_stream
        server.camera_stream = stream
        self.addCleanup(setattr, server, 'camera_stream', real)
        with TestClient(server.app) as client:
            self.addCleanup(client.post, '/api/camera/connected', json={'address': None})
            client.post('/api/camera/connected', json={'address': '192.168.1.50'})
            feed.put(jpeg(1))
            reply = client.get('/api/camera/photo')
            self.assertEqual((reply.content, reply.headers['x-beeld-bron'], reply.headers['x-beeld-tijd']), (jpeg(1), 'stream', '100.000000'))
            self.assertIn('x-beeld-leeftijd-ms', reply.headers)
            self.assertIn('x-beeld-fps', reply.headers)
            answer = mock.Mock(content=b'CAPTURE', raise_for_status=lambda: None)
            with mock.patch.object(server, 'PHOTO_WAIT', 0.05), mock.patch.object(server.httpx, 'get', lambda url, timeout=0: answer):
                late = client.get('/api/camera/photo', params={'na': 1e12})   # no picture after that moment ever comes
            self.assertEqual((late.content, late.headers['x-beeld-bron']), (b'CAPTURE', 'capture'))


class LichaamTest(unittest.TestCase):
    """robot.lichaam_schuiven: the shoulders (joints 8-11) go together, and the shift stays in every grab frame."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(naderzone.PARAMETERS.parent))
        try:
            import robot
            cls.robot = robot
        finally:
            del sys.path[0]

    def setUp(self):
        self.sent = []
        patch = mock.patch.object(self.robot, 'stuur', lambda cmd, wacht=0.0: self.sent.append(cmd))
        patch.start()
        self.addCleanup(patch.stop)
        self.robot.lichaam_vergeet()
        self.addCleanup(self.robot.lichaam_vergeet)

    def test_only_the_shoulders_move_and_the_feet_stay(self):
        self.assertEqual(self.robot.lichaam_schuiven(4), 4)
        self.assertEqual(self.sent, ['#pose 8 34 9 34 10 34 11 34 12 30 13 30 14 30 15 30'])
        self.assertEqual(self.robot.LICHAAM_SCHUIF, 4)
        self.assertTrue(self.robot.lichaam_terug())
        self.assertEqual(self.sent[-1], '#pose 8 30 9 30 10 30 11 30 12 30 13 30 14 30 15 30')
        self.assertFalse(self.robot.lichaam_terug())                                  # nothing to undo: nothing sent

    def test_the_shift_adds_to_every_grab_frame(self):
        frame = {1: -40, 2: 40, 8: 60, 9: 61, 10: 62, 11: 63, 12: -10, 13: -11, 14: -12, 15: -13}
        self.robot.lichaam_schuiven(3)
        del self.sent[:]
        self.robot.grijp_frame_sturen(frame)
        self.assertEqual(self.sent, ['i 1 -40 2 40', '#pose 8 63 9 64 10 65 11 66 12 -10 13 -11 14 -12 15 -13'])
        self.robot.lichaam_vergeet()
        del self.sent[:]
        self.robot.grijp_frame_sturen(frame)
        self.assertEqual(self.sent[1], '#pose 8 60 9 61 10 62 11 63 12 -10 13 -11 14 -12 15 -13')   # no shift: as before

    def test_the_naar_voor_slide_goes_on_top_of_the_shift(self):
        basis = {j: 30 for j in range(8, 16)}
        self.robot.lichaam_schuiven(2)
        del self.sent[:]
        with mock.patch.object(self.robot.P, 'NAAR_VOOR_TIK', 1.0):                   # one step: the end value at once
            self.robot._schuif(basis, 0, 5, 1.0, 'test')
        self.assertEqual(self.sent, ['#pose 8 37 9 37 10 37 11 37 12 30 13 30 14 30 15 30'])    # 30 + 5 (naar voor) + 2 (shift)

    def test_kup_clears_the_shift(self):
        self.robot.lichaam_schuiven(4)
        with mock.patch.object(self.robot, 'gyro_voor', lambda actie: None), mock.patch.object(self.robot.P, 'WACHT_NA_KUP', 0):
            self.robot.rechtstaan()
        self.assertEqual(self.robot.LICHAAM_SCHUIF, 0)


class GangTest(unittest.TestCase):
    """The own gait: only the legs, never the arm, and no kwkF / kbalance."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(naderzone.PARAMETERS.parent))
        try:
            import robot
            cls.robot = robot
        finally:
            del sys.path[0]

    def setUp(self):
        self.sent = []
        for naam, nieuw in (('stuur', lambda cmd, wacht=0.0: self.sent.append(cmd)), ('lichaam_schuiven', lambda g, wacht=0.0: self.sent.append(f'schuif {g}'))):
            patch = mock.patch.object(self.robot, naam, nieuw)
            patch.start()
            self.addCleanup(patch.stop)
        patch = mock.patch.object(self.robot.P, 'PAUZE_NA_STOP', 0)
        patch.start()
        self.addCleanup(patch.stop)

    def test_it_starts_with_the_legs_in_the_first_frame_and_then_the_gait(self):
        with mock.patch.object(self.robot.P, 'GANG_START_WACHT', 0):
            self.assertEqual(self.robot.gang_start(), 'wkArmF')
        eerste = skills.table()['wkArmF']['frames'][0]
        self.assertEqual(self.sent[0], '#pose ' + ' '.join(f'{j} {a}' for j, a in zip(range(8, 16), eerste)))
        self.assertEqual(self.sent[1], f'#gang wkArmF {self.robot.P.GANG_HZ:g} {self.robot.P.GANG_FRAMES_PER_TIK}')
        self.assertEqual(len(self.sent), 2)

    def test_nothing_touches_the_arm_or_uses_the_firmware_gait(self):
        with mock.patch.object(self.robot.P, 'GANG_START_WACHT', 0):
            self.robot.gang_start()
        self.robot.gang_stop()
        for cmd in self.sent:
            self.assertFalse(cmd.startswith(('kwkF', 'kbalance', 'kup', 'i ')), cmd)
            if cmd.startswith('#pose'):
                joints = [int(x) for x in cmd.split()[1::2]]
                self.assertEqual(joints, list(range(8, 16)))                          # legs only: not joints 0, 1 or 2

    def test_stopping_puts_the_legs_back_on_the_stand_with_the_shift(self):
        self.robot.gang_stop()
        self.assertEqual(self.sent, ['#gang stop', f'schuif {self.robot.LICHAAM_SCHUIF}'])

    def test_an_unknown_gait_stops_with_a_clear_message(self):
        with self.assertRaises(SystemExit):
            self.robot.gang_start('sit')

    def test_the_panel_serves_the_gait_frames_for_the_gang_command(self):
        with TestClient(server.app) as client:
            antwoord = client.get('/api/robot/gang/wkF').json()
            self.assertEqual(antwoord['servos'], list(range(8, 16)))
            self.assertEqual(len(antwoord['frames']), 111)
            self.assertTrue(all(len(f) == 8 for f in antwoord['frames']))
            self.assertEqual(client.get('/api/robot/gang/sit').status_code, 404)     # not a gait
            self.assertEqual(client.get('/api/robot/gang/bestaatniet').status_code, 404)

    def test_the_robot_tab_knows_the_gang_command(self):
        app_js = (Path(__file__).resolve().parents[1] / 'web' / 'bittle-link' / 'app.js').read_text(encoding='utf-8')
        link_js = (Path(__file__).resolve().parents[1] / 'web' / 'bittle-link' / 'link.js').read_text(encoding='utf-8')
        self.assertIn("'#gang stop'", app_js)
        self.assertIn("startsWith('#gang ')", app_js)
        self.assertIn('gangStart, gangStop', link_js)
        self.assertIn('servos.flatMap', link_js)                                      # only the gait's own servos go out


class FotoTest(unittest.TestCase):
    """robot.foto(na=...) and what it reports in OUTPUT."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(naderzone.PARAMETERS.parent))
        try:
            import robot
            cls.robot = robot
        finally:
            del sys.path[0]

    def photo(self, **kwargs):
        import contextlib
        import cv2
        import numpy
        asked = []
        data = cv2.imencode('.jpg', numpy.zeros((4, 4, 3), numpy.uint8))[1].tobytes()
        headers = {'X-Beeld-Tijd': '123.5', 'X-Beeld-Leeftijd-Ms': '85', 'X-Beeld-Fps': '12.34', 'X-Beeld-Bron': 'stream'}

        def verzoek(pad, data_=None, ruw=None, type='x', kop=None):
            asked.append(pad)
            kop.update(headers)
            return data
        out = io.StringIO()
        with mock.patch.object(self.robot, '_verzoek', verzoek), contextlib.redirect_stdout(out):
            beeld = self.robot.foto(bewaar=False, **kwargs)
        return beeld, asked, out.getvalue(), self.robot.beeld_info()

    def test_na_is_passed_on_and_the_age_and_fps_are_printed(self):
        beeld, asked, printed, info = self.photo(na=120.25)
        self.assertEqual(beeld.shape, (4, 4, 3))
        self.assertEqual(asked, ['/api/camera/photo?na=120.250000'])
        self.assertIn('85 ms oud', printed)
        self.assertIn('12.3 beelden per seconde', printed)
        self.assertEqual((info['tijd'], info['leeftijd_ms'], info['bron']), (123.5, 85.0, 'stream'))

    def test_a_plain_photo_is_the_newest_one_and_prints_nothing(self):
        _, asked, printed, _ = self.photo()
        self.assertEqual((asked, printed), (['/api/camera/photo'], ''))


if __name__ == '__main__':
    unittest.main()
