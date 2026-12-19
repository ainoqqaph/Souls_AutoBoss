from __future__ import annotations

import importlib.util
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]


def load_vision():
    path = Path(__file__).with_name("mumu-vision-probe.py")
    spec = importlib.util.spec_from_file_location("mumu_vision_probe", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_lv_reader():
    path = Path(__file__).with_name("mumu-read-lv-template.py")
    spec = importlib.util.spec_from_file_location("mumu_read_lv_template", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_party_frame() -> np.ndarray:
    # Synthetic health bands and a textured center body avoid shipping player captures.
    frame = np.zeros((1280, 720, 3), dtype=np.uint8)
    frame[620:628, 145:249] = (0, 210, 255)
    frame[605:613, 320:413] = (0, 210, 255)
    frame[708:716, 440:499] = (0, 210, 255)
    frame[690:787, 280:435:4] = 255
    frame[690:787, 281:435:4] = 255
    return frame


def build_icegirl_hp_frame() -> np.ndarray:
    frame = np.zeros((1280, 720, 3), dtype=np.uint8)
    cv2.rectangle(frame, (400, 665), (520, 682), (0, 210, 255), -1)
    return frame


def build_icegirl_skill_frame() -> np.ndarray:
    frame = np.zeros((1280, 720, 3), dtype=np.uint8)
    x, y, w, h = (400, 630, 170, 210)
    frame[y : y + h, x : x + w] = (145, 70, 25)
    cv2.rectangle(frame, (x, y), (x + w, y + h), (180, 110, 40), -1)
    cv2.ellipse(frame, (485, 735), (42, 80), 0, 0, 360, (235, 235, 240), -1)
    return frame


def assert_scenes(vision) -> None:
    gold, blue, white = (0, 190, 255), (255, 190, 110), (255, 255, 255)
    cases = {
        "victory": {"victory_title": gold, "victory_confirm": gold},
        "reward": {"reward_title": gold, "reward_hint": white, "reward_items": blue},
        "no_resource": {"start_button": gold, "torch_counter": white},
        "exploring": {"start_button": gold, "torch_counter": white, "exploring_status": gold},
        "ranking": {"ranking_title": gold, "pause_menu": gold},
    }
    for expected, regions in cases.items():
        frame = np.zeros((1280, 720, 3), dtype=np.uint8)
        for region, color in regions.items():
            x, y, width, height = vision.ROIS[region]
            frame[y:y+height, x:x+width] = color
        scene = vision.guess_scene(frame)
        if scene["state"] != expected:
            raise AssertionError(f"expected {expected} scene, got {scene}")


def main() -> None:
    vision = load_vision()
    lv_reader = load_lv_reader()

    lv46 = lv_reader.read_lv(ROOT, ROOT / "work" / "mumu_vision_probe" / "lv46_roi.png")
    if lv46["lv"] != 46:
        raise AssertionError(f"expected LV46 template sample to read 46, got {lv46}")

    lv61 = lv_reader.read_lv(ROOT, ROOT / "work" / "mumu_vision_probe" / "lv61_roi.png")
    if lv61["lv"] != 61:
        raise AssertionError(f"expected LV61 template sample to read 61, got {lv61}")

    alive_frame = build_party_frame()
    alive = vision.character_metrics(alive_frame)
    if not alive["other_allies"]["alive_guess"]:
        raise AssertionError(f"expected other allies alive, got {alive['other_allies']}")
    if (
        not alive["other_left"]["alive_guess"]
        or not alive["other_lower_left"]["alive_guess"]
        or not alive["other_center"]["alive_guess"]
    ):
        raise AssertionError(
            "expected all other ally slots alive, got "
            f"left={alive['other_left']} lower_left={alive['other_lower_left']} center={alive['other_center']}"
        )

    lower_left_dead_frame = alive_frame.copy()
    x, y, w, h = vision.ROIS["other_lower_left_body"]
    lower_left_dead_frame[y : y + h, x : x + w] = 0
    x, y, w, h = vision.ROIS["other_lower_left_hp"]
    lower_left_dead_frame[y : y + h, x : x + w] = 0
    lower_left_dead = vision.character_metrics(lower_left_dead_frame)
    if lower_left_dead["other_allies"]["alive_guess"] or lower_left_dead["other_lower_left"]["alive_guess"]:
        raise AssertionError(f"expected lower-left ally death, got {lower_left_dead['other_allies']}")

    center_hp_hidden_frame = alive_frame.copy()
    x, y, w, h = vision.ROIS["other_center_hp"]
    center_hp_hidden_frame[y : y + h, x : x + w] = 0
    center_hp_hidden = vision.character_metrics(center_hp_hidden_frame)
    if not center_hp_hidden["other_allies"]["alive_guess"] or not center_hp_hidden["other_center"]["alive_guess"]:
        raise AssertionError(
            f"expected center ally alive from body when HP is hidden, got {center_hp_hidden['other_center']}"
        )

    center_dead_frame = center_hp_hidden_frame.copy()
    x, y, w, h = vision.ROIS["other_center_body"]
    center_dead_frame[y : y + h, x : x + w] = 0
    center_dead = vision.character_metrics(center_dead_frame)
    if center_dead["other_allies"]["alive_guess"] or center_dead["other_center"]["alive_guess"]:
        raise AssertionError(f"expected center ally death, got {center_dead['other_allies']}")

    icegirl_hp_frame = build_icegirl_hp_frame()
    icegirl_metrics = vision.character_metrics(icegirl_hp_frame)["icegirl"]
    if icegirl_metrics["hp_bar_score"] <= 0.01:
        raise AssertionError(f"expected icegirl upper HP band to be detected, got {icegirl_metrics}")

    icegirl_skill_frame = build_icegirl_skill_frame()
    icegirl_skill = vision.character_metrics(icegirl_skill_frame)["icegirl"]
    if icegirl_skill["skill_blue_ratio"] < 0.20:
        raise AssertionError(f"expected icegirl skill blue overlay to be detected, got {icegirl_skill}")

    if not icegirl_metrics["alive_guess"]:
        raise AssertionError(f"expected icegirl alive from HP bar, got {icegirl_metrics}")
    assert_scenes(vision)

    print("PASS other ally HP/body vision smoke test")


if __name__ == "__main__":
    main()
