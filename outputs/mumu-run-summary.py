from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


INTERESTING_ACTIONS = {
    "exploring_wait",
    "restart",
    "menu_restart",
    "menu_wait_victory",
    "no_resource_stop",
    "ranking_close",
    "reward_continue",
    "result_snapshot_stop",
    "victory_stop",
    "wait_next_sample",
}

DEATH_LIKE_REASON_MARKERS = (
    "dead",
    "ally",
    "treant",
    "icegirl",
    "idina",
    "revive",
)
UNKNOWN_DIAGNOSTIC_KEEP_STREAK = 10
UNKNOWN_DIAGNOSTIC_KEEP_EVERY = 30


def load_records(log_path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with log_path.open("r", encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"Invalid JSON on line {line_number}: {exc}") from exc
            records.append(item)
    return records


def bool_char(item: dict[str, Any], name: str) -> bool | None:
    value = item.get("characters", {}).get(name, {}).get("alive_guess")
    return value if isinstance(value, bool) else None


def frame_ref(item: dict[str, Any]) -> str:
    return str(item.get("frame") or "")


def describe(item: dict[str, Any]) -> str:
    sample = item.get("sample")
    capture_sample = item.get("capture_sample")
    frame_index = item.get("frame_index")
    scene = item.get("scene")
    lv = item.get("effective_lv", item.get("lv"))
    raw_lv = item.get("raw_lv", item.get("lv"))
    round_number = item.get("round")
    action = item.get("action")
    reason = item.get("reason") or ""
    treant = bool_char(item, "treant")
    icegirl = bool_char(item, "icegirl")
    frame = frame_ref(item)
    victory = str(item.get("victory_screenshot") or "")
    capture = ""
    if capture_sample is not None:
        capture = f" capture={capture_sample} frame_index={frame_index}"
    victory_text = f" victory={victory}" if victory else ""
    return (
        f"sample={sample}{capture} scene={scene} lv={lv} raw_lv={raw_lv} round={round_number} "
        f"treant={treant} icegirl={icegirl} action={action} reason={reason} frame={frame}{victory_text}"
    )


def longest_unknown_scene_streak(records: list[dict[str, Any]]) -> int:
    longest = 0
    current = 0
    for item in records:
        if item.get("scene") == "unknown":
            current += 1
            longest = max(longest, current)
        else:
            current = 0
    return longest


def is_unknown_diagnostic_sample(item: dict[str, Any]) -> bool:
    if item.get("scene") != "unknown":
        return False
    streak = int(item.get("unknown_scene_streak") or 0)
    return (
        streak >= UNKNOWN_DIAGNOSTIC_KEEP_STREAK
        and (streak - UNKNOWN_DIAGNOSTIC_KEEP_STREAK) % UNKNOWN_DIAGNOSTIC_KEEP_EVERY == 0
    )


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    actions = Counter(str(item.get("action")) for item in records)
    scenes = Counter(str(item.get("scene")) for item in records)
    battle_records = [item for item in records if item.get("scene") == "battle"]
    max_lv = max((item.get("effective_lv") or 0 for item in battle_records), default=0)
    max_round = max((item.get("round") or 0 for item in battle_records), default=0)
    battle_post55_records = [
        item for item in battle_records if (item.get("effective_lv") or item.get("lv") or 0) >= 55
    ]

    pre55_treant_restarts = [
        item
        for item in records
        if item.get("action") == "restart" and item.get("reason") == "treant dead before LV55"
    ]
    pre55_icegirl_restarts = [
        item
        for item in records
        if item.get("action") == "restart"
        and (
            item.get("reason") == "icegirl dead while treant alive"
            or (
                "idina dead before lv" in str(item.get("reason", "")).lower()
                and (item.get("effective_lv") or item.get("lv") or 0) < 55
            )
        )
    ]
    menu_pre55_restarts = [
        item
        for item in records
        if item.get("action") == "menu_restart"
        and item.get("reason") == "pause/menu before LV55; restarting"
    ]
    round10_lv_restarts = [
        item
        for item in records
        if item.get("action") == "restart" and item.get("reason") == "LV below 52 by round 10"
    ]
    post55_treant_waits = [
        item
        for item in records
        if item.get("action") == "wait_next_sample"
        and item.get("reason") == "treant dead after LV55; checking next round for revive"
    ]
    post55_icegirl_restarts = [
        item
        for item in records
        if item.get("action") == "restart"
        and (
            item.get("reason") == "icegirl dead while treant alive after LV55"
            or (
                "idina dead before lv" in str(item.get("reason", "")).lower()
                and (item.get("effective_lv") or item.get("lv") or 0) >= 55
            )
        )
    ]
    post55_revives = [
        item
        for item in records
        if str(item.get("reason", "")).startswith("treant revived after LV55")
    ]
    post55_no_revive_restarts = [
        item
        for item in records
        if str(item.get("reason", "")).startswith("treant did not revive after LV55")
        or item.get("reason") == "round reset before treant revive; restarting"
        or item.get("reason") == "pause/menu before treant revive; restarting"
    ]
    level_gate_restarts = [
        item
        for item in records
        if item.get("action") == "restart" and (
            str(item.get("reason", "")).startswith("LV below ")
            or item.get("reason") in ("below_pace", "deadline")
        )
    ]
    death_like_restarts = [
        item
        for item in records
        if item.get("action") == "restart"
        and any(marker in str(item.get("reason", "")).lower() for marker in DEATH_LIKE_REASON_MARKERS)
    ]
    unknown_diagnostic_samples = [
        item for item in records if is_unknown_diagnostic_sample(item)
    ]
    victory_snapshots = [
        item for item in records if item.get("victory_screenshot")
    ]

    return {
        "samples": len(records),
        "scenes": dict(scenes),
        "actions": dict(actions),
        "max_lv": max_lv,
        "max_round": max_round,
        "battle_max_lv": max_lv,
        "battle_max_round": max_round,
        "battle_lv55_or_higher": len(battle_post55_records),
        "unknown_samples": scenes.get("unknown", 0),
        "longest_unknown_streak": longest_unknown_scene_streak(records),
        "unknown_diagnostic_samples": unknown_diagnostic_samples,
        "level_gate_restarts": level_gate_restarts,
        "death_like_restarts": death_like_restarts,
        "pre55_treant_restarts": pre55_treant_restarts,
        "pre55_icegirl_restarts": pre55_icegirl_restarts,
        "menu_pre55_restarts": menu_pre55_restarts,
        "round10_lv_restarts": round10_lv_restarts,
        "post55_treant_waits": post55_treant_waits,
        "post55_icegirl_restarts": post55_icegirl_restarts,
        "post55_revives": post55_revives,
        "post55_no_revive_restarts": post55_no_revive_restarts,
        "victory_snapshots": victory_snapshots,
    }


def zak_brief(batches):
    # Only explicitly resumed logs share their first attempt with the
    # previous log. Retry counters are local to each invocation.
    attempts = {}
    for records in batches:
        offset = max(attempts, default=1)
        for item in records:
            if "preferred_hit" not in item or item.get("scene") not in ("battle", "menu"):
                continue
            turn, lv = item.get("round"), item.get("effective_lv")
            if not turn or not lv:
                continue
            number = offset + item["restart_count"]
            row = attempts.setdefault(number, {"rounds": {}, "reason": "", "catch_up": False})
            row["target"] = item.get("target_round", 14)
            row["rounds"][turn] = max(row["rounds"].get(turn, 0), lv)
            action = item["action"]
            if action == "catch_up":
                row["catch_up"] = True
            elif action == "pause":
                row["reason"] = item["reason"]
            elif action == "goal" and item["scene"] == "menu":
                row["reason"] = "goal"
    if not attempts:
        return "Zak: no battle readings"
    rows = list(attempts.values())
    goals_by_round = []
    for target in sorted({row["target"] for row in rows}):
        levels = [row["rounds"][target] for row in rows if row["target"] == target and target in row["rounds"]]
        goals_by_round.append(f"R{target}:{len(levels)} best_R{target}:{max(levels, default='-')}")
    pace = sum(row["reason"] in ("below_pace", "round8_below_60") for row in rows)
    risks = sum(row["reason"].startswith("ally_") for row in rows)
    goals = sum(row["reason"] == "goal" for row in rows)
    caught = sum(row["catch_up"] for row in rows)
    early = sum(row["rounds"].get(8, 0) >= 60 for row in rows)
    return (f"Zak n={len(rows)} R8>=60:{early} {' '.join(goals_by_round)} "
            f"catch_up:{caught} pace:{pace} risk:{risks} goals:{goals}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("log", nargs="?", default="work/mumu_rule_run/rule_run.jsonl")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--zak-brief", action="store_true")
    parser.add_argument("--resume-log", type=Path, action="append", default=[],
                        help="Continued log sharing the last attempt (repeat in order)")
    args = parser.parse_args()
    if args.resume_log and not args.zak_brief or args.json and args.zak_brief:
        parser.error("Use --resume-log only with --zak-brief, without --json")

    log_path = Path(args.log).resolve()
    if args.zak_brief:
        print(zak_brief(load_records(path) for path in [log_path, *args.resume_log]))
        return
    records = load_records(log_path)
    summary = summarize(records)
    if any("preferred_hit" in item for item in records):
        attempts = {}
        for item in records:
            if item.get("scene") not in ("battle", "menu") or not item.get("round"):
                continue
            row = attempts.setdefault(item["restart_count"] + 1, {"rounds": {}})
            turn = item["round"]
            row["rounds"][turn] = max(row["rounds"].get(turn, 0), item.get("effective_lv") or 0)
            row["preferred_hit"] = item.get("preferred_hit", False)
            if item.get("scene") == "menu":
                row["outcome"] = item["action"]
                row["reason"] = item["reason"]
        if not args.json:
            for number, row in attempts.items():
                pace = " ".join(f"R{r}:{v}" for r, v in row["rounds"].items())
                print(f"Zak #{number} {pace} preferred={row['preferred_hit']} "
                      f"{row.get('outcome', '')} {row.get('reason', '')}")
            return
        summary["zak_attempts"] = attempts

    if args.json:
        printable = {
            key: value
            for key, value in summary.items()
            if not isinstance(value, list)
        }
        for key in (
            "level_gate_restarts",
            "death_like_restarts",
            "unknown_diagnostic_samples",
            "pre55_treant_restarts",
            "pre55_icegirl_restarts",
            "menu_pre55_restarts",
            "round10_lv_restarts",
            "post55_treant_waits",
            "post55_icegirl_restarts",
            "post55_revives",
            "post55_no_revive_restarts",
            "victory_snapshots",
        ):
            printable[key] = [describe(item) for item in summary[key]]
        print(json.dumps(printable, ensure_ascii=False, indent=2))
        return

    print(f"log={log_path}")
    print(
        f"samples={summary['samples']} "
        f"battle_max_lv={summary['battle_max_lv']} "
        f"battle_max_round={summary['battle_max_round']} "
        f"battle_lv55_or_higher={summary['battle_lv55_or_higher']}"
    )
    print(
        f"level_gate_restarts={len(summary['level_gate_restarts'])} "
        f"death_like_restarts={len(summary['death_like_restarts'])}"
    )
    print(
        f"unknown_samples={summary['unknown_samples']} "
        f"longest_unknown_streak={summary['longest_unknown_streak']} "
        f"unknown_diagnostics={len(summary['unknown_diagnostic_samples'])}"
    )
    print(f"scenes={summary['scenes']}")
    print(f"actions={summary['actions']}")

    sections = [
        ("level_gate_restarts", "Level gate restarts"),
        ("death_like_restarts", "Death-like restarts"),
        ("unknown_diagnostic_samples", "Unknown scene diagnostics"),
        ("pre55_treant_restarts", "LV55 before: treant dead restart"),
        ("pre55_icegirl_restarts", "LV55 before: Idina death restart"),
        ("menu_pre55_restarts", "LV55 before: menu restart"),
        ("round10_lv_restarts", "Round 10: LV below 52 restart"),
        ("post55_treant_waits", "LV55 after: treant dead wait"),
        ("post55_icegirl_restarts", "LV55 after: Idina death restart"),
        ("post55_revives", "LV55 after: treant revived"),
        ("post55_no_revive_restarts", "LV55 after: no revive restart"),
        ("victory_snapshots", "Victory/result screenshots"),
    ]
    for key, title in sections:
        items = summary[key]
        print(f"{title}: {len(items)}")
        for item in items[:5]:
            print(f"  {describe(item)}")


if __name__ == "__main__":
    main()
