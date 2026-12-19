from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


DIGIT_CROP = (46, 6, 62, 44)  # x, y, w, h inside the 125x55 LV ROI
TEMPLATE_SAMPLES = [
    ("work/mumu_vision_probe/lv34_roi.png", "34"),
    ("work/mumu_vision_probe/lv_sample002_roi.png", "35"),
    ("work/mumu_vision_probe/lv39_roi.png", "39"),
    ("work/mumu_vision_probe/lv_sample008_roi.png", "40"),
    ("work/mumu_vision_probe/lv46_roi.png", "46"),
    ("work/mumu_vision_probe/lv_probe_frame_roi.png", "47"),
    ("work/mumu_vision_probe/lv_live_stream_roi.png", "48"),
    ("work/mumu_vision_probe/lv51_roi.png", "51"),
    ("work/mumu_vision_probe/lv52_menu_roi.png", "52"),
    ("work/mumu_vision_probe/lv53_roi.png", "53"),
    ("work/mumu_vision_probe/lv54_roi.png", "54"),
    ("work/mumu_vision_probe/lv61_roi.png", "61"),
]


def read_image(path: Path) -> np.ndarray | None:
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
    except OSError:
        return None
    if data.size == 0:
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def preprocess_digit(image: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    _, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return cv2.resize(mask, (32, 48), interpolation=cv2.INTER_AREA)


def split_digits(roi: np.ndarray) -> list[np.ndarray]:
    x, y, w, h = DIGIT_CROP
    crop = roi[y : y + h, x : x + w]
    left = crop[:, : w // 2]
    right = crop[:, w // 2 :]
    return [left, right]


def load_templates(root: Path) -> dict[str, list[np.ndarray]]:
    templates: dict[str, list[np.ndarray]] = {}
    for rel_path, label in TEMPLATE_SAMPLES:
        path = root / rel_path
        image = read_image(path)
        if image is None:
            continue
        digits = split_digits(image)
        for digit_image, digit_label in zip(digits, label):
            templates.setdefault(digit_label, []).append(preprocess_digit(digit_image))
    return templates


def score_digit(candidate: np.ndarray, template: np.ndarray) -> float:
    # Match binary shape. 1.0 means identical.
    cand = candidate.astype(np.float32) / 255.0
    tmpl = template.astype(np.float32) / 255.0
    return 1.0 - float(np.mean(np.abs(cand - tmpl)))


def classify_digit(candidate_image: np.ndarray, templates: dict[str, list[np.ndarray]]) -> tuple[str | None, float]:
    candidate = preprocess_digit(candidate_image)
    best_digit: str | None = None
    best_score = -1.0
    for digit, digit_templates in templates.items():
        for template in digit_templates:
            score = score_digit(candidate, template)
            if score > best_score:
                best_score = score
                best_digit = digit
    return best_digit, best_score


def read_lv(root: Path, image_path: Path) -> dict[str, object]:
    templates = load_templates(root)
    if not templates:
        raise SystemExit("No templates loaded")

    image = read_image(image_path)
    if image is None:
        raise SystemExit(f"Could not read LV ROI: {image_path}")

    digits = split_digits(image)
    classified = [classify_digit(digit, templates) for digit in digits]
    text = "".join(digit or "?" for digit, _ in classified)
    scores = [score for _, score in classified]
    min_score = min(scores) if scores else 0.0
    value = int(text) if text.isdigit() and min_score >= 0.86 else None

    return {
        "lv": value,
        "text": text,
        "scores": [round(score, 4) for score in scores],
        "min_score": round(min_score, 4),
        "templates": {digit: len(items) for digit, items in templates.items()},
        "source": str(image_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--image", default="work/mumu_live_stream/latest_lv_roi.png")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    image = Path(args.image)
    if not image.is_absolute():
        image = root / image
    print(json.dumps(read_lv(root, image), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
