"""Offline tests: synthetic HUD digits, survival decisions, and protected pauses."""
from pathlib import Path
import importlib.util
import json
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
import tempfile
import time

import numpy as np


ROOT = Path(__file__).resolve().parents[1]


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "outputs" / f"mumu-{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


zak = module("zak")
FULL = dict.fromkeys(zak.BARS, 80)


class ZakTests(unittest.TestCase):
    def setUp(self):
        self.b = zak.Battle({"round": 14, "lv": 67}, [(9, 60), (11, 61), (13, 64)])
        self.step(7, 57)

    def step(self, r, lv, hp=FULL, n=8, charge=False):
        for _ in range(n):
            reason = self.b.decide(r, lv, hp, charge)
            if reason:
                return reason
        return ""

    def test_round8_has_time(self):
        self.assertFalse(self.step(8, 57))
        self.assertFalse(self.step(8, 60))
        self.assertTrue(self.b.preferred_hit)
        self.assertFalse(self.step(9, 60))

    def test_near_miss(self):
        self.assertFalse(self.step(8, 60))
        self.assertFalse(self.step(9, 60))
        self.assertFalse(self.step(11, 60, n=40))
        self.assertTrue(self.b.pace_grace)
        self.assertFalse(self.step(11, 61))
        self.assertFalse(self.b.pace_grace)
        self.assertEqual(self.b.frozen("below_pace", 11, 61), "review")
        self.assertFalse(self.step(12, 61))

    def test_r8_missing_level_beats_adaptive_grace_and_revive(self):
        self.b.grace[9] = 2
        self.assertFalse(self.step(8, 59, FULL | {2: 0}, 30))
        self.assertFalse(self.step(9, 59, n=1))
        self.assertFalse(self.step(8, 59))
        self.assertEqual(self.step(9, 59, FULL | {2: 0}), "round8_below_60")
        self.assertEqual(self.b.frozen("round8_below_60", 9, 59), "restart")
        self.assertEqual(self.b.frozen("round8_below_60", 8, 59), "review")
        self.assertEqual(self.b.frozen("round8_below_60", None, None), "review")

    def test_round9_damage_does_not_rescue_round8(self):
        self.assertFalse(self.step(8, 59, n=70))
        self.assertEqual(self.step(9, 60), "round8_below_60")
        self.assertEqual(self.b.frozen("round8_below_60", 9, 60), "restart")

    def test_catch_up_expires(self):
        self.assertFalse(self.step(11, 60, n=50))
        self.assertEqual(self.step(12, 60), "below_pace")
        self.assertEqual(self.b.frozen("below_pace", 12, 60), "restart")
        self.assertEqual(self.b.frozen("below_pace", 12, 61), "review")

    def test_catch_up_does_not_override_danger(self):
        self.assertFalse(self.step(11, 60))
        self.assertEqual(self.step(11, 60, FULL | {3: 1, 7: 1}), "ally_bleed_risk")
        self.assertFalse(self.step(11, 60, FULL, 10, True))
        self.assertTrue(self.b.pace_grace)

    def test_close_final_stretch(self):
        self.assertFalse(self.step(13, 63, FULL | {2: 0}, 50))
        self.assertTrue(self.b.pace_grace)
        self.assertFalse(self.step(14, 66, FULL | {2: 0}, 80))
        self.assertEqual(self.step(14, 67, FULL | {2: 0}), "verify_goal")

    def test_round14_is_not_a_gate(self):
        self.assertFalse(self.step(14, 66))
        self.assertEqual(self.step(14, 67), "verify_goal")
        self.assertEqual(self.b.frozen("verify_goal", 14, 67), "goal")
        self.assertEqual(self.b.frozen("ally_low_hp", 14, 68), "goal")
        self.assertEqual(self.b.frozen("verify_goal", 14, 66), "review")
        self.assertEqual(self.b.frozen("verify_goal", None, 67), "review")

    def test_deadline(self):
        self.assertEqual(self.step(15, 67), "deadline")
        self.assertEqual(self.b.frozen("deadline", 15, 67), "restart")
        self.assertEqual(self.b.frozen("deadline", 14, 66), "review")

    def test_no_held_success(self):
        self.assertFalse(self.step(13, 67))
        self.assertFalse(self.step(14, None, n=2))
        self.assertFalse(self.step(14, 66))
        self.assertEqual(self.step(14, None, n=16), "hud_uncertain")

    def test_bleed(self):
        tiny = FULL | {3: 1, 7: 1}
        self.assertFalse(self.step(8, 60, tiny, 2))
        self.assertFalse(self.step(8, 60))
        self.assertEqual(self.step(8, 60, tiny), "ally_bleed_risk")

    def test_missing_tank(self):
        self.assertFalse(self.step(8, 60, FULL | {2: 0}, 40, True))
        self.assertEqual(self.b.down_round, 8)
        self.assertFalse(self.step(9, 60, FULL | {2: 0}, 9, True))
        self.assertFalse(self.step(9, 60))
        self.assertIsNone(self.b.down_round)
        self.assertFalse(self.step(9, 60, FULL | {2: 0}, 15, True))
        self.assertFalse(self.step(10, 62, FULL | {2: 0}, 30, True))
        self.assertFalse(self.step(11, 63, FULL, 5))
        self.assertTrue(self.b.tank_confirmed)

    def test_early_tank_loss(self):
        self.assertFalse(self.step(8, 60, FULL | {2: 0}, 40, True))
        self.assertFalse(self.step(9, 60, FULL | {2: 0}, 15, True))
        self.assertEqual(self.step(9, 60, FULL | {2: 0}, 12, True), "ally_no_revive_risk")

    def test_charged_early_tank_return(self):
        self.assertFalse(self.step(7, 58, FULL | {2: 0}, 20, True))
        self.assertFalse(self.step(8, 59, FULL | {2: 0}, 19, True))
        self.assertFalse(self.step(8, 59, FULL, 4, True))
        self.assertIsNone(self.b.down_round)

    def test_on_pace_slot7_jump_allows_tank_to_return(self):
        for r, seen in ((8, 22), (9, 18)):
            with self.subTest(r=r):
                self.setUp()
                down = FULL | {2: 0}
                self.assertFalse(self.step(r - 1, 60, down, 20, True))
                self.assertFalse(self.step(r, 60, down, seen, True))
                self.assertFalse(self.step(r, 60, down | {7: 0}, 7, True))
                self.assertTrue(self.b.waiting_for_seven)
                self.assertFalse(self.step(r, 60, FULL, 3, True))
                self.assertIsNone(self.b.down_round)
                self.assertFalse(self.b.waiting_for_seven)

    def test_slot7_jump_never_delays_charged_bleed(self):
        down = FULL | {2: 0}
        self.assertFalse(self.step(8, 60, down, 20, True))
        self.assertFalse(self.step(9, 60, down, 19, True))
        self.assertFalse(self.step(9, 60, down | {7: 0}, 8, True))
        self.assertEqual(self.step(9, 60, down | {7: 0}, 1, True), "ally_charged_bleed")

    def test_slot7_grace_requires_healthy_team_and_earlier_bar(self):
        down = FULL | {2: 0}
        self.assertFalse(self.step(8, 60, down, 20, True))
        self.assertFalse(self.step(9, 60, down, 18, True))
        self.assertEqual(self.step(9, 60, down | {3: 17, 7: 0}, 1, True), "ally_no_revive_risk")
        self.assertEqual(self.step(9, 60, down | {7: 17}, 1, True), "ally_no_revive_risk")
        self.assertEqual(self.step(9, 60, down | {7: 0}, 1, True), "ally_no_revive_risk")

    def test_slot7_jump_cannot_override_r8(self):
        down = FULL | {2: 0}
        self.assertFalse(self.step(7, 59, down, 20, True))
        self.assertFalse(self.step(8, 59, down, 18, True))
        self.assertEqual(self.step(8, 59, down | {7: 0}, 1, True), "ally_no_revive_risk")
        self.assertEqual(self.step(9, 60, down | {7: 0}, 3), "round8_below_60")

    def test_slot7_jump_straddles_revive_check(self):
        down = FULL | {2: 0}
        self.assertFalse(self.step(8, 60, down, 20, True))
        self.assertFalse(self.step(9, 60, down, 10, True))
        self.assertFalse(self.step(9, 60, down | {7: 0}, 7, True))
        self.assertTrue(self.b.waiting_for_seven)
        self.assertFalse(self.step(9, 60, FULL, 3, True))

    def test_slot7_no_charge_jump_is_bounded(self):
        down = FULL | {2: 0}
        self.assertFalse(self.step(8, 60, down, 20))
        self.assertFalse(self.step(9, 60, down, 60))
        self.assertEqual(self.step(9, 60, down | {7: 0}, 4), "ally_no_revive_risk")

    def test_no_extra_revive_grace_with_weak_ally(self):
        self.assertFalse(self.step(7, 58, FULL | {2: 0}, 30, True))
        self.assertEqual(self.step(8, 59, FULL | {2: 0, 1: 19}, 16, True), "ally_no_revive_risk")

    def test_charged_one_level_short_replays(self):
        self.assertFalse(self.step(8, 60))
        self.assertFalse(self.step(9, 60, {1: 80, 2: 43, 3: 56, 5: 0, 7: 80}, 15, True))
        self.assertFalse(self.b.pace_grace)
        self.assertFalse(self.step(11, 62))
        self.assertFalse(self.step(12, 63, FULL | {1: 0, 2: 0}, 30, True))
        self.assertFalse(self.step(13, 63, FULL | {1: 0, 2: 0}, 25, True))
        self.assertTrue(self.b.pace_grace)
        self.assertEqual(self.step(13, 63, FULL | {1: 0, 2: 0, 7: 1}, 20, True), "ally_bleed_risk")

    def test_revive_grace_and_urgent_wipe(self):
        self.assertFalse(self.step(8, 60, FULL | {2: 0}, 15))
        self.assertFalse(self.step(9, 60, FULL | {2: 0}, 9))
        self.assertFalse(self.step(9, 60, FULL))
        self.assertFalse(self.step(9, 60, FULL | {2: 0}, 15))
        self.assertEqual(self.step(9, 60, FULL | {2: 0, 3: 1, 7: 0}), "ally_bleed_risk")

    def test_missing_tank_round_boundary(self):
        self.assertFalse(self.step(8, 60, FULL | {2: 0}, 10))
        self.assertFalse(self.step(9, 60, FULL | {2: 0}, 6))
        self.assertEqual(self.b.down_round, 8)
        self.assertFalse(self.step(None, 60, FULL | {2: 0}, 6, True))
        self.assertFalse(self.step(9, 60))
        self.assertIsNone(self.b.down_round)

    def test_revive_required_once_at_11(self):
        self.assertFalse(self.step(10, 62, FULL | {2: 0}, 20, True))
        self.assertFalse(self.step(11, 63, FULL | {2: 0}, 10, True))
        self.assertFalse(self.step(11, 63, FULL, 3, True))
        self.assertTrue(self.b.tank_confirmed)
        self.assertFalse(self.step(11, 63, FULL | {2: 0}, 50, True))
        self.assertFalse(self.step(12, 63, FULL | {2: 0}, 50, True))
        self.assertFalse(self.step(13, 65, FULL | {2: 0}, 50, True))
        self.assertFalse(self.step(14, 66, FULL | {2: 0}, 50, True))
        self.assertEqual(self.step(14, 67, FULL | {2: 0}), "verify_goal")
        self.assertEqual(self.b.frozen("ally_revive_required", 12, 64), "review")

    def test_no_revive_at_11(self):
        self.assertFalse(self.step(10, 62, FULL | {2: 0}, 20))
        self.assertFalse(self.step(11, 63, FULL | {2: 0}, 25))
        self.assertEqual(self.step(11, 63, FULL | {2: 0}, 12), "ally_revive_required")

    def test_charged_revive_deadline(self):
        self.assertFalse(self.step(10, 62, FULL | {2: 0}, 20))
        self.assertEqual(self.step(11, 63, FULL | {2: 0}, 20, True), "ally_revive_required")

    def test_late_return(self):
        self.assertFalse(self.step(10, 62, FULL | {2: 0}, 20))
        self.assertFalse(self.step(11, 63, FULL | {2: 0}, 32))
        self.assertFalse(self.step(11, 63, FULL, 3))
        self.assertTrue(self.b.tank_confirmed)

    def test_slow_early_revive(self):
        self.assertFalse(self.step(7, 57, FULL | {2: 0}, 18))
        self.assertFalse(self.step(8, 59, FULL | {2: 0}, 19))
        self.assertFalse(self.step(8, 59, FULL, 3))
        self.assertIsNone(self.b.down_round)
        self.assertFalse(self.step(8, 60))
        self.assertFalse(self.step(9, 60))

    def test_already_alive_at_11(self):
        self.assertFalse(self.step(11, 62))
        self.assertTrue(self.b.tank_confirmed)
        self.assertFalse(self.step(12, 63, FULL | {2: 0}, 40, True))

    def test_late_bleed_still_urgent(self):
        self.assertFalse(self.step(12, 63, FULL | {2: 0}, 30, True))
        self.assertFalse(self.step(13, 65, FULL | {2: 0, 3: 0}, 10, True))
        self.assertFalse(self.step(13, 65, FULL | {2: 0}, 3, True))
        self.assertEqual(self.step(13, 65, FULL | {2: 0, 7: 1}, 16, True), "ally_charged_bleed")

    def test_r14_slot3_dash_spans_rounds(self):
        # Replay of the R14 LV65 restart at samples 2777-2783.
        self.assertFalse(self.step(12, 63, FULL | {2: 0}, 30))
        self.assertFalse(self.step(13, 65, FULL | {1: 5, 2: 0}, 25))
        self.assertFalse(self.step(13, 65, FULL | {1: 5, 2: 0, 3: 0}, 9, True))
        self.assertFalse(self.step(14, 65, {1: 5, 2: 48, 3: 0, 5: 82, 7: 82}, 2, True))
        self.assertFalse(self.step(14, 65, {1: 2, 2: 0, 3: 0, 5: 38, 7: 82}, 45, True))
        self.assertTrue(self.b.waiting_for_three)
        self.assertFalse(self.step(14, 66, FULL | {1: 2, 2: 0}, 5, True))
        self.assertFalse(self.b.waiting_for_three)
        self.assertEqual(self.step(14, 67, FULL | {1: 2, 2: 0}), "verify_goal")

    def test_r14_dash_cannot_hide_imminent_wipe(self):
        self.assertFalse(self.step(13, 65, FULL | {1: 0, 2: 0}, 20))
        hp = FULL | {1: 0, 2: 0, 3: 0}
        self.assertFalse(self.step(14, 65, hp, 30, True))
        self.assertIn(self.step(14, 65, hp | {7: 1}, 5, True), ("ally_low_hp", "ally_bleed_risk"))

    def test_r14_dash_does_not_delay_goal_or_deadline(self):
        hp = FULL | {1: 1, 2: 0, 3: 0}
        self.assertFalse(self.step(14, 66, hp, 50, True))
        self.assertEqual(self.step(14, 67, hp, 1, True), "verify_goal")
        self.assertEqual(self.step(15, 66, hp), "deadline")

    def test_wipe(self):
        self.assertEqual(self.step(9, 60, dict.fromkeys(FULL, 0)), "ally_low_hp")

    def test_opening_skill_covers_slot_five(self):
        self.assertFalse(self.step(10, 61, FULL | {1: 0, 2: 0}, 15))
        self.assertFalse(self.step(11, 61, {1: 6, 2: 0, 3: 53, 5: 2, 7: 82}, 7, True))
        self.assertFalse(self.step(11, 61, FULL | {1: 0}, 5))
        self.assertTrue(self.b.tank_confirmed)

    def test_slot_five_grace_is_brief(self):
        self.assertFalse(self.step(10, 61, FULL | {1: 0, 2: 0}, 15))
        self.assertEqual(self.step(11, 61, FULL | {1: 0, 2: 0, 5: 0}, 12), "ally_wipe_risk")

    def test_no_grace_if_bleeding(self):
        self.assertFalse(self.step(10, 61, FULL | {1: 0, 2: 0}, 15))
        self.assertEqual(self.step(11, 61, FULL | {1: 0, 2: 0, 5: 0, 7: 1}, 3), "ally_low_hp")

    def test_hud(self):
        lv = module("read-lv-template")
        reader = zak.Reader(ROOT, lv, module("read-round-template"))
        im = np.zeros((1280, 720, 3), dtype=np.uint8)
        fixtures = ROOT / "work" / "mumu_vision_probe"
        im[1165:1235, 135:265] = lv.read_image(fixtures / "round14_roi.png")
        im[1080:1135, 585:710] = lv.read_image(fixtures / "lv61_roi.png")
        self.assertEqual(reader.numbers(im), (14, None))
        im[25:80, 585:710] = lv.read_image(fixtures / "lv61_roi.png")
        im[25:80, 659:685] = lv.read_image(fixtures / "lv_probe_frame_roi.png")[:, 74:100]
        self.assertEqual(reader.numbers(im), (14, 67))
        im[25:80, 585:659] //= 3
        im[1165:1235, 135:265] //= 3
        self.assertEqual(reader.numbers(im), (14, 67))

    def test_separated_red_fragments_are_not_proof_of_survival(self):
        image = np.zeros((1280, 720, 3), dtype=np.uint8)
        image[618:628, 201:215] = (0, 48, 167)
        image[618:628, 239:249] = (0, 48, 167)
        self.assertEqual(zak.hp_widths(image)[1], 24)
        self.assertEqual(zak.hp_widths(image, contiguous=True)[1], 14)
        image[618:628, 172:194] = (0, 48, 167)
        self.assertEqual(zak.hp_widths(image, contiguous=True)[1], 22)

    def test_position_and_effects(self):
        im = np.zeros((1280, 720, 3), dtype=np.uint8)
        im[737:747, 328:407] = (62, 52, 153)
        self.assertGreater(zak.hp_widths(im)[7], 65)
        im.fill(0)
        im[537:546, 351:430] = (0, 48, 167)
        self.assertLess(zak.hp_widths(im)[7], 10)
        im[539:545, 330:342] = (180, 0, 96)
        self.assertGreater(zak.hp_widths(im)[7], 65)
        self.assertEqual(zak.scene(im), "unknown")

    def test_death_dance_tinted_hp_requires_an_aligned_bar(self):
        im = np.zeros((1280, 720, 3), dtype=np.uint8)
        im[738:748, 331:411] = (117, 59, 151)
        im[738:748, 360:362] = (134, 57, 162)
        self.assertLess(zak.hp_widths(im)[7], 10)
        im[445:500, 331:384] = (213, 79, 221)
        self.assertGreaterEqual(zak.hp_widths(im)[7], 72)
        im[738:748, 331:411] = 0
        self.assertLess(zak.hp_widths(im)[7], 10)
        im[738:748, 350:410] = (117, 59, 151)
        self.assertLess(zak.hp_widths(im)[7], 10)
        im[725:753, 320:412] = (117, 59, 151)
        self.assertLess(zak.hp_widths(im)[7], 10)

    def test_r14_tinted_bar_does_not_waive_bleed_or_goal_checks(self):
        hp = FULL | {1: 0, 2: 0, 3: 0}
        self.assertFalse(self.step(13, 66, FULL | {1: 0, 2: 0}, 30))
        self.assertFalse(self.step(14, 66, hp, 18, True))
        im = np.zeros((1280, 720, 3), dtype=np.uint8)
        im[445:500, 331:384] = (213, 79, 221)
        im[738:748, 331:411] = (117, 59, 151)
        hp[7] = zak.hp_widths(im)[7]
        self.assertFalse(self.step(14, 66, hp, 7, True))
        self.assertTrue(self.b.waiting_for_three)
        self.assertEqual(self.step(14, 67, hp, 1, True), "verify_goal")
        im[738:748, 332:411] = 0
        hp[7] = zak.hp_widths(im)[7]
        self.assertIn(self.step(14, 66, hp, 5, True), ("ally_low_hp", "ally_bleed_risk"))

    def test_stream_renewal(self):
        runner = module("rule-runner")
        with tempfile.TemporaryDirectory() as folder:
            src = runner.StreamFrameSource(SimpleNamespace(zak_stream=True), Path(folder))
            attempts = []

            def connect():
                attempts.append(1)
                if len(attempts) == 1:
                    src.frames.put((time.perf_counter() - 10, b"stale"))
                    src.stream_ended.set()
                else:
                    src.frames.put((time.perf_counter(), b"current"))

            src.ensure_started = connect
            self.assertEqual(src.next_frame(.5), b"current")
            self.assertEqual(len(attempts), 2)

    def test_dash_after_frontline_loss(self):
        im = np.zeros((1280, 720, 3), dtype=np.uint8)
        im[706:716, 486:566] = (0, 49, 166)
        im[712:721, 465:474] = (0, 95, 55)
        self.assertGreater(zak.hp_widths(im)[3], 65)
        hp = FULL | {1: 0, 2: 0}
        self.assertFalse(self.step(13, 65, hp, 20))
        self.assertFalse(self.step(13, 65, hp | {3: 0}, 7))
        self.assertFalse(self.step(13, 65, hp))
        self.assertEqual(self.step(13, 65, hp | {3: 1}, 10), "ally_bleed_risk")


class PaceMemoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "work").mkdir()
        self.args = SimpleNamespace(root=str(self.root), rules_config=self.root / "rules.json",
                                    formation_config=self.root / "formation.json",
                                    dry_run=False, zak_pause_round=None)
        self.args.formation_config.write_text("{}")
        self.rules = dict(boss="zak", mode="zak", adaptive_pace=True,
                          final_goal={"round": 14, "lv": 67},
                          level_gates=[[9, 60], [11, 61], [13, 64]])
        self.args.rules_config.write_text(json.dumps(self.rules))
        self.api = module("rule-runner")
        self.memory = self.fresh().memory

    def fresh(self):
        return zak.new_battle(self.args, self.api)

    def seed(self, n=8):
        for i in range(n):
            gain = 2 if i % 3 == 0 else 1
            rounds = {12: [62, 63], 13: [63, 63+gain], 14: [63+gain, 65]}
            self.memory.learn(str(i), rounds, "deadline", 15, 66)

    def test_bounded_learning_and_rollback(self):
        self.seed(7)
        self.assertEqual(self.fresh().grace[13], 1)
        self.seed(8)
        self.assertEqual(self.fresh().grace, {11: 1, 13: 2})
        for i in range(3):
            self.memory.learn("miss"+str(i), {12: [61, 62], 13: [62, 63], 14: [63, 63]},
                              "deadline", 15, 63)
        self.assertEqual(self.fresh().grace[13], 1)
        self.seed(40)
        self.assertEqual(len(self.fresh().memory.rows[13]), 24)
        self.assertEqual(self.fresh().grace[13], 2)

    def test_no_counterfactual_loss_or_double_count(self):
        partial = {12: [61, 62], 13: [62, 62]}
        self.memory.learn("early", partial, "below_pace", 13, 62)
        self.memory.learn("early", partial, "below_pace", 13, 62)
        self.memory.learn("uncertain", partial, "hud_uncertain", 9, 57)
        self.memory.learn("handover", partial, "external_scene", 9, 57)
        self.assertEqual(self.fresh().memory.attempts, 1)
        self.assertFalse(self.fresh().memory.rows[13])
        partial[14] = [61, 62]
        self.memory.learn("bad", partial, "ally_low_hp", 14, 62)
        self.assertFalse(self.fresh().memory.rows[13])

    def test_guards_and_deadline_win(self):
        self.seed()
        battle = self.fresh()
        for _ in range(20):
            self.assertFalse(battle.decide(13, 62, FULL))
        self.assertTrue(battle.pace_grace)
        for _ in range(4):
            reason = battle.decide(13, 62, FULL | {3: 1, 7: 1})
        self.assertEqual(reason, "ally_bleed_risk")
        self.assertEqual(battle.decide(14, 67, FULL), "verify_goal")
        self.assertEqual(battle.frozen("verify_goal", 14, 67), "goal")
        self.assertNotEqual(battle.frozen("verify_goal", 15, 67), "goal")
        battle = self.fresh()
        for _ in range(8):
            self.assertFalse(battle.decide(8, 59, FULL))
        for _ in range(2):
            reason = battle.decide(9, 59, FULL)
        self.assertEqual(reason, "round8_below_60")
        self.assertFalse(battle.pace_grace)

    def test_tank_and_hard_gate_are_fixed(self):
        self.seed()
        battle = self.fresh()
        battle.grace[11] = 2
        for _ in range(40):
            reason = battle.decide(11, 59, FULL | {2: 0})
        self.assertEqual(reason, "ally_revive_required")
        self.assertNotIn(9, battle.grace)

    def test_profile_isolation_and_opt_out(self):
        self.seed()
        self.args.formation_config.write_text('{"roles":{"A":"right"}}')
        self.assertEqual(self.fresh().grace[13], 1)
        self.args.dry_run = True
        self.assertIsNone(self.fresh().memory)
        self.args.dry_run = False
        self.rules["adaptive_pace"] = False
        self.args.rules_config.write_text(json.dumps(self.rules))
        self.assertIsNone(self.fresh().memory)

    def test_invalid_file_falls_back_to_baseline(self):
        self.seed()
        state = json.loads(self.memory.path.read_text())
        state["rounds"]["13"] = ""
        self.memory.path.write_text(json.dumps(state))
        self.assertEqual(self.fresh().memory.rows[13], [])
        self.memory.path.write_text("broken")
        self.assertEqual(self.fresh().grace[13], 1)

    def test_custom_rounds_and_goal_replace_fixed_slots(self):
        self.rules.update(pause_on_last_gate=True, level_gates=[[12, 63], [5, 47], [9, 61], [13, 0]])
        self.args.rules_config.write_text(json.dumps(self.rules))
        battle = self.fresh()
        self.assertEqual((battle.target, battle.level, battle.grace), (12, 63, {5: 1, 9: 1}))
        for i in range(8):
            battle.memory.learn(str(i), {4: [44, 45], 5: [46, 48], 6: [48, 50]}, "goal", 12, 63)
        self.assertEqual(self.fresh().grace, {5: 2, 9: 1})
        for _ in range(10):
            self.assertFalse(battle.decide(9, 60, FULL))
        self.assertTrue(battle.pace_grace)
        self.assertFalse(battle.decide(12, 62, FULL))
        self.assertEqual(battle.decide(12, 63, FULL), "verify_goal")
        self.assertEqual(battle.frozen("verify_goal", 12, 63), "goal")
        self.assertEqual(battle.frozen("verify_goal", 13, 64), "review")
        self.rules.update(level_gates=[[5, 47], [15, 68]])
        self.args.rules_config.write_text(json.dumps(self.rules))
        self.assertEqual(self.fresh().grace, {5: 1})
        self.assertEqual(self.fresh().decide(15, 68, FULL), "verify_goal")

    def test_optional_round8_guard_and_early_pause(self):
        for target, required, expected in ((9, True, "round8_below_60"), (9, False, "verify_goal"),
                                           (8, True, "verify_goal"), (4, False, "verify_goal")):
            self.rules.update(pause_on_last_gate=True, level_gates=[[target, 59]],
                              required_goal={"round": 8, "lv": 60} if required else None)
            self.args.rules_config.write_text(json.dumps(self.rules))
            battle = self.fresh()
            self.assertIsNone(battle.memory)
            for _ in range(3):
                battle.decide(target - 1, 58, FULL)
            for _ in range(2):
                decision = battle.decide(target, 59, FULL)
            self.assertEqual(decision, expected)
            self.assertEqual(battle.frozen(decision, target, 59), "goal" if expected == "verify_goal" else "restart")


