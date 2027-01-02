"""AprilTag navigation (robot_scripts/zoeken/naar_dropzone.py) without a robot: the decision, the detection on drawn pictures,
the printed PDF, and whole drives of a pretend robot between 7 tags on a 120 x 80 cm mat."""
import contextlib
import io
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[3] / 'robot_scripts'
for folder in (SCRIPTS, SCRIPTS / 'zoeken'):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

sys.path.append(str(Path(__file__).resolve().parents[2] / 'dev-tools'))

import cv2
import numpy as np

import naar_dropzone as nd
import opruimen
import parameters as P
import sim_opruimen
import sim_tags
import tags_printen
import zoek_ronde


def tag(number, x=0.5, width=60):
    return nd.Tag(number, x, width)


class DecisionTest(unittest.TestCase):
    def action(self, tags, goal, memory=nd.Geheugen()):
        decision, _ = nd.beslis(tags, goal, memory)
        return decision.toestand, decision.actie

    def test_goal_4_visible_between_3_and_5(self):
        for x, expected in ((0.2, ('UITLIJNEN', 'links')), (0.5, ('NADEREN', 'vooruit')), (0.8, ('UITLIJNEN', 'rechts'))):
            with self.subTest(x=x):
                self.assertEqual(self.action([tag(3, x - 0.15), tag(4, x), tag(5, x + 0.15)], 4), expected)

    def test_only_lower_numbers_turns_right(self):
        self.assertEqual(self.action([tag(2), tag(3)], 4), ('TAG_ZOEKEN', 'rechts'))

    def test_only_higher_numbers_turns_left(self):
        self.assertEqual(self.action([tag(5), tag(6)], 4), ('TAG_ZOEKEN', 'links'))

    def test_shortest_way_round_goes_past_the_last_number(self):
        self.assertEqual(self.action([tag(7)], 1), ('TAG_ZOEKEN', 'rechts'))
        self.assertEqual(self.action([tag(2), tag(3), tag(4), tag(5)], 1), ('TAG_ZOEKEN', 'links'))
        self.assertEqual(self.action([tag(1)], 7), ('TAG_ZOEKEN', 'links'))

    def test_no_tags_keeps_searching_on_the_last_side(self):
        self.assertEqual(self.action([], 4), ('TAG_ZOEKEN', 'rechts'))
        self.assertEqual(self.action([], 4, nd.Geheugen(kant='links')), ('TAG_ZOEKEN', 'links'))

    def test_arrives_after_three_wide_measurements_in_a_row(self):
        near, memory, seen = [tag(4, width=P.TAG_STOP_BREEDTE_PX + 5)], nd.Geheugen(), []
        for _ in range(3):
            decision, memory = nd.beslis(near, 4, memory)
            seen.append(decision.actie)
        self.assertEqual(seen, ['meten', 'meten', 'aangekomen'])

    def test_one_small_measurement_starts_the_count_again(self):
        near, memory = [tag(4, width=P.TAG_STOP_BREEDTE_PX)], nd.Geheugen(breed=2)
        _, memory = nd.beslis([tag(4, width=P.TAG_STOP_BREEDTE_PX - 10)], 4, memory)
        self.assertEqual(nd.beslis(near, 4, memory)[0].actie, 'meten')

    def test_goal_suddenly_lost_looks_again_before_turning(self):
        _, memory = nd.beslis([tag(4, x=0.45)], 4)
        seen = []
        for _ in range(P.TAG_KWIJT_BEELDEN):
            decision, memory = nd.beslis([], 4, memory)
            seen.append(decision.actie)
        self.assertEqual(seen, ['meten'] * (P.TAG_KWIJT_BEELDEN - 1) + ['links'])   # it was last left of the middle

    def test_another_tag_is_never_the_goal(self):
        for number in (1, 2, 3, 5, 6, 7):
            state, action = self.action([tag(number, width=600)], 4)
            self.assertEqual(state, 'RAND' if number in P.RANDTAGS else 'TAG_ZOEKEN')
            self.assertIn(action, ('links', 'rechts'))   # never towards it, never arrived

    def test_steps_get_small_close_by(self):
        far, _ = nd.beslis([tag(4, width=50)], 4)
        near, _ = nd.beslis([tag(4, width=P.TAG_STOP_BREEDTE_PX * 0.8)], 4)
        last, _ = nd.beslis([tag(4, width=P.TAG_STOP_BREEDTE_PX * 0.95)], 4)
        self.assertGreater(far.seconden, near.seconden)
        self.assertGreater(near.seconden, last.seconden)

    def test_the_slider_value_decides(self):
        near = [tag(4, width=120)]
        self.assertEqual(nd.beslis(near, 4, stop_px=100)[0].actie, 'meten')
        self.assertEqual(nd.beslis(near, 4, stop_px=160)[0].actie, 'vooruit')

    def test_turns_away_from_an_edge_that_is_close(self):
        big = P.RANDTAG_BREEDTE_PX
        self.assertEqual(self.action([tag(5, 0.3, big)], 4), ('RAND', 'rechts'))
        self.assertEqual(self.action([tag(5, 0.7, big)], 4), ('RAND', 'links'))
        self.assertEqual(self.action([tag(5, 0.7, big), tag(4, 0.5, 60)], 4), ('RAND', 'links'))   # not forward, although 4 is in the middle
        self.assertEqual(self.action([tag(5, 0.7, big - 1)], 4), ('TAG_ZOEKEN', 'links'))
        self.assertEqual(self.action([tag(5, 0.5, big - 20)], 5), ('NADEREN', 'vooruit'))          # now it is the goal
        self.assertEqual(self.action([tag(3, 0.7, 300)], 4)[0], 'TAG_ZOEKEN')                      # a dropzone is not an edge
        with mock.patch.object(P, 'RANDTAGS_AAN', False):
            self.assertEqual(self.action([tag(5, 0.7, big)], 4), ('TAG_ZOEKEN', 'links'))

    def test_keeps_turning_the_same_way_from_an_edge(self):
        decision, memory = nd.beslis([tag(6, 0.3, 200)], 1)
        self.assertEqual(decision.actie, 'rechts')
        for seen in ([], [tag(6, 0.7, 200)], [tag(2)]):   # tag 2 alone would say: left
            decision, memory = nd.beslis(seen, 1, memory)
            self.assertEqual(decision.actie, 'rechts')
        self.assertIsNone(nd.beslis([tag(1)], 1, memory)[1].weg)


