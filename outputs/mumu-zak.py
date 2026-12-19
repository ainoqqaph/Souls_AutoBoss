"""Zak: in-memory HUD tracking and guarded pause/restart for one MuMu instance."""
from __future__ import annotations

from collections import deque
import json
from pathlib import Path
import re
import subprocess
import time

import cv2
import numpy as np


SERIAL = "127.0.0.1:5555"
# Red HP bands for this formation. The yellow energy strip below is not HP.
BARS = {1: (166, 618), 2: (330, 640), 3: (475, 637), 5: (404, 695), 7: (321, 739)}


def hp_widths(image, *, contiguous=False):
    hsv = cv2.cvtColor(image[590:773, 140:580], cv2.COLOR_BGR2HSV)
    red = cv2.inRange(hsv, (0, 122, 85), (15, 255, 255))
    # The Death Dance overlay shifts a full red bar across HSV's hue boundary.
    red[130:] |= cv2.inRange(hsv[130:], (170, 130, 94), (179, 255, 255))
    widths = {}
    for slot, (x, y) in BARS.items():
        band = red[y-590-12:y-590+22, x-140-7:x-140+88]
        # A band must be several rows tall. Reject broad orange flashes and text.
        thick = cv2.erode(band, np.ones((4, 1), np.uint8))
        thick[:, np.count_nonzero(band, axis=0) > 20] = 0
        joined = cv2.morphologyEx(thick, cv2.MORPH_CLOSE, np.ones((1, 4), np.uint8))
        if contiguous:
            # H.264 artifacts can split a flash into red islands. For survival
            # proof measure the longest single run, not the sum across a row.
            edges = np.flatnonzero(np.diff(np.pad(joined, ((0, 0), (1, 1))), axis=1))
            widths[slot] = int((edges[1::2] - edges[::2]).max(initial=0))
        else:
            widths[slot] = int(np.count_nonzero(joined, axis=1).max())
    if widths[7] < 22:
        # Death Dance tints the HP strip magenta. Its icon alone also
        # appears during a jump, when there is no bar at the home slot.
        skill = cv2.cvtColor(image[425:505, 325:395], cv2.COLOR_BGR2HSV)
        if cv2.countNonZero(cv2.inRange(skill, (135, 65, 135), (171, 255, 255))) >= 1000:
            tint = cv2.inRange(hsv[130:175, 170:286], (156, 115, 100), (179, 255, 255))
            tint = cv2.morphologyEx(tint, cv2.MORPH_CLOSE, np.ones((1, 5), np.uint8))
            bars = cv2.morphologyEx(tint, cv2.MORPH_OPEN, np.ones((5, 28), np.uint8))
            for x, y, w, h, _ in cv2.connectedComponentsWithStats(bars)[2][1:]:
                if 10 <= x <= 26 and 10 <= y <= 25 and 5 <= h <= 13 and w <= 86:
                    widths[7] = max(widths[7], int(w))
    if widths[3] < 22:
        # Before a dash, slot 3 first steps back by about 70px, beside slot 5.
        dash = hsv[96:144, 314:440]
        red3 = cv2.inRange(dash, (0, 150, 90), (13, 255, 255))
        runs = cv2.morphologyEx(red3, cv2.MORPH_OPEN, np.ones((5, 24), np.uint8))
        for x, y, w, h, _ in cv2.connectedComponentsWithStats(runs)[2][1:]:
            if 24 <= x <= 52 and 5 <= h <= 15 and w <= 88:
                badge = dash[max(0, y-5):y+20, x-24:x-4]
                if cv2.countNonZero(cv2.inRange(badge, (34, 110, 60), (57, 255, 255))) >= 20:
                    widths[3] = max(widths[3], int(w))
    if widths[7] < 22 or widths[2] < 10 or widths[3] < 22:
        moving = cv2.cvtColor(image[395:595, 220:515], cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(moving, (0, 150, 90), (13, 255, 255))
        bars = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 28), np.uint8))
        for x, y, w, h, _ in cv2.connectedComponentsWithStats(bars)[2][1:]:
            if not (30 <= w <= 87 and 5 <= h <= 15 and x >= 24):
                continue
            badge = moving[max(0, y-5):y+16, x-24:x-4]
            if cv2.countNonZero(cv2.inRange(badge, (124, 110, 73), (142, 255, 255))) >= 30:
                widths[7] = max(widths[7], int(w))
            elif cv2.countNonZero(cv2.inRange(badge, (34, 110, 70), (57, 255, 255))) >= 30:
                # A green attacker can jump in front of Zak. Never infer a
                # tank revival while either other green unit is missing.
                if widths[3] < 10 and widths[5] >= 22:
                    widths[3] = int(w)
                elif widths[2] < 10 and widths[3] >= 22 and widths[5] >= 22:
                    widths[2] = int(w)
    return widths