class ProfilePauseTests(unittest.TestCase):
    def simulate(self, *, phone=False, red=False, alive=5, hud=(12, 63), first="battle", dry=False):
        runner = module("rule-runner")
        ctx = runner.RuleContext(mode="all_allies_survive" if red else "classic",
                                 final_goal_round=12, final_goal_lv=63)
        slots = ["left", "center", "right", "grid5", "bottom"]
        formation = dict(zip("ABCDE", slots))
        def bars(n):
            return {"slots": {s: {"red_hp_rows": 5} for s in slots[:n]}}
        state = dict(round=12, effective_lv=63, sample=2, restart_count=1,
                     formation=formation, characters=bars(5))
        args = SimpleNamespace(device_kind="usb" if phone else "emulator", dry_run=dry)
        source = Mock()
        raw = np.zeros((1280, 720, 3), dtype=np.uint8)
        source.tap.return_value = raw
        source.next_frame.return_value = raw.tobytes() if phone else runner.cv2.imencode(".png", raw)[1].tobytes()
        clock = iter(i * .1 for i in range(1000))
        scenes = ([] if phone else [first]) + ["menu"] * 64
        with (tempfile.TemporaryDirectory() as folder,
              patch.object(zak, "check_game", return_value=(720, 1280)),
              patch.object(zak, "scene", side_effect=scenes),
              patch.object(zak.time, "monotonic", side_effect=lambda: next(clock)),
              patch.object(runner, "tap") as tap, patch("builtins.print")):
            reader, vision = Mock(), Mock()
            reader.numbers.return_value = hud
            vision.character_metrics.return_value = bars(alive)
            runner.pause_at_goal(args, ctx, state, source, Path(folder), zak, reader, vision)
            if first != "battle" or dry:
                tap.assert_not_called()
                source.tap.assert_not_called()
            elif phone:
                source.tap.assert_called_once_with(runner.TAP_PAUSE)
                tap.assert_not_called()
            else:
                tap.assert_called_once_with(args, *runner.TAP_PAUSE)
            path = Path(folder) / "pause-result.json"
            return json.loads(path.read_text()) if path.exists() else None

    def test_verified_goal_and_survival(self):
        for phone in (False, True):
            for red in (False, True):
                result = self.simulate(phone=phone, red=red, alive=5 if red else 1)
                self.assertEqual((result["status"], result["paused"]), ("goal", True))
                result = self.simulate(phone=phone, red=red, alive=4 if red else 0)
                self.assertEqual((result["status"], result["paused"]), ("review", True))

    def test_never_retry_or_resume_an_uncertain_pause(self):
        for hud in ((13, 64), (12, 62), (None, None)):
            self.assertEqual(self.simulate(hud=hud)["status"], "review")
        self.assertFalse(self.simulate(first="menu")["paused"])
        self.assertIsNone(self.simulate(dry=True))

    def test_lost_tap_ack_is_never_replayed(self):
        runner = module("rule-runner")
        args = SimpleNamespace(adb="offline", serial="emulator-5554", skip_connect=True)
        failed = SimpleNamespace(returncode=1, stdout="", stderr="device offline")
        with patch.object(runner, "run", return_value=failed) as run:
            with self.assertRaises(RuntimeError):
                runner.tap(args, *runner.TAP_PAUSE)
            run.assert_called_once()


