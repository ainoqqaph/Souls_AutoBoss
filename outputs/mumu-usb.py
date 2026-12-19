"""USB-only ADB selection and SOULS portrait mapping. Never changes Android settings."""
from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np


SERIAL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,126}")


def command(argv, timeout=5):
    result = subprocess.run(argv, capture_output=True, encoding="utf-8", errors="replace",
                            timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "USB device unavailable.")
    return result.stdout.strip()


def windows_usb_ids():
    # On Windows adb devices -l frequently omits the usb: path, even on a cable.
    if os.name != "nt":
        return set()
    ps = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    query = ("Get-CimInstance Win32_PnPEntity -Filter \"PNPDeviceID LIKE 'USB%'\" -ErrorAction Stop | "
             "Where-Object { $_.Present -and $_.PNPDeviceID -like 'USB\\VID_*' } | "
             "ForEach-Object { $_.PNPDeviceID.Split('\\')[-1] }")
    try:
        return {s.casefold() for s in command([str(ps), "-NoProfile", "-NonInteractive",
                                              "-Command", query], timeout=10).splitlines()}
    except (RuntimeError, OSError, subprocess.TimeoutExpired):
        return set()


def devices(adb):
    entries = []
    for line in command([adb, "devices", "-l"]).splitlines():
        fields = line.split()
        if len(fields) < 2 or fields[1] not in ("device", "unauthorized", "offline"):
            continue
        serial = fields[0]
        if (not SERIAL.fullmatch(serial) or serial.lower().startswith("emulator-")
                or serial.lower() == "auto" or "_adb-tls-" in serial.lower()):
            continue
        attrs = dict(f.split(":", 1) for f in fields[2:] if ":" in f)
        entries.append((serial, fields[1], attrs))

    ids = set()
    if any(not attrs.get("usb") for _, _, attrs in entries):
        ids = windows_usb_ids()
        # ADB itself can also identify the sole USB transport without a PnP lookup.
        if any(not a.get("usb") and s.casefold() not in ids for s, _, a in entries):
            try:
                ids.add(command([adb, "-d", "get-serialno"], timeout=3).casefold())
            except (RuntimeError, subprocess.TimeoutExpired):
                pass
    found = []
    for serial, state, attrs in entries:
        if not attrs.get("usb") and serial.casefold() not in ids:
            continue
        tid = attrs.get("transport_id", "")
        if not re.fullmatch(r"[1-9]\d*", tid):
            state = "update_adb" if state == "device" else state
        if sum(row[0] == serial for row in entries) > 1:
            state = "duplicate"
        found.append(dict(serial=serial, state=state, transport=tid,
                          model=attrs.get("model", "").replace("_", " ")))
    return found


def inventory(adb):
    rows = devices(adb)
    return {"devices": [row["serial"] for row in rows if row["state"] == "device"],
            "phones": rows}


def bind(args):
    if (not SERIAL.fullmatch(args.serial) or args.serial.lower() == "auto"
            or args.serial.lower().startswith("emulator-") or "_adb-tls-" in args.serial.lower()):
        raise ValueError("Select a USB phone explicitly.")
    phone = next((d for d in devices(args.adb) if d["serial"] == args.serial), None)
    if phone is None:
        raise RuntimeError("USB phone not found. Check the cable and USB debugging.")
    if phone["state"] != "device":
        raise RuntimeError("USB: " + phone["state"])
    args.usb_id = phone["transport"]
    args.skip_connect = True
    args.capture_mode = "stream"
    args.analysis_fps = max(12, args.analysis_fps)
    args.usb_layout = layout(args)


def prefix(args):
    return [args.adb, "-t", args.usb_id]


def layout(args):
    # Transport IDs are session-specific. Never reconnect, switch serials or use TCP.
    cmd = prefix(args)
    if command(cmd + ["get-serialno"], 3) != args.serial:
        raise RuntimeError("USB identity changed.")
    display = command(cmd + ["shell", "wm", "size"], 3)
    windows = command(cmd + ["shell", "dumpsys", "window", "windows"], 4)
    if "mCurrentFocus" not in windows:
        windows = command(cmd + ["shell", "dumpsys", "window"], 4)
    return parse_layout(display, windows)