def charged(image):
    hsv = cv2.cvtColor(image[215:385, 292:430], cv2.COLOR_BGR2HSV)
    gold = cv2.inRange(hsv, (10, 135, 120), (33, 255, 255))
    return bool(cv2.countNonZero(cv2.morphologyEx(gold, cv2.MORPH_OPEN, np.ones((3, 69), np.uint8))))


def scene(image):
    def bright(x, y, w, h, threshold=135):
        return (image[y:y+h, x:x+w, 1] > threshold).mean()

    if (bright(632, 1200, 4, 22) > .7 and bright(646, 1200, 4, 22) > .7
            and bright(638, 1200, 4, 22) < .2 and bright(165, 1192, 87, 40) > .015):
        return "battle"
    if (bright(340, 590, 6, 6) > .6 and bright(356, 595, 8, 8) < .15
            and bright(553, 593, 11, 13) > .8 and bright(303, 668, 114, 34) > .12
            and image[600, 160, 2] > 180 and image[600, 160, 0] < 100):
        return "menu"
    if bright(297, 1170, 124, 35, 166) > .15:
        button = cv2.cvtColor(image[1155:1215, 225:496], cv2.COLOR_BGR2HSV)
        mane = cv2.cvtColor(image[20:154, 260:462], cv2.COLOR_BGR2HSV)
        if ((cv2.inRange(button, (5, 70, 65), (30, 255, 255)) > 0).mean() > .80
                and (cv2.inRange(mane, (70, 40, 85), (100, 255, 255)) > 0).mean() > .12
                and bright(26, 725, 657, 119) > .08):
            return "zak_prep"
    return "unknown"