class BriefTests(unittest.TestCase):
    def test_resume_counts_shared_attempt_once(self):
        def row(n, r, lv, action, reason=""):
            return dict(scene="menu" if action == "goal" else "battle", round=r,
                        effective_lv=lv, preferred_hit=False, restart_count=n,
                        action=action, reason=reason)

        brief = module("run-summary").zak_brief
        self.assertEqual(brief([[]]), "Zak: no battle readings")
        self.assertIn("R12:1 best_R12:63", brief([[dict(row(0, 12, 63, "goal"), target_round=12)]]))
        first = [row(0, 8, 60, "continue"), row(0, 9, 60, "pause", "ally_low_hp"),
                 row(1, 9, 57, "pause", "below_pace")]
        second = [row(0, 9, 57, "pause", "below_pace"), row(1, 9, 58, "catch_up"),
                  row(1, 13, 63, "catch_up"), row(1, 14, 65, "continue"),
                  row(1, 15, 68, "pause", "deadline"), row(2, 14, 67, "goal")]
        self.assertEqual(brief([first, second]),
                         "Zak n=4 R8>=60:1 R14:2 best_R14:67 catch_up:1 pace:1 risk:1 goals:1")


class EmulatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runner = module("rule-runner")

    def test_auto_excludes_phone_and_never_picks_between_emulators(self):
        phones = [("ABC123", "device"), ("192.168.1.18:5555", "device"),
                  ("127.0.0.1:62001", "offline")]
        for entries in (phones, phones + [("emulator-5554", "device"), ("127.0.0.1:5555", "device")]):
            with self.assertRaisesRegex(RuntimeError, "emulator"):
                self.runner.select_emulator("auto", entries)
        entries = phones + [("emulator-5554", "device")]
        self.assertEqual(self.runner.select_emulator("auto", entries), "emulator-5554")
        with self.assertRaises(RuntimeError):
            self.runner.select_emulator("127.0.0.1:62001", entries)

    def test_reject_remote_or_malformed_before_connect(self):
        for target in ("phone", "192.168.0.1:5555", "127.0.0.1:65536", "localhost:0",
                       "-d", "emulator-99999", "127.0.0.1:5555/input", "127.0.0.1:5555\n"):
            with self.subTest(target=target), patch.object(self.runner, "run") as call:
                with self.assertRaises(ValueError):
                    self.runner.bind_emulator(SimpleNamespace(adb="adb", serial=target))
                call.assert_not_called()

    def test_explicit_endpoint_connects_once_and_stays_pinned(self):
        args = SimpleNamespace(adb="adb", serial="127.0.0.1:16384")
        with patch.object(self.runner, "run", return_value=SimpleNamespace(returncode=0)) as call, \
             patch.object(self.runner, "adb_devices", side_effect=[[], [(args.serial, "device")]]):
            self.runner.bind_emulator(args)
            self.runner.ensure_device(args)
            call.assert_called_once_with(["adb", "connect", args.serial], timeout=5)
            self.assertTrue(args.skip_connect)

    def test_legacy_android_and_display_override(self):
        args = SimpleNamespace(adb="adb", serial="emulator-5556")
        for label in ("mResumedActivity:", "topResumedActivity=", "ResumedActivity:"):
            output = ("Physical size: 1440x2560\nOverride size: 1080x1920\n"
                      + label + " ActivityRecord{abc u0 com.habby.souls/.Main t24}")
            with patch.object(zak.subprocess, "check_output", return_value=output) as read:
                self.assertEqual(zak.check_game(args), (1080, 1920))
                self.assertEqual(read.call_args.args[0][:3], ["adb", "-s", args.serial])

    def test_block_bad_display_and_stale_foreground(self):
        args = SimpleNamespace(adb="adb", serial="127.0.0.1:62001")
        game = "topResumedActivity=ActivityRecord{abc u0 com.habby.souls/.Main}"
        for text in ("Physical size: 1280x720\n"+game, "Physical size: 1080x2400\n"+game,
                     "Physical size: 720x1280\n"+game+"\nResumedActivity: ActivityRecord{u0 other/.App}",
                     "Physical size: 720x1280\n", game):
            with patch.object(zak.subprocess, "check_output", return_value=text):
                with self.assertRaises(RuntimeError):
                    zak.check_game(args)

    def test_scaled_taps(self):
        for size, point in [((540, 960), (480, 911)), ((720, 1280), (640, 1215)),
                            ((1080, 1920), (960, 1822)), ((1440, 2560), (1280, 2430))]:
            self.assertEqual(zak.device_point(size, (640, 1215)), point)

    def test_saves_history_per_device(self):
        self.assertEqual(zak.history_name("127.0.0.1:5555"), "zak-pace-r8.json")
        self.assertNotEqual(zak.history_name("127.0.0.1:16384"), zak.history_name("emulator-5554"))
        self.assertNotIn(":", zak.history_name("127.0.0.1:62001"))

    def test_probe_never_taps_or_learns(self):
        api = Mock()
        args = SimpleNamespace(adb="adb", serial="emulator-5554", analysis_fps=1)
        src = api.StreamFrameSource.return_value
        src.next_frame.return_value = bytes(720 * 1280 * 3)
        with patch.object(zak, "check_game", return_value=(1080, 1920)), \
             patch.object(zak, "scene", side_effect=["unknown", "zak_prep", "zak_prep"]), \
             patch.object(zak, "new_battle") as new:
            report = zak.probe_emulator(api, args, ROOT)
        self.assertEqual(report, {"serial": "emulator-5554", "width": 1080, "height": 1920,
                                  "scene": "zak_prep"})
        api.bind_emulator.assert_called_once_with(args)
        src.stop.assert_called_once()
        api.tap.assert_not_called()
        new.assert_not_called()

    def test_block_retry_after_uncertain_input(self):
        args = SimpleNamespace(adb="adb", serial="emulator-5556", zak_stream=True, skip_connect=True)
        failed = SimpleNamespace(returncode=1, stdout="", stderr="device offline")
        with patch.object(self.runner, "run", return_value=failed) as cmd:
            with self.assertRaises(RuntimeError):
                self.runner.tap(args, 540, 888)
            cmd.assert_called_once_with(["adb", "-s", "emulator-5556", "shell", "input",
                                         "tap", "540", "888"], timeout=10)


class UsbTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.usb = module("usb")
        cls.runner = module("rule-runner")
        cls.vision = module("vision-probe")

    def setUp(self):
        self.args = SimpleNamespace(adb="offline", device_kind="usb", usb=self.usb, serial="No9Z",
                                    analysis_fps=3, max_restarts=0, max_samples=1,
                                    start_from_prep=True, zak_resume=False, dry_run=False,
                                    usb_id="17", usb_layout=(720, 1280, 0, 0, 720, 1280))
        self.api = Mock(wraps=self.runner)
        for name in ("TAP_START", "TAP_PAUSE", "TAP_RESTART"):
            setattr(self.api, name, getattr(self.runner, name))
        self.api.StreamFrameSource = Mock()
        self.raw = self.api.StreamFrameSource.return_value
        self.frame = np.zeros((1280, 720, 3), np.uint8)

    def test_mixed_devices_and_windows_without_usb_marker(self):
        listing = """List of devices attached
No9Z device model:Pixel_8 transport_id:17
16384 device usb:1-3 transport_id:5
127.0.0.1:16384 device transport_id:6
emulator-5554 device transport_id:7
10.0.0.2:5555 device transport_id:8
adb-A1._adb-tls-connect._tcp device transport_id:9
Locked unauthorized usb:1-5 transport_id:10
Unplugged offline usb:1-6 transport_id:11
Old device usb:1-7
Dup device usb:2-1 transport_id:12
Dup device usb:2-2 transport_id:13"""
        with (patch.object(self.usb, "command", return_value=listing),
              patch.object(self.usb, "windows_usb_ids", return_value={"no9z"})):
            result = self.usb.inventory("adb")
        self.assertEqual(result["devices"], ["No9Z", "16384"])
        self.assertEqual(result["phones"][0]["model"], "Pixel 8")
        self.assertEqual([p["state"] for p in result["phones"][2:]],
                         ["unauthorized", "offline", "update_adb", "duplicate", "duplicate"])

    def test_unverified_transport_never_selected(self):
        with (patch.object(self.usb, "command", side_effect=["Unknown device transport_id:2", RuntimeError()]),
              patch.object(self.usb, "windows_usb_ids", return_value=set())):
            self.assertEqual(self.usb.inventory("adb")["devices"], [])
        with patch.object(self.usb, "command") as cmd:
            for bad in ("auto", "emulator-5554", "-d", "a\n", "127.0.0.1:5555", "adb-A._adb-tls-connect._tcp"):
                with self.assertRaises(ValueError):
                    self.usb.bind(SimpleNamespace(serial=bad))
            cmd.assert_not_called()

    def test_usb_pinning_and_identity(self):
        reply = "No9Z device usb:1-3 transport_id:17"
        with patch.object(self.usb, "command", side_effect=[reply, "No9Z", "720x1280",
                          "mCurrentFocus=Window{abc u0 com.habby.souls/.Main}", "Other"]) as cmd:
            self.usb.bind(self.args)
            self.assertEqual(self.args.capture_mode, "stream")
            self.assertTrue(self.args.skip_connect)
            self.assertEqual(self.args.analysis_fps, 12)
            with self.assertRaisesRegex(RuntimeError, "identity"):
                self.usb.layout(self.args)
            for call in cmd.call_args_list[1:]:
                self.assertEqual(call.args[0][:3], ["offline", "-t", "17"])
        for bad in ("no9z device usb:1-3 transport_id:4", "No9Z unauthorized usb:1-4 transport_id:7", ""):
            with patch.object(self.usb, "command", return_value=bad), self.assertRaises(RuntimeError):
                self.usb.bind(self.args)

    def test_insets_and_foreground(self):
        focus = "mCurrentFocus=Window{abc u0 com.habby.souls/.Main}\n"
        info = ("Window #0 Window{kbd u0 InputMethod}:\n  frame=[0,0][7,5]\n"
                "Window #2 Window{abc u0 com.habby.souls/.Main}:\n  mDisplayId=0\n"
                "  Frames: parent=[0,0][1080,2400] frame=[0,80][1080,2336]\n")
        bounds = self.usb.parse_layout("Physical size: 1440x3200\nOverride size: 1080x2400", focus+info)
        self.assertEqual(bounds, (1080, 2400, 0, 80, 1080, 2336))
        for bad in ("", focus.replace("souls", "other"), focus+"mRotation=ROTATION_90",
                    focus+info.replace("2336", "2500"), focus+info.replace("2336", "1080"),
                    focus+info.replace("mDisplayId=0", "mDisplayId=2")):
            with self.assertRaises(RuntimeError):
                self.usb.parse_layout("1080x2400", bad)

    def test_inverse_tap_matches_video(self):
        for layout in (self.args.usb_layout, (1080, 2400, 0, 80, 1080, 2336),
                       (1440, 3120, 0, 0, 1440, 3120), (540, 960, 0, 0, 540, 960)):
            w, h = self.usb.stream_size(layout)
            for view in self.usb.views(layout):
                img = np.zeros((h, w, 3), np.uint8)
                points = [self.runner.TAP_START, self.runner.TAP_RESTART, self.runner.TAP_PAUSE,
                          (635, 52), (150, 750)]
                for point in points:
                    x, y = view.point(point)
                    x, y = round(x*w/layout[0]), round(y*h/layout[1])
                    img[y-3:y+4, x-3:x+4] = 255
                mapped = view.image(img)
                self.assertEqual(mapped.shape, self.frame.shape)
                self.assertTrue(all(mapped[y, x, 0] == 255 for x, y in points))
                with self.assertRaises(ValueError):
                    view.point((720, 40))

    def test_zak_and_legacy_prep(self):
        self.frame[1155:1215, 225:496] = (0, 192, 251)
        classify = lambda boss: self.usb.classify(self.frame, zak.scene, self.vision, boss)
        self.assertEqual(classify("classic"), "unknown")
        self.frame[725:844, 26:683] = 180
        for name in ("classic", "red_boss"):
            self.assertEqual(classify(name), "prep")
        self.frame[20:154, 260:462] = (170, 200, 0)
        self.assertEqual(classify("zak"), "zak_prep")
        self.assertEqual(classify("classic"), "unknown")

    def test_letterbox_and_ambiguous_calibration(self):
        self.args.usb_layout = (1080, 2400, 0, 0, 1080, 2400)
        raw = np.zeros((1600, 720, 3), np.uint8)
        raw[1360:1382, 632:636] = raw[1360:1382, 646:650] = 255
        raw[1352:1392, 165:252] = 255
        self.raw.next_frame.return_value = raw.tobytes()
        phone = self.usb.PhoneStream(self.api, self.args, ROOT, zak.scene, None, "zak")
        with patch.object(self.usb, "layout", return_value=self.args.usb_layout):
            self.assertEqual(phone.calibrate({"battle"}), "battle")
            self.assertEqual(phone.view.rect, (0, 240, 1080, 2160))
            with patch.object(phone, "identify", return_value="menu"), self.assertRaises(RuntimeError):
                phone.calibrate({"menu"})

    def test_tap_cancels_on_change_and_blocks_other_buttons(self):
        self.raw.next_frame.return_value = self.frame.tobytes()
        phone = self.usb.PhoneStream(self.api, self.args, ROOT, zak.scene, None, "zak")
        phone.view = phone.views[0]
        with (patch.object(self.usb, "command") as cmd,
              patch.object(self.usb, "layout", return_value=self.args.usb_layout) as display):
            for target in (self.runner.TAP_REWARD_CONTINUE, self.runner.TAP_CONTINUE,
                           self.runner.TAP_RANKING_CLOSE, self.runner.TAP_START):
                with self.assertRaises(RuntimeError):
                    self.runner.tap(self.args, *target)
            with patch.object(phone, "identify", return_value="menu"), self.assertRaises(RuntimeError):
                phone.tap(self.runner.TAP_RESTART, (9, 58), Mock(numbers=lambda _: (14, 67)))
            for display.side_effect in ([None], RuntimeError("detached")):
                with self.assertRaises(RuntimeError):
                    phone.tap(self.runner.TAP_START)
            cmd.assert_not_called()

    def test_legacy_guarded_restart(self):
        self.raw.next_frame.return_value = self.frame.tobytes()
        for boss in ("classic", "red_boss"):
            phone = self.usb.PhoneStream(self.api, self.args, ROOT, zak.scene, self.vision, boss)
            phone.view = phone.views[0]
            kinds = ["battle", "menu", "menu", "menu", "prep", "prep", "prep", "battle", "battle"]
            with (patch.object(self.usb, "command") as cmd, patch.object(phone, "check"),
                  patch.object(phone, "identify", side_effect=kinds), patch.object(self.runner.time, "sleep")):
                self.args.pause_restart_delay = self.args.restart_start_delay = self.args.after_start_delay = 0
                self.runner.restart_battle(self.args)
                self.assertEqual([call.args[0] for call in cmd.call_args_list], [
                    ["offline", "-t", "17", "shell", "input", "tap", str(x), str(y)]
                    for x, y in (self.runner.TAP_PAUSE, self.runner.TAP_RESTART, self.runner.TAP_START)])

    def test_real_stream_command_uses_pinned_transport(self):
        self.args.usb_layout = (1080, 2400, 0, 0, 1080, 2400)
        self.args.usb_stream = Mock()
        self.args.skip_connect = True
        stream = self.runner.StreamFrameSource(self.args, ROOT)
        with (patch.object(self.runner.subprocess, "Popen") as popen, patch.object(self.runner.threading, "Thread"),
              patch.object(self.runner, "append_startup_trace"), patch.object(self.runner.time, "sleep")):
            stream.start()
            self.args.usb_stream.check.assert_called_once()
            record, decoder = [call.args[0] for call in popen.call_args_list]
            self.assertEqual(record[:5], ["offline", "-t", "17", "exec-out", "screenrecord"])
            self.assertIn("720x1600", record)
            self.assertIn("scale=720:1600:", decoder[decoder.index("-vf")+1])
            stream.stop()

    def test_unrecognized_phone_frame_not_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            self.raw.run_dir = Path(folder)
            self.raw.next_frame.return_value = self.frame.tobytes()
            phone = self.usb.PhoneStream(self.api, self.args, ROOT, zak.scene, self.vision, "classic")
            phone.view = phone.views[0]
            with self.assertRaises(self.usb.FrameNotReady):
                phone.capture_frames(1)
            phone.checked_at = -3
            with patch.object(self.usb, "layout", side_effect=RuntimeError("lost foreground")):
                with self.assertRaisesRegex(RuntimeError, "lost foreground"):
                    phone.capture_frames(2)
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_zak_usb_monitor_dry_run(self):
        self.args.dry_run = True
        self.frame[1200:1222, 632:636] = self.frame[1200:1222, 646:650] = 255
        self.frame[1192:1232, 165:252] = 255
        self.raw.next_frame.return_value = self.frame.tobytes()
        reader = Mock(numbers=lambda _: (8, 60))
        with (tempfile.TemporaryDirectory() as folder, patch.object(self.usb, "command") as cmd,
              patch.object(self.usb, "bind"), patch.object(self.usb, "layout", return_value=self.args.usb_layout),
              patch.object(zak, "Reader", return_value=reader), patch("builtins.print"),
              patch.object(zak, "new_battle", return_value=zak.Battle({"round": 14, "lv": 67}, []))):
            zak.monitor(self.api, self.args, ROOT, Path(folder), None, None)
            self.raw.stop.assert_called_once()
            cmd.assert_not_called()