def parse_layout(display, windows):
    sizes = re.findall(r"(?m)^\s*(?:Physical size:|Override size:)?\s*(\d+)x(\d+)\s*$", display)
    if not sizes:
        raise RuntimeError("Cannot determine Android display size.")
    width, height = map(int, sizes[-1])
    focus = re.search(r"(?m)^\s*mCurrentFocus\s*=\s*Window\{(\S+)[^\r\n]*", windows)
    if not focus or not re.search(r"\scom\.habby\.souls/", focus[0]):
        raise RuntimeError("Unlock the USB phone and open SOULS in the foreground.")
    if re.search(r"(?m)^\s*(?:mCurrentRotation|mRotation)=(?:ROTATION_)?(?:1|3|90|270)\b", windows):
        raise RuntimeError("Use portrait orientation.")
    # Prefer the focused app window, not the status bar, IME or another display.
    bounds = (0, 0, width, height)
    for block in re.split(r"(?m)^\s*Window #\d+ ", windows)[1:]:
        if not block.startswith("Window{" + focus[1] + " "):
            continue
        if re.search(r"\bmDisplayId=(?!0\b)\d+", block):
            raise RuntimeError("Use the main phone display.")
        frame = re.search(r"\b(?:mFrame|frame)=\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", block)
        if frame:
            bounds = tuple(map(int, frame.groups()))
        break
    x, y, right, bottom = bounds
    w, h = right - x, bottom - y
    if not (0 <= x < right <= width and 0 <= y < bottom <= height and w >= 540 and h >= 960
            and w >= width * .85 and h >= height * .7 and 1.52 <= h / w <= 2.55):
        raise RuntimeError("Unsupported phone layout. Use SOULS in portrait fullscreen.")
    return width, height, x, y, right, bottom


def stream_size(bounds):
    width, height = bounds[:2]
    w = min(720, width)
    w -= w % 2
    return w, 2 * round(height * w / width / 2)