def digit_shapes(roi):
    # Separate the glyphs before matching: the old equal halves cut through
    # the ones digit and give a shifted tens digit a different appearance.
    gray = cv2.cvtColor(roi[16:46, 49:100], cv2.COLOR_BGR2GRAY)
    # Match individual digits even if menu shading affects only one glyph.
    mask = np.hstack([cv2.threshold(part, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
                      for part in (gray[:, :24], gray[:, 24:])])
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    boxes = [(x, y, w, h, i) for i, (x, y, w, h, area) in enumerate(stats[1:], 1)
             if 22 <= h <= 28 and 9 <= w <= 23 and area > 95]
    if len(boxes) != 2:
        return []
    return [cv2.resize((labels[y:y+h, x:x+w] == i).astype(np.float32), (20, 25))
            for x, y, w, h, i in sorted(boxes)]


class Reader:
    def __init__(self, root, lv, rounds):
        self.rounds = rounds
        self.lt = {}
        for rel, text in lv.TEMPLATE_SAMPLES:
            image = lv.read_image(root / rel)
            if image is None:
                continue
            for char, glyph in zip(text, digit_shapes(image)):
                self.lt.setdefault(char, []).append(glyph)
        self.rt = rounds.load_templates(root)
        if not all(set("0123456789") <= t.keys() for t in (self.lt, self.rt)):
            raise ValueError("Incomplete HUD templates")

    def numbers(self, image):
        digits = ""
        for glyph in digit_shapes(image[25:80, 585:710]):
            scores = sorted((min(float(np.abs(glyph - t).mean()) for t in templates), digit)
                            for digit, templates in self.lt.items())
            if scores[0][0] < .12 and scores[1][0] - scores[0][0] > .035:
                digits += scores[0][1]
        turn = self.rounds.classify_round(image[1165:1235, 135:265], self.rt)
        r = turn["round"]
        return (r if r and r <= 15 and turn["score"] >= .88 else None,
                int(digits) if len(digits) == 2 else None)


class Battle:
    def __init__(self, goal, gates, checkpoint=None, preferred=None, tank_through=11):
        self.target, self.level = goal["round"], goal["lv"]
        if not (1 <= self.target <= 15 and 1 <= self.level <= 99):
            raise ValueError("Invalid Zak goal")
        self.gates = tuple((r, lv) for r, lv in gates if r < self.target and lv > 0)
        self.preferred = preferred or {"round": 8, "lv": 60}
        self.require_r8 = self.target > 8
        self.preferred_hit = False
        self.round8_failed = False
        self.waiting_for_three = False
        self.waiting_for_seven = False
        self.strong_four = 0
        self.tank_through = tank_through
        self.tank_confirmed = False
        self.tank_seen = self.tank_checks = 0
        self.pace_grace = False
        self.checkpoint = checkpoint
        self.turn = self.lv = 0
        self.history = deque(maxlen=3)
        self.missing = dict.fromkeys(BARS, 0)
        self.low = dict.fromkeys(BARS, 0)
        self.samples = self.behind = self.unreadable = self.charge = 0
        self.turn_samples = 0
        self.rounds = {}
        self.memory = None
        self.grace = {}
        self.down_round = None
        self.absent_since = None
        self.returned = self.next_round_missing = 0

    def track_tank(self, r, width):
        if r == self.tank_through and self.turn == r and not self.tank_confirmed:
            self.tank_checks += 1
            self.tank_seen = self.tank_seen + 1 if width >= 22 else 0
            self.tank_confirmed = self.tank_seen >= 3
        # Remember the first lost bar even when confirmation crosses a turn.
        if width < 10:
            if self.absent_since is None and (r or self.turn):
                self.absent_since = r if r and self.turn <= r <= self.turn + 1 else self.turn or r
            if self.missing[2] >= 12 and self.down_round is None:
                self.down_round = self.absent_since
        else:
            self.absent_since = None
        if self.down_round is None:
            return
        self.returned = self.returned + 1 if width >= 22 else 0
        if self.returned >= 3:
            self.down_round = None
            self.next_round_missing = self.returned = 0
        elif r == self.turn and self.turn > self.down_round:
            self.next_round_missing = self.next_round_missing + 1 if width < 10 else 0

    def pace_deficit(self, r, lv):
        return max((minimum - lv for gate, minimum in self.gates
                    if gate <= r < self.target), default=0)

    def decide(self, r, lv, widths, charge=False):
        self.samples += 1
        self.pace_grace = False
        self.waiting_for_three = False
        self.charge = self.charge + 1 if charge else 0
        self.history.append((r, lv))
        # Require fresh paired HUD readings, not a held maximum from an earlier turn.
        valid = r is not None and lv is not None and r >= self.turn
        self.unreadable = 0 if valid or r == 1 and self.turn <= 1 else self.unreadable + 1
        if valid and self.history.count((r, lv)) >= 2:
            if r != self.turn:
                self.turn_samples = 0
            self.turn, self.lv = r, max(lv, self.lv)
            self.rounds.setdefault(r, [lv, lv])[1] = self.lv
            if r <= self.preferred["round"] and lv >= self.preferred["lv"]:
                self.preferred_hit = True
            # Keep the last R8 score separate from gains during R9. A missing
            # R8 observation when joining a battle can only be judged at R9.
            if self.require_r8 and r == 9:
                self.round8_failed = self.rounds.get(8, (lv, lv))[1] < 60
        if self.round8_failed:
            return "round8_below_60"
        if self.require_r8 and valid and r == self.target == 9 and self.turn < 9:
            return ""
        if valid and r == self.target and lv >= self.level:
            # Pause on the first candidate. Check the actual values on the frozen menu.
            return "verify_goal"
        if self.turn > self.target:
            return "deadline"
        if self.checkpoint and self.turn >= self.checkpoint:
            return "checkpoint"
        if self.unreadable >= 16:
            return "hud_uncertain"

        self.turn_samples += 1
        for slot, width in widths.items():
            self.missing[slot] = self.missing[slot] + 1 if width < 10 else 0
            self.low[slot] = self.low[slot] + 1 if width < 22 else 0
        self.track_tank(r, widths[2])
        # A charged boss alone is not evidence that an ally has fallen.
        # With four healthy bars, let an early revive animation finish.
        stable_allies = all(self.low[s] < 4 for s in BARS if s != 2)
        healthy_four = all(widths[s] >= 32 for s in BARS if s != 2)
        revive_wait = 24 if healthy_four or (stable_allies and self.charge < 3) else 12
        # A sudden jump can hide 7 as the tank is due back. Defer only the
        # no-revive decision, never count a hidden bar as surviving or healed.
        self.waiting_for_seven = (
            self.turn == r and r in (8, 9) and self.preferred_hit
            and 0 < self.next_round_missing < 32 and 1 <= self.missing[7] <= 8
            and (self.strong_four >= 3 or self.waiting_for_seven)
            and all(widths[s] >= 32 for s in (1, 3, 5))
        )
        self.strong_four = self.strong_four + 1 if healthy_four else 0
        if self.waiting_for_seven:
            revive_wait = 32
        if self.samples >= 8:
            # 3 and 7 can be untargetable at 1 HP but still die from bleed.
            fragile = {s for s in (3, 7) if self.low[s] >= 4}
            unsafe = fragile | {s for s in BARS if self.missing[s] >= 5}
            # Slot 3 can dash across the R13/R14 boundary with its bar
            # hidden. Don't infer bleed from that bar alone while 5 and 7
            # are still safe. A fourth low bar still trips the wipe guard.
            if ((self.turn == 14 or (self.turn == 13 and r == 14))
                    and 3 in fragile and self.low[7] < 3
                    and any(self.low[s] < 3 for s in (1, 2, 5))):
                self.waiting_for_three = True
                fragile.discard(3)
                unsafe.discard(3)
            # Slot 5's opening skill briefly masks its own HP. Only defer
            # that one missing bar if both bleed-sensitive allies look safe.
            if (self.turn_samples <= 8 and self.missing[5] <= 9
                    and widths[3] >= 32 and widths[7] >= 32):
                unsafe.discard(5)
            if len(fragile) == 2 or (len(unsafe) >= 3 and (
                    self.turn <= self.tank_through or len(unsafe) >= 4
                    or sum(v >= 10 for v in self.low.values()) >= 3)):
                return "ally_bleed_risk" if fragile else "ally_wipe_risk"
            if sum(v >= 3 for v in self.low.values()) >= 4:
                return "ally_low_hp"
            if self.down_round is not None and self.charge >= 3 and any(
                    self.low[s] >= (16 if self.turn > self.tank_through else 9) for s in fragile):
                return "ally_charged_bleed"
            if (self.turn == self.tank_through and not self.tank_confirmed
                    and self.tank_checks >= (32 if stable_allies and self.charge < 3 else 16)
                    and not self.tank_seen):
                return "ally_revive_required"
            # At the R9/R10 boundary a missing bar may mean the final hit
            # landed in R10. Give the tank its full R11 revive check.
            if self.next_round_missing >= revive_wait and self.turn < self.tank_through - 1 and (
                    self.charge >= 3 or fragile or len(unsafe) >= 2 or not self.preferred_hit):
                return "ally_no_revive_risk"
        if self.turn == self.tank_through and not self.tank_confirmed:
            return ""
        if self.turn == self.tank_through - 1 and self.down_round is not None:
            return ""
        if (self.turn < self.tank_through and self.down_round is not None
                and self.next_round_missing < revive_wait):
            self.behind = 0
            return ""
        deficit = self.pace_deficit(r, lv) if valid and r == self.turn and lv == self.lv else 0
        # Extra catch-up time expires at the next round. Never bypass an
        # older gate, a missing tank, or any of the survival decisions above.
        allowance = self.grace.get(r, 1)
        if (0 < deficit <= allowance and (r, lv + deficit) in self.gates
                and all(lv >= minimum for gate, minimum in self.gates if gate < r)
                and (deficit == 1 or self.down_round is None)):
            self.pace_grace = True
            self.behind = 0
            return ""
        self.behind = self.behind + 1 if deficit > 0 else 0
        return "below_pace" if self.behind >= 3 else ""

    def frozen(self, reason, r, lv):
        if r is None or lv is None:
            return "review"
        if reason == "round8_below_60":
            return "restart" if r == 9 and self.round8_failed else "review"
        if r == self.target and lv >= self.level:
            return "goal"
        if reason in ("checkpoint", "hud_uncertain", "review", "limit", "verify_goal"):
            return "review"
        if r < self.target and lv >= self.level:
            return "review"
        if r == 14 and self.turn < 14 and reason in ("ally_charged_bleed", "ally_bleed_risk", "ally_wipe_risk"):
            return "review"
        if reason in ("ally_no_revive_risk", "ally_revive_required") and r > self.tank_through:
            return "review"
        if reason == "deadline" and r <= self.target:
            return "review"
        if reason == "below_pace" and (r != self.turn or lv != self.lv or self.pace_deficit(r, lv) <= 0):
            return "review"
        return "restart"


def check_game(args):
    def shell(*cmd):
        return subprocess.check_output(
            [args.adb, "-s", args.serial, "shell", *cmd],
            timeout=3, encoding="utf-8", errors="replace")

    sizes = re.findall(r"(?m)^\s*(?:Physical size:|Override size:)?\s*(\d+)x(\d+)\s*$", shell("wm", "size"))
    if not sizes:
        raise RuntimeError("Cannot read Android display size; no input sent.")
    width, height = map(int, sizes[-1])
    if width < 540 or width * 16 != height * 9:
        raise RuntimeError(f"{width}x{height}: use portrait 9:16, e.g. 720x1280 or 1080x1920.")
    activities = shell("dumpsys", "activity", "activities")
    # Multiple displays can list a resumed launcher as well as the actual game.
    for marker in ("ResumedActivity", "topResumedActivity", "mResumedActivity"):
        active = re.search(r"(?m)^[ \t]*" + marker + r"[ \t]*[:=]([^\r\n]*)", activities)
        if active:
            if re.search(r"\bcom\.habby\.souls/", active[1]):
                return width, height
            break
    raise RuntimeError(f"SOULS is not foreground on {args.serial}; no input sent.")


def device_point(size, coord):
    return round(coord[0] * size[0] / 720), round(coord[1] * size[1] / 1280)


def history_name(serial):
    if serial == SERIAL:
        return "zak-pace-r8.json"
    return "zak-pace-r8-" + serial.replace(":", "-") + ".json"


def new_battle(args, api):
    data = json.loads(Path(args.rules_config).read_text(encoding="utf-8-sig"))
    if data.get("mode") != "zak" or data.get("boss") != "zak":
        raise ValueError("Profile changed; stopped")
    gates = api.active_gates(api.normalize_level_gates(data["level_gates"]))
    if data.get("pause_on_last_gate") is True:
        if not gates:
            raise ValueError("No active pause target")
        goal = dict(round=gates[-1][0], lv=gates[-1][1])
    else:
        goal = data["final_goal"]
        gates = tuple(g for g in gates if g != (9, 60))
    battle = Battle(goal, gates,
                    args.zak_pause_round, data.get("required_goal"), data.get("prefer_tank_through_round", 11))
    battle.require_r8 = battle.target > 8 and data.get("required_goal", True) is not None
    eligible = [r for r, _ in battle.gates]
    if (data.get("adaptive_pace") is True and eligible
            and not args.dry_run and not args.zak_pause_round):
        profile = {"version": 3, "boss": "zak", "goal": goal, "require_r8": battle.require_r8,
                   "gates": [list(pair) for pair in battle.gates],
                   "tank": battle.tank_through,
                   "formation": json.loads(Path(args.formation_config or Path(args.root) / "formation.json")
                                           .read_text(encoding="utf-8-sig"))}
        name = history_name(getattr(args, "serial", SERIAL))
        if getattr(args, "device_kind", "emulator") == "usb":
            name = history_name("usb-" + args.serial)
        battle.memory = api.PaceMemory(Path(args.root) / "work" / name, profile, eligible)
        battle.grace = {r: battle.memory.grace(r) for r in eligible}
    return battle


class SceneChanged(RuntimeError):
    """The expected input target is gone. Yield control without another tap."""


def wait_for_scene(read, expected, seconds, *, keep_menu=False, after_start=False):
    deadline = time.monotonic() + seconds
    streak = 0
    while time.monotonic() < deadline:
        image, kind = read()
        if keep_menu and kind in ("battle", "zak_prep"):
            raise SceneChanged("menu_closed")
        if after_start and kind == "menu":
            raise SceneChanged("unexpected_menu")
        if expected == "menu" and kind == "zak_prep":
            raise SceneChanged("unexpected_prep")
        streak = streak + 1 if kind == expected else 0
        if streak >= 2:
            return image
    raise SceneChanged("unverified_" + expected)


def verified_menu(await_scene, reader):
    """Wait for queued hits, then require two matching readings on the open menu."""
    paused = await_scene("menu", 3)
    until = time.monotonic() + .65
    while time.monotonic() < until:
        paused = await_scene("menu", 1, keep_menu=True)
    r, lv = reader.numbers(paused)
    for _ in range(6):
        again = await_scene("menu", 2, keep_menu=True)
        fresh = reader.numbers(again)
        if (r, lv) == fresh and r and lv:
            return again, r, lv
        r, lv = fresh
    return again, None, None


def retry_limit_reached(restarts, limit):
    return limit != -1 and restarts >= limit


def open_emulator(api, args, run_dir):
    api.bind_emulator(args)
    size = check_game(args)
    api.append_startup_trace(run_dir, f"emulator={args.serial} display={size[0]}x{size[1]}")
    args.zak_stream = True
    args.analysis_fps = max(args.analysis_fps, 12)
    return size, api.StreamFrameSource(args, run_dir)


def probe_emulator(api, args, run_dir, vision=None):
    # A read-only preflight has no reference to any battle input action.
    size, source = open_emulator(api, args, run_dir)
    try:
        if vision and size != (720, 1280):
            raise RuntimeError("Tree and Red Boss emulator profiles require 720x1280.")
        previous = None
        for _ in range(16):
            raw = source.next_frame(timeout=2)
            image = np.frombuffer(raw, dtype=np.uint8).reshape(1280, 720, 3)
            kind = scene(image)
            if vision and kind == "unknown" and vision.guess_scene(image)["state"] == "prep":
                kind = "prep"
            if kind == previous and kind != "unknown":
                break
            previous = kind
        else:
            kind = "unknown"
        return dict(serial=args.serial, width=size[0], height=size[1], scene=kind)
    finally:
        source.stop()


def monitor(api, args, root, run_dir, lv_module, round_module):
    if args.max_restarts < -1:
        raise ValueError("Use -1 for continuous retries, 0 to disable or a positive limit")
    continuous = args.max_restarts == -1
    reader = Reader(root, lv_module, round_module)
    phone = getattr(args, "device_kind", "emulator") == "usb"
    if phone:
        source, _ = args.usb.open_phone(api, args, root, run_dir, scene, "zak")
        size = args.usb_layout[:2]
    else:
        size, source = open_emulator(api, args, run_dir)
    log = run_dir / "rule_run.jsonl"
    result_path = run_dir / "zak-result.json"
    restarts = 0
    sample = 0
    start = time.monotonic()
    last = None
    last_scene = "unknown"

    def read():
        nonlocal sample, last_scene
        data = source.next_frame(timeout=2)
        image = np.frombuffer(data, dtype=np.uint8).reshape((1280, 720, 3))
        sample += 1
        last_scene = scene(image)
        return image, last_scene

    def emit(kind, action, reason="", r=None, lv=None, hp=None):
        nonlocal last
        elapsed = round(time.monotonic() - start, 3)
        key = (kind, action, reason, r, lv)
        if key == last and action in ("continue", "catch_up", "wait_slot3", "wait_slot7") and (continuous or sample % 12):
            return
        last = key
        item = dict(sample=sample, elapsed=elapsed, scene=kind, action=action,
                    down_round=battle.down_round, tank_confirmed=battle.tank_confirmed,
                    next_round_missing=battle.next_round_missing,
                    preferred_hit=battle.preferred_hit, target_round=battle.target, target_lv=battle.level,
                    charged=battle.charge >= 3,
                    reason=reason, round=r, effective_lv=lv, hp=hp, restart_count=restarts)
        if action in ("new_attempt", "catch_up", "pause", "goal", "restart"):
            item["grace"] = battle.grace
        api.append_log(log, item)
        print(f"sample={sample} t={elapsed} scene={kind} round={r} lv={lv} "
              f"action={action} restarts={restarts} reason={reason} hp={hp}", flush=True)

    def record(status, reason, r, lv, paused, visible_slots=None):
        result = dict(boss="zak", serial=args.serial, display=size, status=status, round=r, lv=lv, reason=reason,
                      restarts=restarts, paused=paused, scene=last_scene,
                      stable_hp_slots=visible_slots)
        temp = result_path.with_suffix(".tmp")
        temp.write_text(json.dumps(result, indent=2), encoding="utf-8")
        temp.replace(result_path)

    def click(expected, coord, hud=None):
        if args.dry_run:
            raise RuntimeError("Dry run cannot tap")
        if phone:
            return source.tap(coord, hud, reader)
        if check_game(args) != size:
            raise SceneChanged("display_changed")
        fresh, kind = read()
        if kind != expected or (hud is not None and reader.numbers(fresh) != hud):
            raise SceneChanged("input_target_changed")
        api.tap(args, *device_point(size, coord))
        return fresh

    def await_scene(expected, seconds, **options):
        return wait_for_scene(read, expected, seconds, **options)

    def start_from_prep():
        click("zak_prep", api.TAP_START)
        emit("transition", "start_sent")
        # Give the server time to load. Never resend Start on a timeout.
        await_scene("battle", 20, after_start=True)

    def freeze(reason, battle, observed):
        before = click("battle", api.TAP_PAUSE)
        # The menu masks the HP bars. Compare the two battle frames already
        # read for this tap without delaying the pause for an extra sample.
        hp = hp_widths(observed, contiguous=True)
        before_hp = hp_widths(before, contiguous=True)
        visible = [s for s in BARS if min(hp[s], before_hp[s]) >= 22]
        again, r, lv = verified_menu(await_scene, reader)
        outcome = battle.frozen(reason, r, lv)
        if outcome == "goal" and not visible:
            outcome, reason = "review", "survival_unverified"
        if outcome == "restart" and r < battle.turn:
            raise SceneChanged("round_reset")
        if outcome == "restart" and retry_limit_reached(restarts, args.max_restarts):
            outcome = "review"
            reason = "restart_limit"
        if outcome != "restart" or (not continuous and (restarts < 3 or (r and r >= 10))):
            api.write_image(run_dir / f"{outcome}_{restarts}_battle.png", before)
            api.write_image(run_dir / f"{outcome}_{restarts}_paused.png", again)
        if outcome != "restart":
            record(outcome, reason, r, lv, True, visible)
        if outcome == "goal" and battle.memory:
            battle.rounds.setdefault(r, [lv, lv])[1] = lv
            battle.memory.learn(f"{run_dir.name}:{restarts}", battle.rounds, "goal", r, lv)
        emit("menu", outcome, reason, r, lv)
        return outcome, (r, lv)

    try:
        battle = new_battle(args, api)
        if args.zak_resume and not args.dry_run:
            paused = await_scene("menu", 3)
            r, lv = reader.numbers(paused)
            if not r or not lv or r >= battle.target or lv >= battle.level:
                record("review", "protected_pause", r, lv, True)
                emit("menu", "review", "protected_pause", r, lv)
                return
            click("menu", api.TAP_CONTINUE, (r, lv))
            await_scene("battle", 6)
        elif args.start_from_prep and not args.dry_run:
            await_scene("zak_prep", 5)
            start_from_prep()
        elif not args.dry_run:
            await_scene("battle", 5)
        unseen = 0
        while True:
            image, kind = read()
            limited = api.limit_reached(sample, args.max_samples)
            if kind != "battle":
                unseen += 1
                emit(kind, "observe")
                if not args.dry_run and (unseen >= 18 or kind in ("menu", "zak_prep")):
                    raise SceneChanged("external_scene")
                if limited:
                    return
                continue
            unseen = 0
            r, lv = reader.numbers(image)
            if (r and r < battle.turn and battle.history
                    and battle.history[-1][0] == r):
                raise SceneChanged("round_reset")
            hp = hp_widths(image)
            preferred_before = battle.preferred_hit
            old_down = battle.down_round
            reason = battle.decide(r, lv, hp, charged(image))
            if old_down != battle.down_round:
                emit(kind, "tank_wait" if battle.down_round else "tank_back", "", r, lv, hp)
            if not preferred_before and battle.preferred_hit:
                emit(kind, "preferred", "on_pace", r, lv, hp)
            if limited:
                reason = "limit"
            action = "catch_up" if battle.pace_grace else "continue"
            if battle.waiting_for_three:
                action = "wait_slot3"
            if battle.waiting_for_seven:
                action = "wait_slot7"
            emit(kind, "pause" if reason else action, reason,
                 battle.turn or None, battle.lv or None, hp)
            if not reason:
                continue
            if args.dry_run:
                return
            if args.zak_pause_round and reason != "checkpoint":
                emit(kind, "review", reason, r, lv, hp)
                reason = "review"
            outcome, hud = freeze(reason, battle, image)
            if outcome != "restart":
                return
            # Only restart a menu we opened ourselves. Never tap quit or claim.
            click("menu", api.TAP_RESTART, hud)
            restarts += 1
            emit("transition", "retry_sent", reason)
            await_scene("zak_prep", 10)
            if battle.memory:
                battle.memory.learn(f"{run_dir.name}:{restarts-1}", battle.rounds, reason, *hud)
            battle = new_battle(args, api)
            start_from_prep()
            emit("battle", "new_attempt")
    except SceneChanged as exc:
        r, lv = battle.turn or None, battle.lv or None
        record("handover", str(exc), r, lv, False)
        emit(last_scene, "handover", str(exc), r, lv)
    finally:
        source.stop()