class MonitorTests(unittest.TestCase):
    def test_retry_limits(self):
        self.assertFalse(zak.retry_limit_reached(10000, -1))
        self.assertTrue(zak.retry_limit_reached(0, 0))
        self.assertFalse(zak.retry_limit_reached(30, 31))
        self.assertTrue(zak.retry_limit_reached(31, 31))

    def simulate(self, frames, retries=1, dry=False, change_after_verify=False, hp=FULL,
                 prep=False, display=(720, 1280), display_after=None):
        # Exercise the real input guard and result writer with no device.
        api = Mock()
        api.limit_reached.return_value = False
        buttons = {"pause": (640, 1215), "restart": (360, 592), "start": (360, 1185)}
        api.TAP_PAUSE, api.TAP_RESTART, api.TAP_START = buttons.values()
        args = SimpleNamespace(serial=zak.SERIAL, adb="offline", analysis_fps=12,
                               max_restarts=retries, max_samples=0, dry_run=dry,
                               zak_resume=False, start_from_prep=prep, zak_pause_round=None)
        raw = bytes(720 * 1280 * 3)
        stream = api.StreamFrameSource.return_value
        feed = iter(frames)
        current = None

        def next_frame(timeout):
            nonlocal current
            current = next(feed)
            return raw

        stream.next_frame.side_effect = next_frame
        reader = Mock()
        def numbers(im):
            if change_after_verify and api.write_image.called:
                return (9, 59)
            return current[1:]

        reader.numbers.side_effect = numbers
        battle = zak.Battle({"round": 14, "lv": 67}, [(9, 60)])
        clock = iter(i * .1 for i in range(1000))
        with (tempfile.TemporaryDirectory() as folder,
              patch.object(zak, "Reader", return_value=reader),
              patch.object(zak, "check_game", side_effect=[display] + [display_after or display]*12),
              patch.object(zak, "new_battle", return_value=battle),
              patch.object(zak, "charged", return_value=False),
              patch.object(zak, "hp_widths", return_value=hp),
              patch.object(zak, "scene", side_effect=lambda im: current[0]),
              patch.object(zak.time, "monotonic", side_effect=lambda: next(clock)),
              patch("builtins.print")):
            zak.monitor(api, args, ROOT, Path(folder), None, None)
            stream.stop.assert_called_once()
            path = Path(folder) / "zak-result.json"
            names = {zak.device_point(display, v): k for k, v in buttons.items()}
            self.points = [call.args[1:] for call in api.tap.call_args_list]
            self.taps = [names[point] for point in self.points]
            self.actions = [call.args[1]["action"] for call in api.append_log.call_args_list]
            return json.loads(path.read_text()) if path.exists() else None

    def test_resolution_change_cancels_start(self):
        result = self.simulate([("zak_prep", None, None)] * 3, prep=True, display_after=(1080, 1920))
        self.assertEqual(self.points, [])
        self.assertEqual(result["reason"], "display_changed")

    def test_1080p_start_and_protected_goal(self):
        frames = [("zak_prep", None, None)] * 3 + [("battle", 14, 67)] * 4 + [("menu", 14, 67)] * 24
        result = self.simulate(frames, prep=True, display=(1080, 1920))
        self.assertEqual(self.points, [(540, 1778), (960, 1822)])
        self.assertEqual(result["status"], "goal")
        self.assertEqual(result["display"], [1080, 1920])

    def test_slow_start_observes_without_retapping(self):
        frames = [("zak_prep", None, None)] * 3 + [("unknown", None, None)] * 118
        result = self.simulate(frames + [("battle", 14, 67)] * 4 + [("menu", 14, 67)] * 24,
                               prep=True)
        self.assertEqual(self.taps, ["start", "pause"])
        self.assertEqual(result["status"], "goal")
        self.assertIn("start_sent", self.actions)

    def test_start_timeout_never_taps_unknown_or_prep_again(self):
        for scene in ("unknown", "zak_prep"):
            frames = [("zak_prep", None, None)] * 3 + [(scene, None, None)] * 260
            result = self.simulate(frames, prep=True)
            self.assertEqual(self.taps, ["start"])
            self.assertEqual(result["reason"], "unverified_battle")
            self.assertEqual(result["scene"], scene)
            self.assertEqual(self.actions, ["start_sent", "handover"])

    def test_menu_after_start_hands_over(self):
        frames = [("zak_prep", None, None)] * 3 + [("menu", 1, 39)] * 2
        result = self.simulate(frames + [("battle", 14, 67)] * 4 + [("menu", 14, 67)] * 24, prep=True)
        self.assertEqual(self.taps, ["start"])
        self.assertEqual(result["status"], "handover")
        self.assertEqual(result["scene"], "menu")

    def test_menu_disappears(self):
        result = self.simulate([("battle", 9, 56)] * 5 + [("menu", 9, 56)] * 2
                               + [("zak_prep", None, None)])
        self.assertEqual(self.taps, ["pause"])
        self.assertEqual(result["status"], "handover")
        self.assertFalse(result["paused"])

    def test_no_restarts_remaining(self):
        result = self.simulate([("battle", 9, 56)] * 5 + [("menu", 9, 56)] * 24, retries=0)
        self.assertEqual(self.taps, ["pause"])
        self.assertEqual(result["reason"], "restart_limit")
        self.assertTrue(result["paused"])

    def test_changed_hud_before_restart(self):
        result = self.simulate([("battle", 9, 56)] * 5 + [("menu", 9, 56)] * 24,
                               change_after_verify=True)
        self.assertEqual(self.taps, ["pause"])
        self.assertEqual(result["reason"], "input_target_changed")

    def test_external_reset(self):
        result = self.simulate([("battle", 11, 63)] * 6 + [("battle", 1, 39)] * 2)
        self.assertEqual(self.taps, [])
        self.assertEqual(result["reason"], "round_reset")

    def test_verified_goal(self):
        result = self.simulate([("battle", 14, 67)] * 4 + [("menu", 14, 67)] * 24, retries=-1)
        self.assertEqual(self.taps, ["pause"])
        self.assertEqual(result["status"], "goal")
        self.assertTrue(result["paused"])
        self.assertEqual(result["stable_hp_slots"], list(FULL))

    def test_goal_requires_survival_evidence(self):
        hp = dict.fromkeys(FULL, 0) | {3: 1, 7: 1}
        result = self.simulate([("battle", 14, 67)] * 4 + [("menu", 14, 67)] * 24, hp=hp)
        self.assertEqual(self.taps, ["pause"])
        self.assertEqual(result["status"], "review")
        self.assertEqual(result["reason"], "survival_unverified")
        self.assertTrue(result["paused"])

    def test_dry_run_never_taps(self):
        self.assertIsNone(self.simulate([("battle", 14, 67)], dry=True))
        self.assertEqual(self.taps, [])


if __name__ == "__main__":
    unittest.main()
