"""Checks for the Python scripts tab: the command relay to the Robot tab, the camera photo, the script list (NODIG,
docstring), running a chosen script and stopping it when a connection it needs drops. Right answers are by definition
of each part's contract."""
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

    def test_the_tab_lists_the_scripts_and_what_blocks_them(self):
        listing = self.c.get('/api/robot-scripts').json()['groups']
        ids = [s['id'] for g in listing for s in g['scripts']]
        self.assertEqual(ids, [s['id'] for g in main_script.list_scripts() for s in g['scripts']])
        self.assertNotIn('parameters.py', ids)
        self.assertFalse([i for i in ids if i.startswith('archive/')])
        if 'test_paneel.py' in ids:                       # the team's own test script, when it is there
            data = self.c.get('/api/main?script=test_paneel.py').json()
            self.assertEqual(data['blocked'], 'Eerst tabblad Robot > Connect Bittle')
            refused = self.c.post('/api/main/run', json={'script': 'test_paneel.py'})
            self.assertEqual(refused.status_code, 400)
            self.assertIn('Connect Bittle', refused.json()['detail'])
        unknown = self.c.post('/api/main/run', json={'script': '../server.py'})
        self.assertEqual(unknown.status_code, 400)


def make_root(files):
    """A temporary robot_scripts folder: {relative path: text}."""
    root = Path(tempfile.mkdtemp())
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding='utf-8')
    return root


class ListTest(unittest.TestCase):
    def test_scripts_are_grouped_per_folder_without_the_files_that_are_not_scripts(self):
        root = make_root({
            'parameters.py': 'X = 1', 'robot.py': '"""helper"""',
            'archive/v1/oud.py': '"""old"""', '__pycache__/x.py': '',
            'test_paneel.py': '"""Stuurt kup."""\nNODIG = ["robot"]\n',
            'kleur/kleur_live.py': '"""Kleuren."""\nNODIG = ["robot", "camera"]\n',
            'kleur/kleur_foto.py': '"""Foto."""\nNODIG = ["camera"]\n',
            'grijpen/grijp.py': '"""Grijpen."""\nNODIG = []\n',
        })
        groups = main_script.list_scripts(root)
        self.assertEqual([g['group'] for g in groups], ['robot_scripts', 'grijpen', 'kleur'])
        self.assertEqual([[s['name'] for s in g['scripts']] for g in groups],
                         [['test_paneel.py'], ['grijp.py'], ['kleur_foto.py', 'kleur_live.py']])

    def test_docstring_and_nodig_are_read_without_running_the_script(self):
        root = make_root({'a.py': '"""Doet iets.\n\nTweede regel."""\nNODIG = ["camera"]\nraise SystemExit("not run")\n',
                          'b.py': 'print("no docstring, no NODIG")\n', 'c.py': 'NODIG = ["robot", "wifi"]\n',
                          'd.py': 'def kapot(:\n'})
        by_name = {s['name']: s for g in main_script.list_scripts(root) for s in g['scripts']}
        self.assertEqual(by_name['a.py']['doc'], 'Doet iets.\n\nTweede regel.')
        self.assertEqual((by_name['a.py']['needs'], by_name['a.py']['warning']), (['camera'], ''))
        for naam in ('b.py', 'c.py', 'd.py'):             # unclear = both connections, with a warning
            self.assertEqual(by_name[naam]['needs'], ['robot', 'camera'], naam)
            self.assertTrue(by_name[naam]['warning'], naam)

    def test_only_listed_scripts_can_be_found(self):
        root = make_root({'ok.py': 'NODIG = []\n', 'archive/oud.py': 'NODIG = []\n', 'parameters.py': 'X = 1'})
        self.assertEqual(main_script.find_script('ok.py', root)['name'], 'ok.py')
        for bad in ('archive/oud.py', 'parameters.py', '../ok.py', 'bestaat_niet.py'):
            with self.assertRaises(ValueError, msg=bad):
                main_script.find_script(bad, root)

    def test_what_blocks_a_script(self):
        nothing = {'robot_connected': False, 'camera': None}
        both = {'robot_connected': True, 'camera': {'host': 'x'}}
        self.assertEqual(main_script.blocked_text(['robot'], nothing), 'Eerst tabblad Robot > Connect Bittle')
        self.assertEqual(main_script.blocked_text(['camera'], nothing), 'Eerst tabblad Camera > Connect')
        self.assertEqual(main_script.blocked_text([], nothing), '')
        self.assertEqual(main_script.blocked_text(['robot', 'camera'], both), '')
        self.assertEqual(main_script.blocked_text(['robot', 'camera'], {**both, 'camera': None}),
                         'Eerst tabblad Camera > Connect')
        self.assertEqual(main_script.blocked_text(['robot', 'camera'], nothing),
                         'Eerst tabblad Robot > Connect Bittle en eerst tabblad Camera > Connect')