def picture(number, cm, yaw=0, focal=395, size=(640, 480), sideways=0.0):
    """What a camera sees of an upright 10 cm tag: perspective, blur, noise and JPEG. focal 395 = a wide 78 degree lens at 640."""
    code = cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11), number, 400)
    sheet = cv2.copyMakeBorder(code, 80, 80, 80, 80, cv2.BORDER_CONSTANT, value=255)
    half, angle = P.TAG_GROOTTE_CM / 2 + P.TAG_RAND_CM, math.radians(yaw)
    corners = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        depth = cm + sx * half * math.sin(angle)
        corners.append((size[0] / 2 + focal * (sx * half * math.cos(angle) + sideways) / depth, size[1] / 2 + focal * sy * half / depth))
    source = np.float32([(0, 0), (560, 0), (560, 560), (0, 560)])
    # Draw 4x too big and shrink: far tags get the soft edges a real sensor gives.
    matrix = cv2.getPerspectiveTransform(source, np.float32(corners) * 4)
    big = np.full((size[1] * 4, size[0] * 4), 120, np.uint8)
    cv2.warpPerspective(sheet, matrix, (size[0] * 4, size[1] * 4), big, borderMode=cv2.BORDER_TRANSPARENT)
    small = cv2.GaussianBlur(cv2.resize(big, size, interpolation=cv2.INTER_AREA), (3, 3), 0.7).astype(float) * 0.75 + 20
    small += np.random.default_rng(number).normal(0, 4, small.shape)
    ok, jpeg = cv2.imencode('.jpg', np.clip(small, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return cv2.imdecode(jpeg, cv2.IMREAD_COLOR)


class DetectionTest(unittest.TestCase):
    def test_distances_and_angles(self):
        for cm in (25, 50, 100, 150):
            for yaw in (0, 30, 45) if cm < 150 else (0, 30):   # a 10 cm tag at 150 cm AND 45 degrees is too small for a wide lens
                with self.subTest(cm=cm, yaw=yaw):
                    found = nd.zoek_tags(picture(4, cm, yaw))
                    self.assertEqual([t.id for t in found], [4])
                    self.assertAlmostEqual(found[0].x, 0.5, delta=0.03)
                    self.assertAlmostEqual(found[0].breedte, 395 * 10 / cm, delta=395 * 10 / cm * 0.2)

    def test_every_number_and_the_side(self):
        for number in P.TAG_VOLGORDE:
            found = nd.zoek_tags(picture(number, 60, sideways=-15))
            self.assertEqual([t.id for t in found], [number])
            self.assertLess(found[0].x, 0.4)

    def test_a_number_outside_the_list_is_ignored(self):
        self.assertEqual(nd.zoek_tags(picture(20, 50)), [])

    def test_width_does_not_depend_on_the_resolution(self):
        wide = nd.zoek_tags(picture(3, 40))[0].breedte
        small = nd.zoek_tags(picture(3, 40, focal=197.5, size=(320, 240)))[0].breedte
        self.assertAlmostEqual(wide, small, delta=wide * 0.06)

    def test_an_empty_picture(self):
        self.assertEqual(nd.zoek_tags(np.full((480, 640, 3), 128, np.uint8)), [])


class PdfTest(unittest.TestCase):
    def test_every_page_has_the_right_tag_at_the_right_size(self):
        try:
            import pypdfium2
        except ImportError:
            self.skipTest('pypdfium2 is not installed (only needed for this check)')
        with tempfile.TemporaryDirectory() as folder:
            document = pypdfium2.PdfDocument(tags_printen.maak_pdf(str(Path(folder) / 'tags.pdf')))
            self.assertEqual(len(document), len(P.TAG_VOLGORDE))
            for page, number in zip(document, P.TAG_VOLGORDE):
                picture_ = page.render(scale=100 / 72).to_numpy()   # 100 dots per inch
                found = nd.zoek_tags(np.ascontiguousarray(picture_[:, :, :3]))
                self.assertEqual([t.id for t in found], [number])
                side = float(np.linalg.norm(found[0].hoeken[0] - found[0].hoeken[1])) / 100 * 2.54
                self.assertAlmostEqual(side, P.TAG_GROOTTE_CM, delta=0.1)
            document.close()


# Tag places on a 120 x 80 mat, seen from above with y pointing down: (x, y, direction the tag faces in degrees).
PLACES = {1: (15, 0, 90), 2: (45, 0, 90), 3: (75, 0, 90), 4: (105, 0, 90), 5: (120, 40, 180), 6: (60, 80, 270), 7: (0, 40, 0)}


class PretendRobot:
    """Stands in for robot.py: turns and walks like the numbers in parameters.py say and 'sees' tags from where it stands."""

    def __init__(self, x, y, heading, tags=PLACES, speed=1.0, broken_after=None):
        self.x, self.y, self.heading, self.tags, self.speed = x, y, heading, tags, speed
        self.sent, self.settings, self.clock, self.photos, self.broken_after = [], [], 1000.0, 0, broken_after
        self.width = 320

    def stuur(self, command, wait=0.0):
        self.sent.append(command)
        self.clock += wait

    def rechtstaan(self): self.stuur('kup', 2)

    def tag_instellingen(self): return {'stop_px': P.TAG_STOP_BREEDTE_PX}

    def tag_meting(self, _goal, _width): pass

    def gyro_voor(self, _action): self.clock += 0.3

    def start_lopen(self, command):
        self.stuur(command)
        self.gait, self.since = command, self.clock

    def stop_lopen(self):
        """Moves for as long as the gait really lasted: from its command to kbalance."""
        seconds = (self.clock - self.since) * self.speed
        self.stuur('kbalance', 0.8)
        if self.gait == 'kwkF':
            self.x += 16.8 * seconds * math.cos(math.radians(self.heading))
            self.y += 16.8 * seconds * math.sin(math.radians(self.heading))
        else:
            self.heading += 27 * seconds * (1 if self.gait == 'kvtR' else -1)   # y points down, so clockwise (right) is a growing angle

    def camera_instellen(self, **values):
        self.settings.append(values)
        self.width = 640 if values.get('framesize') == 10 else 320

    def foto(self, **_):
        self.photos += 1
        self.clock += 0.1
        if self.broken_after is not None and self.photos > self.broken_after:
            raise SystemExit('camera weg')
        return np.zeros((self.width * 3 // 4, self.width, 3), np.uint8)

    def toon_live(self, picture_): pass

    def look(self, _picture):
        seen = []
        for number, (tx, ty, facing) in self.tags.items():
            dx, dy = tx - self.x, ty - self.y
            bearing = (math.degrees(math.atan2(dy, dx)) - self.heading + 180) % 360 - 180
            slant = abs((math.degrees(math.atan2(-dy, -dx)) - facing + 180) % 360 - 180)
            if abs(bearing) < 28 and slant < 60:
                seen.append(nd.Tag(number, 0.5 + math.tan(math.radians(bearing)) * 554 / 640, 5540 / math.hypot(dx, dy)))
        return seen


class DriveTest(unittest.TestCase):
    def drive(self, robot, colour, dry=False):
        with mock.patch.object(nd, 'robot', robot), mock.patch.object(nd, 'zoek_tags', robot.look), \
                mock.patch.object(nd, 'teken', lambda picture_, *_: picture_), \
                mock.patch.object(nd.time, 'time', lambda: robot.clock), \
                mock.patch.object(nd.time, 'sleep', lambda s: setattr(robot, 'clock', robot.clock + s)), \
                contextlib.redirect_stdout(io.StringIO()) as self.output:
            return nd.naar_dropzone(colour, dry)

    def test_reaches_the_right_tag_from_every_direction(self):
        for colour, number in P.DROPZONE_TAG.items():
            for heading in range(0, 360, 45):
                for speed in (0.8, 1.2):   # the real speed is not measured yet
                    with self.subTest(colour=colour, heading=heading, speed=speed):
                        robot = PretendRobot(60, 50, heading, speed=speed)
                        self.assertTrue(self.drive(robot, colour), self.output.getvalue())
                        tx, ty, _ = PLACES[number]
                        distance = math.hypot(tx - robot.x, ty - robot.y)
                        self.assertLess(distance, 36)
                        self.assertGreater(distance, 25)
                        self.assertEqual(robot.sent[-1], 'kbalance')
                        self.assertEqual(robot.settings[-1], {'framesize': 6})   # back to the grabbing picture

    def test_a_missing_tag_stops_after_a_full_round(self):
        robot = PretendRobot(60, 50, 0, tags={n: place for n, place in PLACES.items() if n in (5, 6, 7)})
        self.assertFalse(self.drive(robot, 'rood'))
        self.assertEqual(robot.sent[-1], 'kbalance')
        self.assertNotIn('kwkF', robot.sent)

    def test_no_tags_at_all_turns_one_way_and_stops(self):
        robot = PretendRobot(60, 50, 0, tags={})
        self.assertFalse(self.drive(robot, 'rood'))
        self.assertGreaterEqual(robot.heading, 360)
        self.assertNotIn('kvtL', robot.sent)

    def test_time_limit(self):
        robot = PretendRobot(60, 50, -90, speed=0.0)   # the legs move but it stays where it is
        self.assertFalse(self.drive(robot, 'rood'))
        self.assertEqual(robot.sent[-1], 'kbalance')

    def test_losing_the_camera_stops_the_robot(self):
        robot = PretendRobot(60, 50, 0, broken_after=6)
        with self.assertRaises(SystemExit):
            self.drive(robot, 'rood')
        self.assertEqual(robot.sent[-1], 'kbalance')

    def test_ctrl_c_stops_the_robot(self):
        robot = PretendRobot(60, 50, 0)
        robot.stop_lopen = mock.Mock(side_effect=KeyboardInterrupt)   # while it walks or turns
        with self.assertRaises(KeyboardInterrupt):
            self.drive(robot, 'rood')
        self.assertEqual(robot.sent[-1], 'kbalance')

    def test_dry_run_sends_nothing(self):
        robot = PretendRobot(60, 50, 180)
        self.drive(robot, 'rood', dry=True)
        self.assertEqual(robot.sent, [])
        self.assertIn('[droog]', self.output.getvalue())

    def test_switched_off(self):
        robot = PretendRobot(60, 50, 0)
        with mock.patch.object(P, 'TAGS_AAN', False):
            self.assertFalse(self.drive(robot, 'rood'))
        self.assertEqual(robot.sent, [])


class UnloadTest(unittest.TestCase):
    def go(self, number, arrived=True, legen=None):
        self.legen = legen or mock.Mock()
        with mock.patch.object(nd, 'naar_tag', return_value=arrived), mock.patch.object(nd, 'omdraaien') as self.turn, \
                mock.patch.object(nd, '_veilig_stil') as self.still, mock.patch.dict(sys.modules, {'legen': mock.Mock(legen=self.legen)}), \
                contextlib.redirect_stdout(io.StringIO()):
            return nd.naar_tag_en_lossen(number)

    def test_empties_once_at_a_dropzone(self):
        self.assertTrue(self.go(2))
        self.legen.assert_called_once_with()
        self.turn.assert_called_once_with()
        self.still.assert_called()

    def test_not_arrived_or_an_edge_does_not_empty(self):
        for number, arrived in ((2, False), (5, True)):
            self.assertFalse(self.go(number, arrived))
            self.legen.assert_not_called()

    def test_a_failure_while_emptying_is_not_tried_again(self):
        with self.assertRaises(SystemExit):
            self.go(2, legen=mock.Mock(side_effect=SystemExit('weg')))
        self.legen.assert_called_once_with()
        self.still.assert_called()

    def test_without_turning(self):
        with mock.patch.object(P, 'TAG_LOSSEN_OMDRAAIEN', False):
            self.assertTrue(self.go(1))
        self.turn.assert_not_called()
        self.legen.assert_called_once_with()

    def test_colour_and_unknown_tag(self):
        with mock.patch.object(nd, 'naar_tag_en_lossen') as go:
            nd.naar_dropzone_en_lossen('rood')
        go.assert_called_once_with(2)
        with self.assertRaises(SystemExit):
            nd.naar_tag(20)

    def test_typing_ga_naar_tag_2(self):
        for answers, expected in ((['ga naar tag 2', 'n'], [2]), (['g', '9', '3', 'j', '4', 'n'], [3, 4])):
            with mock.patch.object(nd, 'naar_tag_en_lossen', return_value=True) as go, mock.patch.object(sys, 'argv', ['x']), \
                    mock.patch.object(nd.robot, 'controleer'), mock.patch.object(nd.robot, 'vraag', side_effect=answers), \
                    contextlib.redirect_stdout(io.StringIO()):
                nd.main()
            self.assertEqual([call.args[0] for call in go.call_args_list], expected)


class ScenarioTest(unittest.TestCase):
    """Every scenario of dev-tools/sim_tags.py once: whole drives on drawn pictures. For 20 times each, run that file."""

    def test_every_scenario(self):
        for name in sim_tags.SCENARIOS:
            with self.subTest(name=name):
                result = sim_tags.run((name, 1))
                self.assertEqual(result['wrong'], '', result['text'])


class CleanUpTest(unittest.TestCase):
    """zoeken/opruimen.py: tray full -> dropzone -> empty -> search on."""

    def go(self, rounds, arrived=True, clock=lambda: 0):
        """rounds = (bricks in the tray, why the search stopped) per search. Gives (result, emptied trays, steps away)."""
        tray, rounds, emptied = mock.Mock(BLOKJES_IN_BAKJE=0), iter(rounds), []

        def search(colour, overslaan, stop_na_ronde):
            self.assertEqual((colour, overslaan, stop_na_ronde), ('rood', nd.ligt_bij_dropzone, True))
            tray.BLOKJES_IN_BAKJE, reason = next(rounds)
            return tray.BLOKJES_IN_BAKJE, reason

        def ride(colour):
            self.assertEqual(colour, 'rood')
            if arrived:
                emptied.append(tray.BLOKJES_IN_BAKJE)
                tray.BLOKJES_IN_BAKJE = 0
            return arrived
        with mock.patch.object(opruimen, 'robot', tray), mock.patch.object(zoek_ronde, 'zoek_ronde', search), \
                mock.patch.object(nd, 'naar_dropzone_en_lossen', ride), mock.patch.object(nd, 'wandel_weg') as away, \
                mock.patch.object(opruimen.time, 'time', clock), contextlib.redirect_stdout(io.StringIO()):
            return opruimen.opruimen('rood'), emptied, away.call_count

    def test_ten_bricks_are_four_rides(self):
        full = (3, zoek_ronde.BAKJE_VOL)
        result, emptied, away = self.go([full, full, full, (1, zoek_ronde.RONDE_LEEG)])
        self.assertEqual((result, emptied, away), ((10, zoek_ronde.RONDE_LEEG), [3, 3, 3, 1], 3))

    def test_nothing_found_does_not_ride(self):
        self.assertEqual(self.go([(0, zoek_ronde.RONDE_LEEG)]), ((0, zoek_ronde.RONDE_LEEG), [], 0))

    def test_dropzone_not_reached_stops_and_keeps_the_bricks(self):
        (total, reason), emptied, away = self.go([(3, zoek_ronde.BAKJE_VOL)], arrived=False)
        self.assertEqual((total, emptied, away), (0, [], 0))
        self.assertIn('nog 3 blokje(s)', reason)

    def test_time_over_brings_the_last_bricks_and_stops(self):
        times = iter([0, P.OPRUIM_KLEUR_MAX_S])
        result, emptied, _ = self.go([(2, 'maximale tijd voorbij')], clock=lambda: next(times))
        self.assertEqual((result[0], emptied), (2, [2]))

    def search(self, seen, skip, stop=True, still=True, grabbed=True):
        """zoek_ronde() while the camera sees `seen`: (result, grabs, turns). still = ZOEK_ARM_STIL, grabbed = every grab succeeds."""
        tray = mock.Mock(BLOKJES_IN_BAKJE=0)

        def grab(_colour, arm):
            tray.BLOKJES_IN_BAKJE += grabbed
            return grabbed
        self.tray = tray
        clock = iter(range(0, 10 ** 6, 5))
        with mock.patch.object(zoek_ronde, 'robot', tray), mock.patch.object(zoek_ronde, '_kijk', return_value=seen), \
                mock.patch.object(P, 'ZOEK_ARM_STIL', still), mock.patch.object(zoek_ronde.time, 'time', lambda: next(clock)), \
                mock.patch.object(zoek_ronde.naderen, 'naderen_en_grijpen', side_effect=grab) as grabs, contextlib.redirect_stdout(io.StringIO()):
            turns = tray.draai_arm_stil if still else tray.draai_links
            return zoek_ronde.zoek_ronde('rood', skip, stop), grabs.call_count, turns.call_count

    def test_arm_still_takes_the_search_pose_only_at_the_start_and_after_a_grab(self):
        self.search(None, None)
        self.assertEqual(self.tray.zoekhouding.call_count, 1)
        self.assertEqual({name for name, _, _ in self.tray.method_calls}, {'zoekhouding', 'draai_arm_stil'})
        _, grabs, _ = self.search((.5, .5), None)
        self.assertEqual(self.tray.zoekhouding.call_count, 1 + grabs)

    def test_a_failed_grab_searches_on(self):
        _, grabs, turned = self.search((.5, .5), None, stop=False, grabbed=False)
        self.assertGreater(grabs, 1)
        self.assertEqual(turned, grabs)
        self.assertEqual(self.tray.zoekhouding.call_count, 1 + grabs)

    def test_arm_not_still_turns_as_before(self):
        _, _, turned = self.search(None, None, still=False)
        self.assertGreater(turned, 0)
        self.tray.zoekhouding.assert_not_called()          # _kijk (patched away here) takes it
        self.tray.draai_arm_stil.assert_not_called()

    def test_search_stops_after_one_empty_round_or_only_delivered_bricks(self):
        turns = math.ceil(P.ZOEKRONDE_VOL_S / P.ZOEKRONDE_DRAAI_S)
        for seen, skip in ((None, None), ((.5, .5), lambda colour, middle: True)):
            result, grabs, turned = self.search(seen, skip)
            self.assertEqual((result, grabs), ((0, zoek_ronde.RONDE_LEEG), 0))
            self.assertAlmostEqual(turned, turns, delta=1)

    def test_search_until_the_tray_is_full(self):
        for skip in (None, lambda colour, middle: False):
            self.assertEqual(self.search((.5, .5), skip), ((P.BAKJE_LEEG_NA, zoek_ronde.BAKJE_VOL), P.BAKJE_LEEG_NA, 0))

    def test_which_bricks_can_lie_in_the_dropzone(self):
        for brick, near, far, tag_at, cm, expected in ((0, 20, 40, 0, 60, True), (0, 5, 10, 0, 90, False), (0, 20, 40, 90, 80, False),
                                                       (-20, 10, 30, 40, 40, True), (0, 10, 60, 180, 60, False)):
            with self.subTest(brick=brick, tag=tag_at, cm=cm):
                self.assertEqual(nd.kan_in_dropzone_liggen(brick, near, far, tag_at, cm), expected)

    def test_lower_in_the_picture_is_closer(self):
        low, high = nd.blokje_cm(.9), nd.blokje_cm(.4)
        self.assertTrue(0 <= low[0] < low[1] < high[1] and low[0] < high[0])

    def test_a_whole_clean_up(self):
        result = sim_opruimen.run(1)
        self.assertEqual(result['wrong'], '', result['text'])
        self.assertGreater(result['delivered'], 0)


if __name__ == '__main__':
    unittest.main()