class Viewport:
    """The HUD is anchored at both ends and the battle grid is anchored at center."""

    def __init__(self, layout, rect=None):
        width, height = layout[:2]
        self.rect = rect or layout[2:]
        x, y, right, bottom = self.rect
        scale = (right - x) / 720
        center = (bottom + y) / 2
        anchors = [0, 150, 360, 920, 1110, 1280]
        rows = [y, y + 150 * scale, center - 280 * scale, center + 280 * scale,
                bottom - 170 * scale, bottom]
        self.anchors = anchors
        self.rows = rows
        sw, sh = stream_size(layout)
        self.mx = np.broadcast_to(((x + (np.arange(720) + .5) * scale) * sw / width - .5),
                                  (1280, 720)).astype(np.float32)
        ys = np.interp(np.arange(1280) + .5, anchors, rows)
        self.my = np.broadcast_to((ys * sh / height - .5)[:, None], (1280, 720)).astype(np.float32)

    def point(self, coord):
        x, y = coord
        left, top, right, bottom = self.rect
        if not (0 <= x < 720 and 0 <= y < 1280):
            raise ValueError("Tap outside game.")
        return round(left + x * (right - left) / 720), round(float(np.interp(y, self.anchors, self.rows)))

    def image(self, frame):
        return cv2.remap(frame, self.mx, self.my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def views(layout):
    yield Viewport(layout)
    _, _, left, top, right, bottom = layout
    # Some games letterbox a 9:16 surface on taller phones.
    h = round((right - left) * 1280 / 720)
    if bottom - top > h + 12:
        y = (top + bottom - h) // 2
        yield Viewport(layout, (left, y, right, y + h))


def classify(image, scene, vision, boss):
    kind = scene(image)
    if boss == "zak":
        return kind
    if kind == "zak_prep":
        return "unknown"
    if kind in ("menu", "battle"):
        return kind
    # A gold button alone also occurs on the reward and boss detail screens.
    guess = vision.guess_scene(image)
    if (guess["state"] == "prep" and guess["metrics"]["start_button_gold_ratio"] > .35
            and (image[725:844, 26:683, 1] > 135).mean() > .08):
        button = cv2.cvtColor(image[1155:1215, 225:496], cv2.COLOR_BGR2HSV)
        if (cv2.inRange(button, (5, 70, 65), (30, 255, 255)) > 0).mean() > .80:
            return "prep"
    return "unknown"


class FrameNotReady(RuntimeError):
    """A transient in-game animation, unlike a lost connection or changed app."""


class PhoneStream:
    """Normalize video before OCR and use the same mapping for all guarded taps."""

    def __init__(self, api, args, run_dir, scene, vision, boss):
        self.args = args
        self.api = api
        self.scene = scene
        self.vision = vision
        self.boss = boss
        self.prep = "zak_prep" if boss == "zak" else "prep"
        self.source = api.StreamFrameSource(args, run_dir)
        self.size = stream_size(args.usb_layout)
        self.views = list(views(args.usb_layout))
        self.view = None
        self.checked_at = time.monotonic()
        args.usb_stream = self

    def stop(self):
        self.source.stop()

    def check(self):
        if layout(self.args) != self.args.usb_layout:
            raise RuntimeError("Phone display changed. Test the device again.")
        self.checked_at = time.monotonic()

    def read(self, timeout):
        if time.monotonic() - self.checked_at > 2:
            self.check()
        w, h = self.size
        frame = self.source.next_frame(timeout)
        return np.frombuffer(frame, np.uint8).reshape(h, w, 3)

    def identify(self, image):
        return classify(image, self.scene, self.vision, self.boss)

    def calibrate(self, allowed):
        previous = None
        for _ in range(20):
            raw = self.read(3)
            matches = []
            for view in self.views:
                kind = self.identify(view.image(raw))
                if kind in allowed:
                    matches.append((view, kind))
            # The central menu alone cannot distinguish centered vs. full-height layouts.
            if len(matches) == 1 and matches[0] == previous:
                self.view, kind = matches[0]
                self.check()
                return kind
            previous = matches[0] if len(matches) == 1 else None
        raise RuntimeError("No stable SOULS layout. Open the selected boss preparation screen in portrait.")

    def next_frame(self, timeout):
        return self.view.image(self.read(timeout)).tobytes()

    def capture_frames(self, sample):
        # The legacy reader consumes PNG files. Keep phone content in RAM until
        # the frame is positively identified as a game scene.
        image = self.view.image(self.read(3))
        kind = self.identify(image)
        if kind == "unknown":
            guess = self.vision.guess_scene(image)["state"]
            if guess != "victory":
                raise FrameNotReady("Waiting for the SOULS battle screen.")
            self.check()
        self.current_scene = kind
        path = self.source.run_dir / f"sample_{sample:03d}_frames"
        path.mkdir(exist_ok=True)
        frame = path / "frame_001.png"
        ok, png = cv2.imencode(".png", image)
        if not ok:
            raise RuntimeError("Cannot encode game frame.")
        frame.write_bytes(png.tobytes())
        return [frame]

    def wait(self, expected, seconds):
        until = time.monotonic() + seconds
        previous = None
        while time.monotonic() < until:
            current = self.identify(self.view.image(self.read(2)))
            if current == expected and previous == current:
                return
            previous = current
        raise RuntimeError("USB scene changed. No further input sent.")

    def tap(self, coord, hud=None, reader=None):
        api = self.api
        if self.args.dry_run:
            raise RuntimeError("Dry run cannot tap.")
        targets = {api.TAP_START: self.prep, api.TAP_PAUSE: "battle", api.TAP_RESTART: "menu"}
        if self.boss == "zak" and self.args.zak_resume:
            targets[api.TAP_CONTINUE] = "menu"
        if coord not in targets:
            raise RuntimeError("Unsupported phone action.")
        self.check()
        image = self.view.image(self.read(2))
        if self.identify(image) != targets[coord] or (hud is not None and reader.numbers(image) != hud):
            raise RuntimeError("USB scene changed. No further input sent.")
        x, y = self.view.point(coord)
        command(prefix(self.args) + ["shell", "input", "tap", str(x), str(y)], 4)
        if self.boss != "zak":
            if coord == api.TAP_PAUSE:
                self.wait("menu", 4)
            elif coord == api.TAP_RESTART:
                self.wait(self.prep, 12)
            else:
                self.wait("battle", 20)
        return image


def open_phone(api, args, root, run_dir, scene, boss, *, probe=False):
    bind(args)
    vision = api.load_module(root / "outputs" / "mumu-vision-probe.py", "usb_vision") if boss != "zak" else None
    source = PhoneStream(api, args, run_dir, scene, vision, boss)
    try:
        if probe or args.dry_run:
            allowed = {source.prep, "battle", "menu"}
        elif args.zak_resume:
            allowed = {"menu"}
        else:
            allowed = {source.prep if args.start_from_prep else "battle"}
        kind = source.calibrate(allowed)
        api.append_startup_trace(run_dir, f"usb_layout={source.view.rect} scene={kind}")
        return source, kind
    except BaseException:
        source.stop()
        raise
