from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


ROIS = {
    "lv": (585, 25, 125, 55),
    "round": (135, 1165, 130, 70),
    "battle": (40, 230, 640, 640),
    "treant": (288, 721, 152, 189),
    "treant_hp": (295, 735, 165, 90),
    "treant_core_hp": (300, 745, 150, 85),
    "treant_skill": (280, 665, 255, 290),
    "icegirl": (435, 604, 136, 189),
    "icegirl_hp": (440, 610, 145, 90),
    "other_left_hp": (135, 610, 145, 90),
    "other_center_hp": (305, 595, 145, 90),
    "other_lower_left_hp": (330, 650, 175, 115),
    "grid5_hp": (440, 650, 175, 115),
    "grid6_hp": (120, 720, 165, 90),
    "grid8_hp": (435, 720, 165, 90),
    "other_left_body": (124, 608, 141, 166),
    "other_lower_left_body": (330, 650, 175, 215),
    "other_center_body": (280, 581, 155, 206),
    "grid5_body": (440, 650, 155, 215),
    "grid6_body": (120, 720, 155, 190),
    "grid8_body": (435, 720, 155, 190),
    "start_button": (200, 1130, 330, 105),
    "pause_menu": (70, 530, 590, 230),
    "victory_title": (165, 280, 390, 220),
    "victory_confirm": (210, 1040, 300, 120),
    "reward_title": (240, 300, 250, 80),
    "reward_items": (200, 560, 330, 150),
    "reward_hint": (170, 900, 390, 90),
    "torch_counter": (235, 1070, 210, 70),
    "exploring_status": (250, 770, 245, 80),
    "ranking_title": (220, 90, 280, 75),
}

RED_HP_ROIS = {
    "left": (140, 595, 130, 65),
    "center": (305, 615, 120, 72),
    "right": (455, 615, 125, 60),
    "lower_left": (210, 680, 120, 50),
    "grid5": (390, 680, 120, 55),
    "grid6": (140, 725, 130, 50),
    "bottom": (300, 725, 125, 55),
    "grid8": (455, 725, 130, 50),
}

HEX_GLOW_ROIS = {
    "left": (135, 720, 115, 60),
    "center": (295, 565, 115, 110),
    "right": (445, 720, 120, 60),
    "lower_left": (215, 785, 115, 55),
    "grid5": (380, 785, 115, 55),
    "grid6": (145, 845, 110, 55),
    "bottom": (305, 845, 110, 55),
    "grid8": (470, 845, 110, 55),
}

BOSS_JUMP_ROI = (290, 290, 150, 240)
PORTRAIT_ROI = (5, 120, 140, 125)

OTHER_BODY_SCORE_MIN = 0.14
OTHER_LOWER_LEFT_BODY_SCORE_MIN = 0.11


def read_image(path: Path) -> np.ndarray | None:
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
    except OSError:
        return None
    if data.size == 0:
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def write_image(path: Path, image: np.ndarray) -> None:
    ok, data = cv2.imencode(path.suffix or ".png", image)
    if not ok:
        raise RuntimeError(f"Could not encode image: {path}")
    data.tofile(str(path))


def crop_xywh(image: np.ndarray, xywh: tuple[int, int, int, int]) -> np.ndarray:
    x, y, w, h = xywh
    return image[y : y + h, x : x + w]


def text_mask(roi: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    # The game UI text is bright on a dark background. Otsu adapts well across
    # pause/menu/battle lighting changes without requiring OCR.
    _, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    kernel = np.ones((2, 2), np.uint8)
    return cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)


def component_boxes(mask: np.ndarray, min_area: int = 8) -> list[dict[str, int]]:
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    boxes: list[dict[str, int]] = []
    for label in range(1, count):
        x, y, w, h, area = [int(v) for v in stats[label]]
        if area < min_area:
            continue
        boxes.append({"x": x, "y": y, "w": w, "h": h, "area": area})
    boxes.sort(key=lambda box: (box["x"], box["y"]))
    return boxes


