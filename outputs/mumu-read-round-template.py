from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


MAX_CURRENT_ROUND_CENTER_X = 56
MIN_DIGIT_AREA = 40
TEMPLATE_SAMPLES = [
    ("work/mumu_vision_probe/round1_roi.png", "1"),
    ("work/mumu_vision_probe/round2_roi.png", "2"),
    ("work/mumu_vision_probe/round3_roi.png", "3"),
    ("work/mumu_vision_probe/round4_roi.png", "4"),
    ("work/mumu_vision_probe/round5_roi.png", "5"),
    ("work/mumu_vision_probe/round6_roi.png", "6"),
    ("work/mumu_vision_probe/round7_roi.png", "7"),
    ("work/mumu_vision_probe/round8_roi.png", "8"),
    ("work/mumu_vision_probe/round9_roi.png", "9"),
    ("work/mumu_vision_probe/round10_roi.png", "10"),
    ("work/mumu_vision_probe/round11_roi.png", "11"),
    ("work/mumu_vision_probe/round12_roi.png", "12"),
    ("work/mumu_vision_probe/round13_roi.png", "13"),
    ("work/mumu_vision_probe/round14_roi.png", "14"),
    ("work/mumu_vision_probe/round15_roi.png", "15"),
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


def extract_digit_boxes(roi: np.ndarray) -> list[tuple[int, int, int, int]]:
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    mask = cv2.inRange(gray, 60, 255)
    count, _labels, stats, _centroids = cv2.connectedComponentsWithStats(mask, 8)
    boxes: list[tuple[int, int, int, int]] = []
    for idx in range(1, count):
        x, y, w, h, area = stats[idx]
        if area < MIN_DIGIT_AREA or h < 15 or w < 5:
            continue
        if x + (w / 2) > MAX_CURRENT_ROUND_CENTER_X:
            continue
        boxes.append((int(x), int(y), int(w), int(h)))
    return sorted(boxes, key=lambda box: box[0])


def crop_digit(roi: np.ndarray, box: tuple[int, int, int, int]) -> np.ndarray:
    x, y, w, h = box
    pad = 4
    x0 = max(0, x - pad)
    y0 = max(0, y - pad)
    x1 = min(roi.shape[1], x + w + pad)
    y1 = min(roi.shape[0], y + h + pad)
    return roi[y0:y1, x0:x1]


def load_templates(root: Path) -> dict[str, list[np.ndarray]]:
    templates: dict[str, list[np.ndarray]] = {}
    for rel_path, label in TEMPLATE_SAMPLES:
        path = root / rel_path
        image = read_image(path)
        if image is None:
            continue
        boxes = extract_digit_boxes(image)
        if len(boxes) < len(label):
            continue
        for digit_box, digit_label in zip(boxes[: len(label)], label):
            templates.setdefault(digit_label, []).append(preprocess_digit(crop_digit(image, digit_box)))
    return templates


def score_digit(candidate: np.ndarray, template: np.ndarray) -> float:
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


def read_round(root: Path, image_path: Path) -> dict[str, object]:
    templates = load_templates(root)
    if not templates:
        raise SystemExit("No round templates loaded")

    image = read_image(image_path)
    if image is None:
        raise SystemExit(f"Could not read round ROI: {image_path}")

    return classify_round(image, templates, str(image_path))


def classify_round(image: np.ndarray, templates: dict[str, list[np.ndarray]], source: str = "stream") -> dict[str, object]:
    boxes = extract_digit_boxes(image)
    classified = [classify_digit(crop_digit(image, box), templates) for box in boxes[:2]]
    text = "".join(digit or "?" for digit, _score in classified)
    scores = [score for _digit, score in classified]
    score = min(scores) if scores else 0.0
    value = int(text) if text.isdigit() and score >= 0.78 else None
    return {
        "round": value,
        "text": text or "?",
        "score": round(score, 4),
        "scores": [round(item, 4) for item in scores],
        "templates": {label: len(items) for label, items in templates.items()},
        "source": source,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--image", default="work/mumu_live_stream/latest_round_roi.png")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    image = Path(args.image)
    if not image.is_absolute():
        image = root / image
    print(json.dumps(read_round(root, image), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