class RunTest(unittest.TestCase):
    def connect(self, relay, robot=True, camera=True):
        relay.report(robot, 'ble')
        relay.camera = {'host': 'x', 'stream': 'x', 'control': 'x'} if camera else None

    def run_script(self, source, stop_after=None, robot=True, camera=True):
        root = make_root({'main.py': source})
        relay = main_script.RobotRelay()
        self.connect(relay, robot, camera)
        runner = main_script.MainScript(relay, root, sys.executable)
        runner.run('http://127.0.0.1:9', 'main.py')
        if stop_after is not None:
            time.sleep(stop_after)
            runner.stop()
        self.wait_until_ended(runner)
        return runner, relay

    def wait_until_ended(self, runner):
        deadline = time.time() + 20
        while (runner.running() or not runner.status()['lines'][-1]['text'].startswith('■')) and time.time() < deadline:
            time.sleep(.05)

    def test_output_is_kept_and_the_robot_stops_after(self):
        runner, relay = self.run_script('NODIG = []\nimport os\nprint("hallo")\nprint(os.environ["PANEEL_URL"])\n')
        texts = [line['text'] for line in runner.status()['lines']]
        self.assertEqual(texts[1:3], ['hallo', 'http://127.0.0.1:9'])
        self.assertEqual(runner.status()['exit_code'], 0)
        self.assertEqual(relay.take(0)[0][-1]['command'], main_script.STOP_COMMAND)

    def test_stop_ends_a_running_script(self):
        runner, relay = self.run_script('NODIG = []\nimport time\nprint("start", flush=True)\ntime.sleep(60)\n', stop_after=1)
        self.assertFalse(runner.running())
        self.assertIn('■ gestopt vanuit het bedieningspaneel', [line['text'] for line in runner.status()['lines']])
        self.assertEqual(relay.take(0)[0][-1]['command'], 'kbalance')

    def test_errors_show_in_the_output(self):
        runner, _ = self.run_script('NODIG = []\nraise SystemExit("De robot is niet verbonden")\n')
        texts = [line['text'] for line in runner.status()['lines']]
        self.assertIn('De robot is niet verbonden', texts)
        self.assertNotEqual(runner.status()['exit_code'], 0)

    def test_scripts_in_a_subfolder_can_import_the_helpers_in_robot_scripts(self):
        root = make_root({'parameters.py': 'GETAL = 7\n',
                          'kleur/een.py': 'NODIG = []\nimport parameters\nprint("getal", parameters.GETAL)\n'})
        runner = main_script.MainScript(main_script.RobotRelay(), root, sys.executable)
        runner.run('http://127.0.0.1:9', 'kleur/een.py')
        self.wait_until_ended(runner)
        self.assertIn('getal 7', [line['text'] for line in runner.status()['lines']])

    def test_run_is_refused_until_what_nodig_lists_is_connected(self):
        root = make_root({'r.py': 'NODIG = ["robot"]\n', 'c.py': 'NODIG = ["camera"]\n'})
        relay = main_script.RobotRelay()
        runner = main_script.MainScript(relay, root, sys.executable)
        with self.assertRaisesRegex(ValueError, 'Robot > Connect Bittle'):
            runner.run('http://127.0.0.1:9', 'r.py')
        self.connect(relay, robot=True, camera=False)
        with self.assertRaisesRegex(ValueError, 'Camera > Connect'):
            runner.run('http://127.0.0.1:9', 'c.py')
        self.assertFalse(runner.running())

    def test_a_dropped_connection_stops_the_script_and_sends_kbalance(self):
        root = make_root({'r.py': 'NODIG = ["robot"]\nimport time\nprint("bezig", flush=True)\ntime.sleep(60)\n',
                          'c.py': 'NODIG = ["camera"]\nimport time\nprint("bezig", flush=True)\ntime.sleep(60)\n'})
        for script, lose in (('r.py', 'robot'), ('c.py', 'camera')):
            relay = main_script.RobotRelay()
            self.connect(relay)
            runner = main_script.MainScript(relay, root, sys.executable)
            with mock.patch.object(main_script, 'WATCH_S', 0.05):
                runner.run('http://127.0.0.1:9', script)
                time.sleep(.5)
                self.assertTrue(runner.running())
                if lose == 'robot':
                    relay.report(False)
                else:
                    relay.camera = None
                self.wait_until_ended(runner)
            self.assertFalse(runner.running(), script)
            texts = [line['text'] for line in runner.status()['lines']]
            self.assertIn(f'■ verbinding met {lose} weg: script gestopt', texts)
            self.assertEqual(relay.take(0)[0][-1]['command'], 'kbalance')

    def test_a_connection_the_script_does_not_need_may_drop(self):
        root = make_root({'r.py': 'NODIG = ["robot"]\nimport time\ntime.sleep(1.5)\nprint("klaar")\n'})
        relay = main_script.RobotRelay()
        self.connect(relay)
        runner = main_script.MainScript(relay, root, sys.executable)
        with mock.patch.object(main_script, 'WATCH_S', 0.05):
            runner.run('http://127.0.0.1:9', 'r.py')
            relay.camera = None
            self.wait_until_ended(runner)
        self.assertIn('klaar', [line['text'] for line in runner.status()['lines']])
        self.assertEqual(runner.status()['exit_code'], 0)


if __name__ == '__main__':
    unittest.main()