def draw_boxes(roi: np.ndarray, boxes: list[dict[str, int]]) -> np.ndarray:
    out = roi.copy()
    for box in boxes:
        x, y, w, h = box["x"], box["y"], box["w"], box["h"]
        cv2.rectangle(out, (x, y), (x + w, y + h), (0, 255, 255), 1)
    return out


def color_ratio_hsv(
    roi: np.ndarray,
    lower: tuple[int, int, int],
    upper: tuple[int, int, int],
) -> float:
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array(lower, dtype=np.uint8), np.array(upper, dtype=np.uint8))
    return float(cv2.countNonZero(mask)) / float(mask.size)


def bright_ratio(roi: np.ndarray, threshold: int = 160) -> float:
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    return float(np.count_nonzero(gray > threshold)) / float(gray.size)


def ratio(roi: np.ndarray, mask: np.ndarray) -> float:
    return float(cv2.countNonZero(mask)) / float(mask.size)


def character_metrics(image: np.ndarray) -> dict[str, object]:
    treant = crop_xywh(image, ROIS["treant"])
    treant_hp = crop_xywh(image, ROIS["treant_hp"])
    treant_core_hp = crop_xywh(image, ROIS["treant_core_hp"])
    treant_skill = crop_xywh(image, ROIS["treant_skill"])
    icegirl = crop_xywh(image, ROIS["icegirl"])
    icegirl_hp = crop_xywh(image, ROIS["icegirl_hp"])
    other_left_hp = crop_xywh(image, ROIS["other_left_hp"])
    other_center_hp = crop_xywh(image, ROIS["other_center_hp"])
    other_lower_left_hp = crop_xywh(image, ROIS["other_lower_left_hp"])
    grid5_hp = crop_xywh(image, ROIS["grid5_hp"])
    grid6_hp = crop_xywh(image, ROIS["grid6_hp"])
    grid8_hp = crop_xywh(image, ROIS["grid8_hp"])
    other_left_body = crop_xywh(image, ROIS["other_left_body"])
    other_lower_left_body = crop_xywh(image, ROIS["other_lower_left_body"])
    other_center_body = crop_xywh(image, ROIS["other_center_body"])
    grid5_body = crop_xywh(image, ROIS["grid5_body"])
    grid6_body = crop_xywh(image, ROIS["grid6_body"])
    grid8_body = crop_xywh(image, ROIS["grid8_body"])

    def hsv_mask(
        roi: np.ndarray,
        lower: tuple[int, int, int],
        upper: tuple[int, int, int],
    ) -> np.ndarray:
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        return cv2.inRange(hsv, np.array(lower, dtype=np.uint8), np.array(upper, dtype=np.uint8))

    def hp_mask(roi: np.ndarray) -> np.ndarray:
        red = hsv_mask(roi, hp_red_lo, hp_red_hi)
        yellow = hsv_mask(roi, hp_yellow_lo, hp_yellow_hi)
        return cv2.bitwise_or(red, yellow)

    def hp_bar_score(roi: np.ndarray) -> float:
        mask = hp_mask(roi)
        count, _labels, stats, _centroids = cv2.connectedComponentsWithStats(mask, 8)
        best = 0
        for idx in range(1, count):
            _x, _y, w, h, area = [int(v) for v in stats[idx]]
            density = area / float(w * h) if w and h else 0.0
            # Real HP bars are compact horizontal bands. Large full-ROI skill
            # effects are deliberately rejected here.
            if w >= 25 and 4 <= h <= 28 and density >= 0.45:
                best = max(best, area)
        return float(best) / float(mask.size)

    def hp_horizontal_metrics(roi: np.ndarray) -> tuple[float, int, float]:
        mask = hp_mask(roi)
        row_runs: list[int] = []
        for row in mask > 0:
            xs = np.flatnonzero(row)
            if xs.size == 0:
                continue
            splits = np.where(np.diff(xs) > 1)[0]
            starts = np.r_[0, splits + 1]
            ends = np.r_[splits, xs.size - 1]
            run_lengths = xs[ends] - xs[starts] + 1
            row_runs.append(int(np.max(run_lengths)))

        strong_runs = [run for run in row_runs if run >= 20]
        if len(strong_runs) < 3 or mask.shape[1] == 0:
            score = 0.0
        else:
            top_runs = sorted(strong_runs, reverse=True)[:8]
            score = float(np.median(top_runs)) / float(mask.shape[1])

        hp_ratio = float(cv2.countNonZero(mask)) / float(mask.size) if mask.size else 0.0
        return score, len(strong_runs), hp_ratio

    def body_presence_metrics(roi: np.ndarray) -> tuple[float, float, float, float]:
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        bright = float(np.count_nonzero(gray > 105)) / float(gray.size) if gray.size else 0.0
        edge_mask = cv2.Canny(gray, 40, 120)
        edge = float(cv2.countNonZero(edge_mask)) / float(edge_mask.size) if edge_mask.size else 0.0
        contrast = float(np.std(gray)) / 255.0 if gray.size else 0.0
        score = edge * 0.45 + contrast * 0.35 + bright * 0.20
        return score, bright, edge, contrast

    # Health bars use saturated red/yellow-orange. Character bodies are noisier,
    # so HP bar evidence carries more weight than costume/body color.
    hp_red_lo = (0, 80, 90)
    hp_red_hi = (12, 255, 255)
    hp_yellow_lo = (15, 70, 90)
    hp_yellow_hi = (40, 255, 255)

    treant_hp_ratio = ratio(treant_hp, hp_mask(treant_hp))
    icegirl_hp_ratio = ratio(icegirl_hp, hp_mask(icegirl_hp))
    treant_bar_score = hp_bar_score(treant_hp)
    treant_core_bar_score = hp_bar_score(treant_core_hp)
    icegirl_bar_score = hp_bar_score(icegirl_hp)
    treant_horizontal_score, treant_horizontal_rows, treant_horizontal_ratio = hp_horizontal_metrics(treant_hp)
    treant_body_score, treant_body_bright, treant_body_edge, treant_body_contrast = body_presence_metrics(treant)
    other_left_score, other_left_rows, other_left_ratio = hp_horizontal_metrics(other_left_hp)
    other_center_score, other_center_rows, other_center_ratio = hp_horizontal_metrics(other_center_hp)
    (
        other_lower_left_score,
        other_lower_left_rows,
        other_lower_left_ratio,
    ) = hp_horizontal_metrics(other_lower_left_hp)
    other_left_body_score, other_left_bright, other_left_edge, other_left_contrast = body_presence_metrics(other_left_body)
    (
        other_lower_left_body_score,
        other_lower_left_bright,
        other_lower_left_edge,
        other_lower_left_contrast,
    ) = body_presence_metrics(other_lower_left_body)
    (
        other_center_body_score,
        other_center_bright,
        other_center_edge,
        other_center_contrast,
    ) = body_presence_metrics(other_center_body)

    treant_green_ratio = color_ratio_hsv(treant, (35, 35, 45), (95, 255, 255))
    treant_skill_green_ratio = color_ratio_hsv(treant_skill, (35, 35, 45), (95, 255, 255))
    icegirl_pale_ratio = ratio(
        icegirl,
        hsv_mask(icegirl, (85, 10, 105), (135, 120, 255)),
    ) + ratio(
        icegirl,
        hsv_mask(icegirl, (0, 0, 140), (180, 65, 255)),
    )
    icegirl_skill_blue_ratio = ratio(
        icegirl,
        hsv_mask(icegirl, (85, 45, 70), (135, 255, 255)),
    )

    def build_slot_metrics(
        body_roi: np.ndarray,
        hp_roi: np.ndarray,
        *,
        core_hp_roi: np.ndarray | None = None,
        skill_roi: np.ndarray | None = None,
        body_alive_min: float = OTHER_BODY_SCORE_MIN,
    ) -> dict[str, object]:
        hp_color = ratio(hp_roi, hp_mask(hp_roi))
        hp_bar = hp_bar_score(hp_roi)
        hp_horizontal_score, hp_horizontal_rows, hp_horizontal_ratio = hp_horizontal_metrics(hp_roi)
        core_hp_bar = hp_bar_score(core_hp_roi if core_hp_roi is not None else hp_roi)
        body_score, body_bright, body_edge, body_contrast = body_presence_metrics(body_roi)
        green_ratio = color_ratio_hsv(body_roi, (35, 35, 45), (95, 255, 255))
        skill_green_ratio = color_ratio_hsv(
            skill_roi if skill_roi is not None else body_roi,
            (35, 35, 45),
            (95, 255, 255),
        )
        pale_ratio = ratio(
            body_roi,
            hsv_mask(body_roi, (85, 10, 105), (135, 120, 255)),
        ) + ratio(
            body_roi,
            hsv_mask(body_roi, (0, 0, 140), (180, 65, 255)),
        )
        skill_blue_ratio = ratio(
            body_roi,
            hsv_mask(body_roi, (85, 45, 70), (135, 255, 255)),
        )
        hp_alive = hp_horizontal_score > 0.18 or hp_bar > 0.01 or core_hp_bar > 0.01
        body_alive = body_score > body_alive_min
        alive = (
            hp_alive
            or body_alive
            or pale_ratio > 0.04
            or green_ratio > 0.0025
            or skill_green_ratio > 0.045
        )
        return {
            "alive_guess": bool(alive),
            "hp_alive_guess": bool(hp_alive),
            "hp_color_ratio": round(hp_color, 4),
            "hp_bar_score": round(hp_bar, 4),
            "hp_horizontal_score": round(hp_horizontal_score, 4),
            "hp_horizontal_rows": hp_horizontal_rows,
            "hp_horizontal_color_ratio": round(hp_horizontal_ratio, 4),
            "core_hp_bar_score": round(core_hp_bar, 4),
            "body_alive_guess": bool(body_alive),
            "body_score": round(body_score, 4),
            "body_bright_ratio": round(body_bright, 4),
            "body_edge_ratio": round(body_edge, 4),
            "body_contrast": round(body_contrast, 4),
            "green_ratio": round(green_ratio, 4),
            "skill_green_ratio": round(skill_green_ratio, 4),
            "pale_ratio": round(pale_ratio, 4),
            "skill_blue_ratio": round(skill_blue_ratio, 4),
        }

    slots = {
        "left": build_slot_metrics(other_left_body, other_left_hp),
        "center": build_slot_metrics(other_center_body, other_center_hp),
        "right": build_slot_metrics(icegirl, icegirl_hp),
        "lower_left": build_slot_metrics(
            other_lower_left_body,
            other_lower_left_hp,
            body_alive_min=OTHER_LOWER_LEFT_BODY_SCORE_MIN,
        ),
        "grid5": build_slot_metrics(
            grid5_body,
            grid5_hp,
            body_alive_min=OTHER_LOWER_LEFT_BODY_SCORE_MIN,
        ),
        "grid6": build_slot_metrics(
            grid6_body,
            grid6_hp,
            body_alive_min=OTHER_LOWER_LEFT_BODY_SCORE_MIN,
        ),
        "bottom": build_slot_metrics(
            treant,
            treant_hp,
            core_hp_roi=treant_core_hp,
            skill_roi=treant_skill,
            body_alive_min=OTHER_LOWER_LEFT_BODY_SCORE_MIN,
        ),
        "grid8": build_slot_metrics(
            grid8_body,
            grid8_hp,
            body_alive_min=OTHER_LOWER_LEFT_BODY_SCORE_MIN,
        ),
    }

    def red_hp_run_metrics(
        roi: np.ndarray,
        min_run: int = 16,
    ) -> tuple[int, int, float]:
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        mask1 = cv2.inRange(
            hsv,
            np.array((0, 95, 90), dtype=np.uint8),
            np.array((12, 255, 255), dtype=np.uint8),
        )
        mask2 = cv2.inRange(
            hsv,
            np.array((168, 95, 90), dtype=np.uint8),
            np.array((180, 255, 255), dtype=np.uint8),
        )
        mask = cv2.bitwise_or(mask1, mask2)

        red_rows = 0
        max_run = 0
        for row in mask > 0:
            xs = np.flatnonzero(row)
            if xs.size == 0:
                continue
            splits = np.where(np.diff(xs) > 1)[0]
            starts = np.r_[0, splits + 1]
            ends = np.r_[splits, xs.size - 1]
            run_lengths = xs[ends] - xs[starts] + 1
            best_row_run = int(np.max(run_lengths))
            if best_row_run >= min_run:
                red_rows += 1
            if best_row_run > max_run:
                max_run = best_row_run

        red_ratio = float(cv2.countNonZero(mask)) / float(mask.size) if mask.size else 0.0
        return red_rows, max_run, red_ratio

    boss_jump_roi = crop_xywh(image, BOSS_JUMP_ROI)
    boss_jump_rows, boss_jump_max_run, boss_jump_red_ratio = red_hp_run_metrics(
        boss_jump_roi,
        min_run=18,
    )
    boss_jump_green_ratio = color_ratio_hsv(boss_jump_roi, (35, 70, 90), (85, 255, 255))
    portrait_roi = crop_xywh(image, PORTRAIT_ROI)
    portrait_green_ratio = color_ratio_hsv(portrait_roi, (35, 60, 70), (85, 255, 255))

    def red_boss_slot_metrics(slot_name: str) -> dict[str, object]:
        hp_roi = crop_xywh(image, RED_HP_ROIS[slot_name])
        glow_roi = crop_xywh(image, HEX_GLOW_ROIS[slot_name])
        red_rows, max_run, red_ratio = red_hp_run_metrics(hp_roi, min_run=16)

        gray_glow = cv2.cvtColor(glow_roi, cv2.COLOR_BGR2GRAY)
        glow_ratio = (
            float(np.count_nonzero(gray_glow > 200)) / float(gray_glow.size)
            if gray_glow.size
            else 0.0
        )
        alive = (red_rows >= 3) or (red_ratio >= 0.035) or (glow_ratio >= 0.14)
        if not alive and slot_name == "center":
            if (red_rows >= 2 and red_ratio >= 0.02) or (
                boss_jump_green_ratio >= 0.10 and portrait_green_ratio >= 0.08
            ):
                alive = True
        if not alive and slot_name in ("right", "bottom"):
            if (
                boss_jump_rows >= 3
                or boss_jump_green_ratio >= 0.06
                or portrait_green_ratio >= 0.06
            ):
                alive = True
        return {
            "red_boss_alive_guess": bool(alive),
            "red_hp_rows": int(red_rows),
            "red_hp_max_run": int(max_run),
            "red_hp_ratio": round(red_ratio, 4),
            "hex_glow_ratio": round(glow_ratio, 4),
            "boss_jump_rows": int(boss_jump_rows),
            "boss_jump_red_ratio": round(boss_jump_red_ratio, 4),
            "boss_jump_green_ratio": round(boss_jump_green_ratio, 4),
            "portrait_green_ratio": round(portrait_green_ratio, 4),
        }

    for slot_name, slot_data in slots.items():
        slot_data.update(red_boss_slot_metrics(slot_name))

    treant_alive = (
        treant_bar_score > 0.01
        or treant_core_bar_score > 0.01
        or treant_green_ratio > 0.0025
        or treant_skill_green_ratio > 0.045
    )
    icegirl_alive = icegirl_bar_score > 0.01 or icegirl_pale_ratio > 0.04
    other_left_hp_alive = other_left_score > 0.18
    other_center_hp_alive = other_center_score > 0.18
    other_lower_left_hp_alive = other_lower_left_score > 0.18
    other_left_body_alive = other_left_body_score > OTHER_BODY_SCORE_MIN
    other_lower_left_body_alive = (
        other_lower_left_body_score > OTHER_LOWER_LEFT_BODY_SCORE_MIN
    )
    other_center_body_alive = other_center_body_score > OTHER_BODY_SCORE_MIN
    other_left_alive = other_left_hp_alive or other_left_body_alive
    other_lower_left_alive = other_lower_left_hp_alive or other_lower_left_body_alive
    other_center_alive = other_center_hp_alive or other_center_body_alive
    other_allies_alive = other_left_alive and other_lower_left_alive and other_center_alive

    return {
        "treant": {
            "alive_guess": bool(treant_alive),
            "hp_color_ratio": round(treant_hp_ratio, 4),
            "hp_bar_score": round(treant_bar_score, 4),
            "hp_horizontal_score": round(treant_horizontal_score, 4),
            "hp_horizontal_rows": treant_horizontal_rows,
            "hp_horizontal_color_ratio": round(treant_horizontal_ratio, 4),
            "core_hp_bar_score": round(treant_core_bar_score, 4),
            "green_ratio": round(treant_green_ratio, 4),
            "skill_green_ratio": round(treant_skill_green_ratio, 4),
            "body_score": round(treant_body_score, 4),
            "body_bright_ratio": round(treant_body_bright, 4),
            "body_edge_ratio": round(treant_body_edge, 4),
            "body_contrast": round(treant_body_contrast, 4),
        },
        "icegirl": {
            "alive_guess": bool(icegirl_alive),
            "hp_color_ratio": round(icegirl_hp_ratio, 4),
            "hp_bar_score": round(icegirl_bar_score, 4),
            "pale_ratio": round(icegirl_pale_ratio, 4),
            "skill_blue_ratio": round(icegirl_skill_blue_ratio, 4),
        },
        "other_left": {
            "alive_guess": bool(other_left_alive),
            "hp_alive_guess": bool(other_left_hp_alive),
            "hp_horizontal_score": round(other_left_score, 4),
            "hp_horizontal_rows": other_left_rows,
            "hp_color_ratio": round(other_left_ratio, 4),
            "body_alive_guess": bool(other_left_body_alive),
            "body_score": round(other_left_body_score, 4),
            "body_bright_ratio": round(other_left_bright, 4),
            "body_edge_ratio": round(other_left_edge, 4),
            "body_contrast": round(other_left_contrast, 4),
        },
        "other_lower_left": {
            "alive_guess": bool(other_lower_left_alive),
            "hp_alive_guess": bool(other_lower_left_hp_alive),
            "hp_horizontal_score": round(other_lower_left_score, 4),
            "hp_horizontal_rows": other_lower_left_rows,
            "hp_color_ratio": round(other_lower_left_ratio, 4),
            "body_alive_guess": bool(other_lower_left_body_alive),
            "body_score": round(other_lower_left_body_score, 4),
            "body_bright_ratio": round(other_lower_left_bright, 4),
            "body_edge_ratio": round(other_lower_left_edge, 4),
            "body_contrast": round(other_lower_left_contrast, 4),
        },
        "other_center": {
            "alive_guess": bool(other_center_alive),
            "hp_alive_guess": bool(other_center_hp_alive),
            "hp_horizontal_score": round(other_center_score, 4),
            "hp_horizontal_rows": other_center_rows,
            "hp_color_ratio": round(other_center_ratio, 4),
            "body_alive_guess": bool(other_center_body_alive),
            "body_score": round(other_center_body_score, 4),
            "body_bright_ratio": round(other_center_bright, 4),
            "body_edge_ratio": round(other_center_edge, 4),
            "body_contrast": round(other_center_contrast, 4),
        },
        "other_allies": {
            "alive_guess": bool(other_allies_alive),
            "slots_alive": {
                "left": bool(other_left_alive),
                "lower_left": bool(other_lower_left_alive),
                "center": bool(other_center_alive),
            },
        },
        "red_boss_slots_alive": {
            slot_name: bool(slot_data.get("red_boss_alive_guess", False))
            for slot_name, slot_data in slots.items()
        },
        "red_boss_alive_count": sum(
            1 for slot_data in slots.values() if bool(slot_data.get("red_boss_alive_guess", False))
        ),
        "slots": slots,
    }


