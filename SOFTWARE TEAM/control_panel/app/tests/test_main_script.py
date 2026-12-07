"""Checks for the Python scripts tab: the command relay to the Robot tab, the camera photo, running the main
algorithm, and the main algorithm's colour decision. Right answers are by definition of each part's contract."""
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import httpx
from fastapi.testclient import TestClient

import main_script
import server


class RelayTest(unittest.TestCase):
    def test_commands_reach_the_robot_tab_in_order(self):
        relay = main_script.RobotRelay()
        commands, last = relay.take(0)
        self.assertEqual((commands, last), ([], 0))
        relay.send('kup'); relay.send(' kwkF '); relay.send('i 2 40')
        commands, last = relay.take(0)
        self.assertEqual([c['command'] for c in commands], ['kup', 'kwkF', 'i 2 40'])
        self.assertEqual(relay.take(2)[0], [{'n': 3, 'command': 'i 2 40'}])

    def test_one_command_per_call(self):
        relay = main_script.RobotRelay()
        for bad in ('', '   ', 'kup\nkrest', 'x' * 200):
            with self.assertRaises(ValueError, msg=bad):
                relay.send(bad)

    def test_robot_counts_as_connected_only_while_its_tab_reports(self):
        relay = main_script.RobotRelay()
        self.assertFalse(relay.status()['robot_connected'])
        relay.report(True, 'ble')
        self.assertTrue(relay.status()['robot_connected'])
        relay.last_poll -= main_script.ROBOT_SEEN_S + 1  # the Robot tab was closed
        self.assertFalse(relay.status()['robot_connected'])


class EndpointTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = TestClient(server.app)
        cls.c = cls.context.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None, None, None)

    def setUp(self):
        server.relay.__init__()

    def test_script_commands_need_a_connected_robot(self):
        refused = self.c.post('/api/robot/send', json={'command': 'kup'})
        self.assertEqual(refused.status_code, 400)
        self.assertIn('Connect Bittle', refused.json()['detail'])
        self.c.post('/api/robot/state', json={'connected': True, 'transport': 'ble'})
        self.assertEqual(self.c.post('/api/robot/send', json={'command': 'kup'}).status_code, 200)
        self.assertEqual(self.c.get('/api/robot/outbox?after=0').json()['commands'], [{'n': 1, 'command': 'kup'}])

    def test_photo_comes_from_the_connected_camera_capture_address(self):
        refused = self.c.get('/api/camera/photo')
        self.assertEqual(refused.status_code, 400)
        self.assertIn('Camera tab', refused.json()['detail'])
        self.c.post('/api/camera/connected', json={'address': '172.20.10.12'})
        jpeg = b'\xff\xd8 fake jpeg \xff\xd9'
        reply = httpx.Response(200, content=jpeg, request=httpx.Request('GET', 'http://172.20.10.12/capture'))
        with mock.patch('server.httpx.get', return_value=reply) as get:
            photo = self.c.get('/api/camera/photo')
        # The single-photo address of the CameraWebServer firmware is /capture on port 80 (app_httpd.cpp).
        get.assert_called_once_with('http://172.20.10.12/capture', timeout=8)
        self.assertEqual((photo.status_code, photo.content, photo.headers['content-type']), (200, jpeg, 'image/jpeg'))
        self.c.post('/api/camera/connected', json={'address': None})
        self.assertIsNone(self.c.get('/api/main').json()['camera'])

    def test_the_tab_shows_the_main_algorithm(self):
        data = self.c.get('/api/main?source=true').json()
        self.assertEqual(data['file'], 'hoofdalgoritme.py')
        self.assertEqual(data['source'], main_script.MAIN_SCRIPT.read_text(encoding='utf-8'))


class RunTest(unittest.TestCase):
    def run_script(self, source, stop_after=None):
        folder = Path(tempfile.mkdtemp())
        (folder / 'main.py').write_text(source, encoding='utf-8')
        relay = main_script.RobotRelay()
        runner = main_script.MainScript(relay, folder / 'main.py', sys.executable)
        runner.run('http://127.0.0.1:9')
        if stop_after is not None:
            time.sleep(stop_after)
            runner.stop()
        deadline = time.time() + 20
        while (runner.running() or not runner.status()['lines'][-1]['text'].startswith('■')) and time.time() < deadline:
            time.sleep(.05)
        return runner, relay

    def test_output_is_kept_and_the_robot_stops_after(self):
        runner, relay = self.run_script('import os\nprint("hallo")\nprint(os.environ["PANEEL_URL"])\n')
        texts = [line['text'] for line in runner.status()['lines']]
        self.assertEqual(texts[1:3], ['hallo', 'http://127.0.0.1:9'])
        self.assertEqual(runner.status()['exit_code'], 0)
        self.assertEqual(relay.take(0)[0][-1]['command'], main_script.STOP_COMMAND)

    def test_stop_ends_a_running_script(self):
        runner, relay = self.run_script('import time\nprint("start", flush=True)\ntime.sleep(60)\n', stop_after=1)
        self.assertFalse(runner.running())
        self.assertIn('■ stopped from the control panel', [line['text'] for line in runner.status()['lines']])
        self.assertEqual(relay.take(0)[0][-1]['command'], 'kbalance')

    def test_errors_show_in_the_output(self):
        runner, _ = self.run_script('raise SystemExit("De robot is niet verbonden")\n')
        texts = [line['text'] for line in runner.status()['lines']]
        self.assertIn('De robot is niet verbonden', texts)
        self.assertNotEqual(runner.status()['exit_code'], 0)


class AlgorithmTest(unittest.TestCase):
    """The main algorithm turns toward the largest block: left of the margin turns left, by its own rule."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(main_script.ROBOT_SCRIPTS))
        import hoofdalgoritme
        cls.algorithm = hoofdalgoritme

    def test_a_red_block_on_the_left_is_the_one_to_turn_to(self):
        import numpy as np
        image = np.full((296, 400, 3), 200, np.uint8)       # light grey floor, CIF like the XIAO (parameters.py)
        image[120:180, 30:90] = (0, 0, 220)                  # red block (BGR) on the left
        image[130:150, 300:320] = (220, 60, 0)               # smaller blue block on the right
        block = self.algorithm.grootste_blokje(image)
        self.assertEqual(block['kleur'], 'rood')
        self.assertLess(block['x_afw'], -self.algorithm.P.MIDDEN_MARGE)

    def test_nothing_to_see_on_an_empty_floor(self):
        import numpy as np
        self.assertIsNone(self.algorithm.grootste_blokje(np.full((296, 400, 3), 200, np.uint8)))


if __name__ == '__main__':
    unittest.main()