def guess_scene(image: np.ndarray) -> dict[str, object]:
    start_roi = crop_xywh(image, ROIS["start_button"])
    pause_roi = crop_xywh(image, ROIS["pause_menu"])
    round_roi = crop_xywh(image, ROIS["round"])
    victory_title_roi = crop_xywh(image, ROIS["victory_title"])
    victory_confirm_roi = crop_xywh(image, ROIS["victory_confirm"])
    reward_title_roi = crop_xywh(image, ROIS["reward_title"])
    reward_items_roi = crop_xywh(image, ROIS["reward_items"])
    reward_hint_roi = crop_xywh(image, ROIS["reward_hint"])
    torch_counter_roi = crop_xywh(image, ROIS["torch_counter"])
    exploring_status_roi = crop_xywh(image, ROIS["exploring_status"])
    ranking_title_roi = crop_xywh(image, ROIS["ranking_title"])

    # Gold/orange UI buttons dominate the bottom-center start button on prep.
    gold_ratio = color_ratio_hsv(start_roi, (8, 40, 80), (35, 255, 255))
    start_bright = bright_ratio(start_roi, 120)

    # Pause menu has three large circular buttons with bright icons/text.
    pause_bright = bright_ratio(pause_roi, 135)
    pause_orange = color_ratio_hsv(pause_roi, (5, 80, 120), (25, 255, 255))

    # Battle round text is small, bright text on a dark area; the prep start
    # button area is much brighter and gold-heavy.
    round_gold = color_ratio_hsv(round_roi, (8, 40, 80), (35, 255, 255))
    round_bright = bright_ratio(round_roi, 150)
    round_components = len(component_boxes(text_mask(round_roi), min_area=30))

    victory_title_bright = bright_ratio(victory_title_roi, 160)
    victory_title_gold = color_ratio_hsv(victory_title_roi, (8, 40, 80), (35, 255, 255))
    victory_title_pink = color_ratio_hsv(victory_title_roi, (145, 40, 120), (179, 255, 255))
    victory_confirm_gold = color_ratio_hsv(victory_confirm_roi, (8, 40, 80), (35, 255, 255))
    reward_title_gold = color_ratio_hsv(reward_title_roi, (8, 40, 80), (35, 255, 255))
    reward_items_bright = bright_ratio(reward_items_roi, 150)
    reward_items_blue = color_ratio_hsv(reward_items_roi, (90, 50, 80), (130, 255, 255))
    reward_items_pink = color_ratio_hsv(reward_items_roi, (135, 40, 80), (179, 255, 255))
    reward_hint_bright = bright_ratio(reward_hint_roi, 150)
    torch_counter_bright = bright_ratio(torch_counter_roi, 120)
    exploring_status_gold = color_ratio_hsv(exploring_status_roi, (8, 40, 80), (35, 255, 255))
    ranking_title_gold = color_ratio_hsv(ranking_title_roi, (8, 40, 80), (35, 255, 255))

    if (
        victory_title_bright > 0.05
        and victory_title_gold > 0.18
        and victory_confirm_gold > 0.20
    ):
        state = "victory"
    elif (
        gold_ratio < 0.02
        and round_bright < 0.005
        and reward_title_gold > 0.08
        and reward_hint_bright > 0.025
        and reward_items_bright > 0.025
        and (reward_items_blue + reward_items_pink) > 0.04
    ):
        state = "reward"
    elif gold_ratio > 0.35 and torch_counter_bright > 0.04 and exploring_status_gold > 0.25:
        state = "exploring"
    elif gold_ratio > 0.35 and torch_counter_bright > 0.04:
        state = "no_resource"
    elif gold_ratio > 0.35:
        state = "prep"
    elif gold_ratio > 0.03 and round_bright < 0.005 and pause_orange < 0.015:
        state = "prep"
    elif round_bright > 0.012 and round_gold < 0.25:
        state = "battle"
    elif start_bright < 0.01 and ranking_title_gold > 0.08 and pause_bright > 0.04 and pause_orange > 0.02:
        state = "ranking"
    elif pause_orange > 0.015:
        state = "pause_or_menu"
    else:
        state = "unknown"

    return {
        "state": state,
        "metrics": {
            "start_button_gold_ratio": round(gold_ratio, 4),
            "start_button_bright_ratio": round(start_bright, 4),
            "pause_bright_ratio": round(pause_bright, 4),
            "pause_orange_ratio": round(pause_orange, 4),
            "round_gold_ratio": round(round_gold, 4),
            "round_bright_ratio": round(round_bright, 4),
            "round_components": round_components,
            "victory_title_bright_ratio": round(victory_title_bright, 4),
            "victory_title_gold_ratio": round(victory_title_gold, 4),
            "victory_title_pink_ratio": round(victory_title_pink, 4),
            "victory_confirm_gold_ratio": round(victory_confirm_gold, 4),
            "reward_title_gold_ratio": round(reward_title_gold, 4),
            "reward_items_bright_ratio": round(reward_items_bright, 4),
            "reward_items_blue_ratio": round(reward_items_blue, 4),
            "reward_items_pink_ratio": round(reward_items_pink, 4),
            "reward_hint_bright_ratio": round(reward_hint_bright, 4),
            "torch_counter_bright_ratio": round(torch_counter_bright, 4),
            "exploring_status_gold_ratio": round(exploring_status_gold, 4),
            "ranking_title_gold_ratio": round(ranking_title_gold, 4),
        },
    }


def probe(frame_path: Path, out_dir: Path) -> dict[str, object]:
    image = read_image(frame_path)
    if image is None:
        raise SystemExit(f"Could not read frame: {frame_path}")

    out_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, object] = {
        "frame": str(frame_path),
        "shape": {"height": int(image.shape[0]), "width": int(image.shape[1])},
        "scene_guess": guess_scene(image),
        "characters": character_metrics(image),
        "rois": {},
    }

    rois_result: dict[str, object] = {}
    for name, xywh in ROIS.items():
        roi = crop_xywh(image, xywh)
        roi_path = out_dir / f"{name}_roi.png"
        write_image(roi_path, roi)

        entry: dict[str, object] = {
            "xywh": list(xywh),
            "roi": str(roi_path),
        }

        if name in {"lv", "round"}:
            mask = text_mask(roi)
            boxes = component_boxes(mask)
            mask_path = out_dir / f"{name}_mask.png"
            boxes_path = out_dir / f"{name}_boxes.png"
            write_image(mask_path, mask)
            write_image(boxes_path, draw_boxes(roi, boxes))
            entry.update(
                {
                    "mask": str(mask_path),
                    "boxes_debug": str(boxes_path),
                    "components": boxes,
                }
            )

        rois_result[name] = entry

    result["rois"] = rois_result
    json_path = out_dir / "vision_probe.json"
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    result["json"] = str(json_path)
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--frame", default="work/mumu_live_stream/latest_frame.png")
    parser.add_argument("--out-dir", default="work/mumu_vision_probe")
    args = parser.parse_args()

    result = probe(Path(args.frame), Path(args.out_dir))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
