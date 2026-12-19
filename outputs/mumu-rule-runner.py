from __future__ import annotations

import argparse
import atexit
import importlib.util
import json
import os
import queue
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np


ADB_DEFAULT = shutil.which("adb") or r"C:\Program Files\Netease\MuMuPlayer\nx_device\12.0\shell\adb.exe"

_BUNDLED_FFMPEG = Path(__file__).resolve().parents[1] / "ffmpeg" / "bin" / "ffmpeg.exe"
FFMPEG = str(_BUNDLED_FFMPEG) if _BUNDLED_FFMPEG.is_file() else "ffmpeg"
SERIAL_DEFAULT = "127.0.0.1:5555"
ROUND_4_LEVEL_GATE_ROUND = 4
ROUND_4_MIN_LV = 43
ROUND_7_LEVEL_GATE_ROUND = 7
ROUND_7_MIN_LV = 50
ROUND_10_LEVEL_GATE_ROUND = 10
ROUND_10_MIN_LV = 54
DEFAULT_TREANT_REVIVE_LV = 55
DEFAULT_IDINA_DEATH_LV = 60
DEFAULT_LEVEL_GATES = (
    (ROUND_4_LEVEL_GATE_ROUND, ROUND_4_MIN_LV),
    (ROUND_7_LEVEL_GATE_ROUND, ROUND_7_MIN_LV),
    (ROUND_10_LEVEL_GATE_ROUND, ROUND_10_MIN_LV),
)
ROUND_DROP_LV7_INFER_AFTER_ROUND = 5
ROUND_DROP_LV7_INFER_SAMPLES = 3
OTHER_ALLY_CRITICAL_RESTART_THROUGH_ROUND = 10
OTHER_CENTER_BODY_STRICT_ROUND = 2
OTHER_CENTER_BODY_MIN = 0.17
OTHER_CENTER_STRONG_HP_MIN = 0.18
OTHER_CENTER_WEAK_HP_MIN = 0.14
OTHER_CENTER_WEAK_BODY_MIN = 0.14
OTHER_CENTER_OCCLUDED_HP_COLOR_MIN = 0.02
OTHER_CENTER_OCCLUDED_BODY_MIN = 0.135
OTHER_CENTER_OCCLUDED_BRIGHT_MIN = 0.15
OTHER_CENTER_OCCLUDED_EDGE_MIN = 0.13
OTHER_CENTER_OCCLUDED_CONTRAST_MIN = 0.11
OTHER_LOWER_LEFT_STRICT_HP_ROUND = 2
OTHER_LOWER_LEFT_ROUND9_HP_ALIVE_MIN = 0.18
OTHER_LOWER_LEFT_NEAR_HP_ALIVE_MIN = 0.15
OTHER_LOWER_LEFT_NEAR_HP_COLOR_MIN = 0.10
OTHER_LOWER_LEFT_BODY_CONFIRM_MIN = 0.13
OTHER_LOWER_LEFT_OCCLUDED_BODY_MIN = 0.19
OTHER_LOWER_LEFT_OCCLUDED_BRIGHT_MIN = 0.25
OTHER_LOWER_LEFT_OCCLUDED_EDGE_MIN = 0.155
OTHER_LOWER_LEFT_OCCLUDED_CONTRAST_MIN = 0.14
TREANT_STRICT_HP_ROUND = 8
TREANT_WEAK_HP_COLOR_MAX = 0.25
TREANT_WEAK_HP_BAR_ALIVE_MIN = 0.112
TREANT_VISIBLE_GREEN_ALIVE_MIN = 0.20
TREANT_VISIBLE_SKILL_GREEN_ALIVE_MIN = 0.24
TREANT_VISIBLE_BODY_ALIVE_MIN = 0.12
TREANT_VISIBLE_OCCLUDED_BODY_ALIVE_MIN = 0.16
TREANT_VISIBLE_BODY_BRIGHT_ALIVE_MIN = 0.20
TREANT_VISIBLE_BODY_HP_COLOR_MIN = 0.15
TREANT_HORIZONTAL_HP_ALIVE_MIN = 0.35
TREANT_HORIZONTAL_HP_ROWS_ALIVE_MIN = 3
TREANT_HORIZONTAL_HP_COLOR_ALIVE_MIN = 0.08
TREANT_VISIBLE_HP_BAND_ALIVE_MIN = 0.18
TREANT_VISIBLE_HP_BAND_ROWS_ALIVE_MIN = 8
TREANT_VISIBLE_HP_BAND_GREEN_MIN = 0.05
TREANT_VISIBLE_HP_BAND_SKILL_GREEN_MIN = 0.08
TREANT_VISIBLE_LOW_COLOR_HP_BAND_ALIVE_MIN = 0.14
ICEGIRL_STRICT_HP_ROUND = 8
ICEGIRL_NO_HP_COLOR_MAX = 0.04
ICEGIRL_EARLY_HP_COLOR_ALIVE_MIN = 0.12
ICEGIRL_SKILL_BLUE_ALIVE_MIN = 0.20
ICEGIRL_VISIBLE_PALE_ALIVE_MIN = 0.16
ICEGIRL_VISIBLE_BLUE_ALIVE_MIN = 0.10
OTHER_SLOT_WEAK_HP_SCORE_ALIVE_MIN = 0.16
OTHER_SLOT_WEAK_HP_COLOR_ALIVE_MIN = 0.12
OTHER_SLOT_WEAK_BODY_ALIVE_MIN = 0.09
OTHER_ALLY_SLOT_KEYS = {
    "left": "other_left",
    "lower_left": "other_lower_left",
    "center": "other_center",
}
FORMATION_SLOTS = ("left", "center", "right", "lower_left", "grid5", "grid6", "bottom", "grid8")
FORMATION_ROLES = ("A", "B", "C", "D", "E")
OTHER_ALLY_ROLES = ("A", "B", "D")
DEFAULT_FORMATION = {
    "A": "grid5",
    "B": "center",
    "C": "right",
    "D": "left",
    "E": "bottom",
}
FORMATION_SLOT_ALIASES = {
    "1": "left",
    "grid1": "left",
    "hex1": "left",
    "left": "left",
    "other_left": "left",
    "a_left": "left",
    "2": "center",
    "grid2": "center",
    "hex2": "center",
    "center": "center",
    "middle": "center",
    "other_center": "center",
    "3": "right",
    "grid3": "right",
    "hex3": "right",
    "right": "right",
    "icegirl": "right",
    "c_right": "right",
    "4": "lower_left",
    "grid4": "lower_left",
    "hex4": "lower_left",
    "lower_left": "lower_left",
    "left_bottom": "lower_left",
    "other_lower_left": "lower_left",
    "bottom_left": "lower_left",
    "5": "grid5",
    "grid5": "grid5",
    "hex5": "grid5",
    "6": "grid6",
    "grid6": "grid6",
    "hex6": "grid6",
    "7": "bottom",
    "grid7": "bottom",
    "hex7": "bottom",
    "bottom": "bottom",
    "lower_center": "bottom",
    "bottom_center": "bottom",
    "treant": "bottom",
    "8": "grid8",
    "grid8": "grid8",
    "hex8": "grid8",
}
SLOT_FALLBACK_CHARACTER_KEYS = {
    "left": "other_left",
    "center": "other_center",
    "right": "icegirl",
    "lower_left": "other_lower_left",
    "grid5": "grid5",
    "grid6": "grid6",
    "bottom": "treant",
    "grid8": "grid8",
}
SLOT_NUMBER_MAP = {
    "left": 1,
    "center": 2,
    "right": 3,
    "lower_left": 4,
    "grid5": 5,
    "grid6": 6,
    "bottom": 7,
    "grid8": 8,
}
TAP_START = (360, 1185)
TAP_PAUSE = (640, 1215)
TAP_RESTART = (360, 592)
TAP_CONTINUE = (552, 592)
TAP_REWARD_CONTINUE = (360, 940)
TAP_RANKING_CLOSE = (655, 120)
PREP_START_SETTLE_DELAY = 3.0
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
ADB_RETRY_ERRORS = (
    "device offline",
    "not found",
    "more than one device",
    "no devices/emulators found",
)
ARTIFACT_KEEP_ACTIONS = {
    "menu_continue",
    "menu_restart",
    "menu_wait_victory",
    "exploring_wait",
    "no_resource_stop",
    "ranking_close",
    "reward_continue",
    "result_snapshot_stop",
    "restart",
    "victory_stop",
    "wait_next_sample",
}
UNKNOWN_DIAGNOSTIC_KEEP_STREAK = 10
UNKNOWN_DIAGNOSTIC_KEEP_EVERY = 30


def value_from_keys(mapping: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        if key in mapping:
            return mapping[key]
    return None


def normalize_level_gates(level_gates: Any = None) -> tuple[tuple[int, int], ...]:
    if level_gates is None:
        return DEFAULT_LEVEL_GATES

    if isinstance(level_gates, dict):
        if "level_gates" in level_gates:
            level_gates = level_gates["level_gates"]
        elif "levelGates" in level_gates:
            level_gates = level_gates["levelGates"]
        else:
            level_gates = [
                {"round": key, "min_lv": value}
                for key, value in level_gates.items()
            ]

    gates_by_round: dict[int, int] = {}
    for entry in level_gates:
        if isinstance(entry, dict):
            round_value = value_from_keys(entry, ("round", "round_number", "roundNumber"))
            min_lv_value = value_from_keys(entry, ("min_lv", "minLv", "level", "lv"))
        else:
            round_value, min_lv_value = entry

        try:
            gate_round = int(round_value)
            min_lv = int(min_lv_value)
        except (TypeError, ValueError):
            raise ValueError(f"Invalid level gate: {entry!r}") from None

        if gate_round <= 0:
            raise ValueError(f"Level gate round must be positive: {entry!r}")
        if min_lv < 0:
            raise ValueError(f"Level gate LV must be zero or positive: {entry!r}")
        gates_by_round[gate_round] = min_lv

    return tuple(sorted(gates_by_round.items()))


def normalize_treant_revive_lv(value: Any = None) -> int:
    if value is None:
        return DEFAULT_TREANT_REVIVE_LV
    try:
        threshold = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"Invalid treant revive LV: {value!r}") from None
    if threshold < 1 or threshold > 999:
        raise ValueError(f"Treant revive LV must be 1 to 999: {value!r}")
    return threshold


def normalize_idina_death_lv(value: Any = None) -> int:
    if value is None:
        return DEFAULT_IDINA_DEATH_LV
    try:
        threshold = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"Invalid Idina death LV: {value!r}") from None
    if threshold < 1 or threshold > 999:
        raise ValueError(f"Idina death LV must be 1 to 999: {value!r}")
    return threshold


def rules_config_values(data: Any) -> tuple[Any, Any, Any, str, int, int]:
    if isinstance(data, dict):
        level_gates = data.get("level_gates", data.get("levelGates"))
        treant_revive_lv = value_from_keys(
            data,
            (
                "treant_revive_lv",
                "treantReviveLv",
                "treant_revive_level",
                "treantReviveLevel",
            ),
        )
        idina_death_lv = value_from_keys(
            data,
            (
                "idina_death_lv",
                "idinaDeathLv",
                "idina_death_level",
                "idinaDeathLevel",
                "icegirl_death_lv",
                "icegirlDeathLv",
                "icegirl_death_level",
                "icegirlDeathLevel",
            ),
        )
        mode = str(data.get("mode", data.get("rule_mode", "classic")) or "classic").strip().lower()
        require_all_allies_alive_before_lv = int(data.get("require_all_allies_alive_before_lv", 0) or 0)
        require_all_allies_alive_through_round = int(data.get("require_all_allies_alive_through_round", 7) or 7)
        return (
            level_gates,
            treant_revive_lv,
            idina_death_lv,
            mode,
            require_all_allies_alive_before_lv,
            require_all_allies_alive_through_round,
        )
    return data, None, None, "classic", 0, 7


def load_extended_rule_settings(
    path: str | Path | None,
) -> tuple[tuple[tuple[int, int], ...], int, int, str, int, int]:
    if not path:
        return DEFAULT_LEVEL_GATES, DEFAULT_TREANT_REVIVE_LV, DEFAULT_IDINA_DEATH_LV, "classic", 0, 7

    rules_path = Path(path)
    if not rules_path.exists():
        return DEFAULT_LEVEL_GATES, DEFAULT_TREANT_REVIVE_LV, DEFAULT_IDINA_DEATH_LV, "classic", 0, 7

    try:
        data = json.loads(rules_path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid rules config JSON: {rules_path}: {exc}") from exc

    (
        level_gates,
        treant_revive_lv,
        idina_death_lv,
        mode,
        require_all_allies_alive_before_lv,
        require_all_allies_alive_through_round,
    ) = rules_config_values(data)
    return (
        normalize_level_gates(level_gates),
        normalize_treant_revive_lv(treant_revive_lv),
        normalize_idina_death_lv(idina_death_lv),
        mode,
        require_all_allies_alive_before_lv,
        require_all_allies_alive_through_round,
    )


def load_rule_settings(path: str | Path | None) -> tuple[tuple[tuple[int, int], ...], int, int]:
    full = load_extended_rule_settings(path)
    return full[0], full[1], full[2]


def load_level_gates(path: str | Path | None) -> tuple[tuple[int, int], ...]:
    return load_rule_settings(path)[0]


def load_treant_revive_lv(path: str | Path | None) -> int:
    return load_rule_settings(path)[1]


def load_idina_death_lv(path: str | Path | None) -> int:
    return load_rule_settings(path)[2]


def load_red_boss_rule_options(path: str | Path | None) -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "boss": "classic",
        "adaptive_pace": False,
        "death_confirm_samples": 1,
        "handover_on_gate_pass": False,
        "pause_on_last_gate": False,
        "final_goal_round": 14,
        "final_goal_lv": 69,
    }
    if not path:
        return defaults
    rules_path = Path(path)
    if not rules_path.exists():
        return defaults
    try:
        data = json.loads(rules_path.read_text(encoding="utf-8-sig"))
    except Exception:
        return defaults
    if not isinstance(data, dict):
        return defaults

    boss = str(data.get("boss", "classic") or "classic").strip().lower()
    mode = str(data.get("mode", data.get("rule_mode", "classic")) or "classic").strip().lower()
    is_red_boss = boss == "red_boss" or mode in ("all_allies_survive", "red_boss")
    default_confirm = 3 if is_red_boss else 1
    raw_confirm = data.get("death_confirm_samples")
    try:
        death_confirm_samples = (
            max(1, int(raw_confirm)) if raw_confirm is not None else default_confirm
        )
    except (TypeError, ValueError):
        death_confirm_samples = default_confirm

    raw_handover = data.get("handover_on_gate_pass")
    if raw_handover is None:
        handover_on_gate_pass = bool(boss == "red_boss")
    else:
        handover_on_gate_pass = bool(raw_handover)

    final_goal = data.get("final_goal")
    final_goal_round = 14
    final_goal_lv = 69
    if isinstance(final_goal, dict):
        try:
            final_goal_round = int(final_goal.get("round", 14) or 14)
        except (TypeError, ValueError):
            final_goal_round = 14
        try:
            final_goal_lv = int(final_goal.get("lv", 69) or 69)
        except (TypeError, ValueError):
            final_goal_lv = 69

    return {
        "boss": boss,
        "pause_on_last_gate": data.get("pause_on_last_gate") is True,
        "adaptive_pace": data.get("adaptive_pace") is True,
        "death_confirm_samples": death_confirm_samples,
        "handover_on_gate_pass": handover_on_gate_pass,
        "final_goal_round": final_goal_round,
        "final_goal_lv": final_goal_lv,
    }


def reload_level_gates_if_changed(
    rules_config: str | Path | None,
    current_level_gates: tuple[tuple[int, int], ...],
    run_dir: Path,
) -> tuple[tuple[int, int], ...]:
    if not rules_config:
        return current_level_gates
    try:
        latest_level_gates = load_level_gates(rules_config)
    except Exception as exc:
        append_startup_trace(run_dir, f"level_gates_reload_failed={type(exc).__name__}: {exc}")
        return current_level_gates
    if latest_level_gates != current_level_gates:
        append_startup_trace(run_dir, f"level_gates_reloaded={latest_level_gates}")
    return latest_level_gates


def reload_rule_settings_if_changed(
    rules_config: str | Path | None,
    current_level_gates: tuple[tuple[int, int], ...],
    current_treant_revive_lv: int,
    current_idina_death_lv: int,
    run_dir: Path,
    ctx: RuleContext | None = None,
) -> tuple[tuple[tuple[int, int], ...], int, int]:
    if not rules_config:
        return current_level_gates, current_treant_revive_lv, current_idina_death_lv
    try:
        (
            latest_level_gates,
            latest_treant_revive_lv,
            latest_idina_death_lv,
            mode,
            req_lv,
            req_round,
        ) = load_extended_rule_settings(rules_config)
    except Exception as exc:
        append_startup_trace(run_dir, f"rules_reload_failed={type(exc).__name__}: {exc}")
        return current_level_gates, current_treant_revive_lv, current_idina_death_lv
    if ctx is not None:
        ctx.mode = mode
        ctx.require_all_allies_alive_before_lv = req_lv
        ctx.require_all_allies_alive_through_round = req_round
        extra_opts = load_red_boss_rule_options(rules_config)
        ctx.adaptive_pace = extra_opts["adaptive_pace"]
        ctx.death_confirm_samples = int(extra_opts["death_confirm_samples"])
        ctx.set_target(latest_level_gates, extra_opts)
    if (
        latest_level_gates != current_level_gates
        or latest_treant_revive_lv != current_treant_revive_lv
        or latest_idina_death_lv != current_idina_death_lv
    ):
        append_startup_trace(
            run_dir,
            "rules_reloaded="
            f"level_gates={latest_level_gates} "
            f"treant_revive_lv={latest_treant_revive_lv} "
            f"idina_death_lv={latest_idina_death_lv} "
            f"mode={mode} "
            f"req_lv={req_lv} "
            f"req_round={req_round}",
        )
    return latest_level_gates, latest_treant_revive_lv, latest_idina_death_lv


def normalize_slot_name(value: Any) -> str:
    slot = str(value).strip().lower().replace("-", "_").replace(" ", "_")
    normalized = FORMATION_SLOT_ALIASES.get(slot)
    if normalized is None:
        raise ValueError(f"Unknown formation slot: {value!r}")
    return normalized


def normalize_formation(formation: Any = None) -> dict[str, str]:
    if formation is None:
        return dict(DEFAULT_FORMATION)

    if isinstance(formation, dict):
        roles = formation.get("roles", formation.get("formation", formation))
    else:
        raise ValueError(f"Invalid formation config: {formation!r}")

    normalized = dict(DEFAULT_FORMATION)
    for role, slot in roles.items():
        role_name = str(role).strip().upper()
        if role_name not in FORMATION_ROLES:
            raise ValueError(f"Unknown formation role: {role!r}")
        normalized[role_name] = normalize_slot_name(slot)

    used_slots: dict[str, str] = {}
    for role_name, slot in normalized.items():
        if slot in used_slots:
            raise ValueError(
                f"Formation slot {slot!r} is assigned to both {used_slots[slot]} and {role_name}"
            )
        used_slots[slot] = role_name
    return normalized


def load_formation(path: str | Path | None) -> dict[str, str]:
    if not path:
        return normalize_formation()

    formation_path = Path(path)
    if not formation_path.exists():
        return normalize_formation()

    try:
        data = json.loads(formation_path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid formation config JSON: {formation_path}: {exc}") from exc

    return normalize_formation(data)


def slot_metrics(characters: dict[str, Any], slot: str) -> dict[str, Any]:
    slots = characters.get("slots", {})
    if isinstance(slots, dict):
        metrics = slots.get(slot)
        if isinstance(metrics, dict):
            return metrics

    fallback_key = SLOT_FALLBACK_CHARACTER_KEYS.get(slot)
    if fallback_key is None:
        return {}
    metrics = characters.get(fallback_key, {})
    return metrics if isinstance(metrics, dict) else {}


def character_metrics_for_role(
    characters: dict[str, Any], formation: dict[str, str], role: str
) -> dict[str, Any]:
    role_name = str(role).strip().upper()
    slot = formation.get(role_name)
    if slot is None:
        return {}
    return slot_metrics(characters, slot)


def center_treant_overlay_alive(metrics: dict[str, Any]) -> bool:
    return (
        bool(metrics.get("alive_guess"))
        and bool(metrics.get("hp_alive_guess"))
        and metric_float(metrics, "green_ratio") >= 0.08
        and metric_float(metrics, "body_score") >= 0.14
    )


def treant_metrics_for_role(characters: dict[str, Any], formation: dict[str, str]) -> dict[str, Any]:
    primary = character_metrics_for_role(characters, formation, "E")
    if formation.get("E") == "bottom":
        center = slot_metrics(characters, "center")
        if center_treant_overlay_alive(center):
            return center
    return primary


def active_gates(gates):
    return tuple((r, lv) for r, lv in gates if lv > 0)


class PaceMemory:
    """Bounded local observations. Never deserialize a policy or modify rules.json."""

    WINDOW = 24

    def __init__(self, path, profile, gates):
        self.eligible = tuple(gates)
        self.path = path
        self.profile = profile
        self.rows = {r: [] for r in self.eligible}
        self.attempts = 0
        self.last = None
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
            if state["profile"] != profile:
                return
            if not all(isinstance(state["rounds"][str(r)], list) for r in self.eligible):
                return
            rows = {r: state["rounds"][str(r)][-self.WINDOW:] for r in self.eligible}
            if not all(isinstance(row, list) and len(row) == 3
                       and all(type(v) is int for v in row)
                       and 0 <= row[0] <= 2 and 0 <= row[1] <= 4 and 0 <= row[2] <= 999
                       for group in rows.values() for row in group):
                return
            if type(state["attempts"]) is int and state["attempts"] >= 0:
                self.rows, self.attempts, self.last = rows, state["attempts"], state["last"]
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def grace(self, r):
        rows = self.rows.get(r, [])
        if len(rows) < 8:
            return 1
        # A two-level extension must pay off in similar completed rounds.
        # A failed experiment rolls out of the window as new evidence arrives.
        trials = [gain for deficit, gain, _ in rows if deficit == 2]
        if len(trials) >= 3 and max(trials[-3:]) < 2:
            return 1
        fast = sum(gain >= 2 for _, gain, _ in rows)
        target = self.profile["goal"]["lv"]
        near_goal = any(lv >= max(1, target - 2) and deficit >= 1 for deficit, _, lv in rows)
        return 2 if fast >= 2 and (5 * fast >= len(rows) or near_goal) else 1

    def learn(self, attempt, rounds, reason, r, lv, *, save=True):
        if isinstance(self.last, dict) and self.last.get("id") == attempt:
            return
        if not r or not lv or not (reason in ("goal", "below_pace", "deadline", "round8_below_60")
                                  or reason.startswith("ally_")
                                  or (self.profile["boss"] != "zak" and reason in ("restart", "victory_stop", "handover"))):
            return
        target = self.profile["goal"]["round"]
        final_lv = lv if r == target else rounds.get(target, (0, 0))[1]
        for gate, minimum in self.profile["gates"]:
            if gate not in self.rows or gate not in rounds or gate + 1 not in rounds:
                continue
            if gate > 1 and (gate - 1 not in rounds or rounds[gate-1][1] > rounds[gate][0]):
                continue
            # Missing the end of a round is not evidence it failed.
            start, end = rounds[gate]
            if not (minimum - 2 <= start <= minimum + 2 and 0 <= end - start <= 4
                    and end <= rounds[gate+1][0]):
                continue
            rows = self.rows[gate]
            rows.append([max(0, minimum - start), end - start, final_lv])
            del rows[:-self.WINDOW]
        self.attempts += 1
        self.last = {"id": attempt, "reason": reason, "round": r, "lv": lv}
        if save:
            self.save()

    def save(self):
        data = dict(profile=self.profile, attempts=self.attempts, last=self.last,
                    rounds=self.rows, next_grace={r: self.grace(r) for r in self.eligible})
        try:
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
            temp.replace(self.path)
        except OSError as exc:
            print(f"Pace history not saved: {exc}", flush=True)


def sync_legacy_pace(ctx, work: Path, serial: str, formation: dict[str, str], *, dry_run: bool):
    """Rebind on a live edit, without crediting the new settings for a partial battle."""
    red = ctx.mode in ("red_boss", "all_allies_survive") or ctx.require_all_allies_alive_before_lv > 0
    boss = "red_boss" if red else "classic"
    gates = active_gates(ctx.level_gates)
    if red:
        end = ctx.require_all_allies_alive_through_round or 7
        target = ctx.require_all_allies_alive_before_lv or 60
    else:
        end, target = gates[-1] if gates else (0, 0)
    eligible = [r for r, _ in gates if r < end]
    if dry_run or not ctx.adaptive_pace or not eligible:
        ctx.memory = None
        ctx.rounds.clear()
        ctx.pending_gate = None
        return
    profile = dict(version=1, boss=boss, serial=serial, gates=[list(g) for g in gates],
                   goal={"round": end, "lv": target}, formation={"roles": formation},
                   treant=ctx.treant_revive_lv, idina=ctx.idina_death_lv,
                   confirmations=ctx.death_confirm_samples, handover=ctx.handover_on_gate_pass)
    if ctx.memory is not None and ctx.memory.profile == profile:
        return
    suffix = "" if serial == SERIAL_DEFAULT else "-" + re.sub(r"[^a-zA-Z0-9_.-]", "-", serial)
    ctx.memory = PaceMemory(work / f"{boss}-pace{suffix}.json", profile, eligible)
    ctx.rounds.clear()
    ctx.pending_gate = None
    ctx.skip_learning = ctx.last_round is not None


def finish_legacy_pace(ctx, outcome: str):
    if not ctx.memory or ctx.skip_learning or not ctx.rounds:
        return
    # Only completed decisions are evidence. A stream loss or an operator stop is not.
    if outcome not in ("restart", "victory_stop", "handover", "goal"):
        return
    r = max(ctx.rounds)
    ctx.memory.learn(ctx.attempt_id, ctx.rounds, outcome, r, ctx.rounds[r][1])
    ctx.skip_learning = True


def paced_level_gate(ctx, r, lv, *, healthy: bool):
    gates = ctx.level_gates
    if ctx.pause_on_last_gate:
        gates = tuple(g for g in gates if g[0] < ctx.final_goal_round)
    gate = missed_level_gate(r, lv, gates)
    if not ctx.memory or not r:
        return gate
    if ctx.pending_gate and r > ctx.pending_gate[1]:
        # An opening hit in the next round cannot retroactively pass a gate.
        return ctx.pending_gate
    if gate and gate[1] == r and r in ctx.memory.rows and healthy:
        if gate[0] - lv <= ctx.memory.grace(r):
            ctx.pending_gate = gate
            return None
    return gate


class RuleContext:
    def __init__(
        self,
        level_gates: Any = None,
        treant_revive_lv: Any = None,
        idina_death_lv: Any = None,
        *,
        mode: str = "classic",
        require_all_allies_alive_before_lv: int = 0,
        require_all_allies_alive_through_round: int = 7,
        adaptive_pace: bool = False,
        death_confirm_samples: int = 1,
        handover_on_gate_pass: bool = False,
        final_goal_round: int = 14,
        final_goal_lv: int = 69,
    ) -> None:
        self.level_gates = normalize_level_gates(level_gates)
        self.treant_revive_lv = normalize_treant_revive_lv(treant_revive_lv)
        self.idina_death_lv = normalize_idina_death_lv(idina_death_lv)
        self.mode = str(mode or "classic").strip().lower()
        self.require_all_allies_alive_before_lv = int(require_all_allies_alive_before_lv or 0)
        self.require_all_allies_alive_through_round = int(require_all_allies_alive_through_round or 7)
        self.death_confirm_samples = max(1, int(death_confirm_samples or 1))
        self.handover_on_gate_pass = bool(handover_on_gate_pass)
        self.pause_on_last_gate = False
        self.final_goal_round = int(final_goal_round or 14)
        self.final_goal_lv = int(final_goal_lv or 69)
        self.gate_target_reached = False
        self.handover_triggered = False
        self.slot_dead_streaks: dict[str, int] = {}
        self.ally_dead_streak = 0
        self.waiting_treant_revive = False
        self.treant_dead_seen_at_sample: int | None = None
        self.treant_dead_seen_at_round: int | None = None
        self.treant_revived_after_55 = False
        self.last_lv: int | None = None
        self.last_round: int | None = None
        self.round_drop_streak = 0
        self.other_allies_dead_streak = 0
        self.unknown_scene_streak = 0
        self.adaptive_pace = adaptive_pace
        self.memory: PaceMemory | None = None
        self.rounds: dict[int, list[int]] = {}
        self.pending_gate: tuple[int, int] | None = None
        self.skip_learning = False
        self.attempt_id = str(time.time_ns())

    def set_target(self, gates, options):
        self.pause_on_last_gate = options["pause_on_last_gate"]
        self.handover_on_gate_pass = options["handover_on_gate_pass"] and not self.pause_on_last_gate
        if not self.pause_on_last_gate:
            self.final_goal_round = options["final_goal_round"]
            self.final_goal_lv = options["final_goal_lv"]
            return
        enabled = active_gates(gates)
        if not enabled or enabled[-1][0] > 15 or enabled[-1][1] > 99:
            raise ValueError("Invalid pause target")
        self.final_goal_round, self.final_goal_lv = enabled[-1]
        if self.mode in ("all_allies_survive", "red_boss") or self.require_all_allies_alive_before_lv:
            self.require_all_allies_alive_through_round, self.require_all_allies_alive_before_lv = enabled[-1]


def make_rule_context(rules_config: str | Path | None) -> RuleContext:
    (
        gates,
        treant_lv,
        idina_lv,
        mode,
        req_lv,
        req_round,
    ) = load_extended_rule_settings(rules_config)
    extra_opts = load_red_boss_rule_options(rules_config)
    ctx = RuleContext(
        level_gates=gates,
        treant_revive_lv=treant_lv,
        idina_death_lv=idina_lv,
        mode=mode,
        require_all_allies_alive_before_lv=req_lv,
        require_all_allies_alive_through_round=req_round,
        adaptive_pace=extra_opts["adaptive_pace"],
        death_confirm_samples=int(extra_opts["death_confirm_samples"]),
    )
    ctx.set_target(gates, extra_opts)
    return ctx


def red_boss_slot_alive_from_metrics(
    metrics: dict[str, Any], slot: str, default: bool = True
) -> bool:
    if not isinstance(metrics, dict) or not metrics:
        return default
    if "red_boss_alive_guess" in metrics:
        return bool(metrics.get("red_boss_alive_guess"))
    return other_ally_slot_alive_from_metrics(metrics, slot, default=default)


def check_formation_allies_status(
    characters: dict[str, Any],
    formation: dict[str, str],
) -> tuple[bool, str | None, list[str], dict[str, bool]]:
    dead_slots: list[str] = []
    slot_status: dict[str, bool] = {}
    for role in FORMATION_ROLES:
        slot = formation.get(role)
        if not slot:
            continue
        metrics = slot_metrics(characters, slot)
        if not metrics:
            slot_status[slot] = True
            continue
        alive = red_boss_slot_alive_from_metrics(metrics, slot, default=True)
        slot_status[slot] = alive
        if not alive:
            dead_slots.append(slot)
    first_dead = dead_slots[0] if dead_slots else None
    return bool(dead_slots), first_dead, dead_slots, slot_status


def check_any_formation_ally_dead(
    characters: dict[str, Any],
    formation: dict[str, str],
) -> tuple[bool, str | None]:
    any_dead, first_dead, _dead_slots, _slot_status = check_formation_allies_status(
        characters, formation
    )
    return any_dead, first_dead


def format_slot_status_summary(
    slot_status_map: dict[str, bool] | None,
    slot_dead_streaks: dict[str, int] | None = None,
    confirm_samples: int = 1,
) -> str:
    if not slot_status_map:
        return ""
    ordered = sorted(
        slot_status_map.items(),
        key=lambda kv: SLOT_NUMBER_MAP.get(kv[0], 99),
    )
    parts: list[str] = []
    for slot_name, is_alive in ordered:
        num = SLOT_NUMBER_MAP.get(slot_name, slot_name)
        if is_alive:
            parts.append(f"{num}:OK")
        else:
            st = (slot_dead_streaks or {}).get(slot_name, 1)
            if confirm_samples > 1:
                parts.append(f"{num}:DEAD({st}/{confirm_samples})")
            else:
                parts.append(f"{num}:DEAD")
    return "[" + " ".join(parts) + "]"


def missed_level_gate(
    round_number: int | None,
    lv: int,
    level_gates: tuple[tuple[int, int], ...] = DEFAULT_LEVEL_GATES,
) -> tuple[int, int] | None:
    if round_number is None:
        return None
    for gate_round, min_lv in level_gates:
        if round_number >= gate_round and lv < min_lv:
            return (min_lv, gate_round)
    return None


def evaluate_rule(
    ctx: RuleContext,
    *,
    sample: int,
    scene: str,
    raw_lv: int | None,
    round_number: int | None,
    treant_alive: bool,
    icegirl_alive: bool,
    other_characters_alive: bool = True,
    critical_other_ally_dead: bool = False,
    any_ally_dead: bool = False,
    dead_ally_slot: str | None = None,
    dead_ally_slots: list[str] | tuple[str, ...] | None = None,
    slot_status_map: dict[str, bool] | None = None,
) -> dict[str, Any]:
    lv = raw_lv
    lv_status = "read"
    raw_round = round_number
    round_status = "read" if round_number is not None else "unreadable"

    if scene == "battle" and lv is not None:
        if ctx.last_lv is not None and lv < ctx.last_lv:
            lv_status = f"held_at_{ctx.last_lv}_from_raw_{lv}"
            lv = ctx.last_lv
        else:
            ctx.last_lv = max(ctx.last_lv or lv, lv)
    elif scene == "battle" and lv is None and ctx.last_lv is not None:
        lv = ctx.last_lv
        lv_status = f"held_at_{ctx.last_lv}_from_unreadable"
    elif scene != "battle":
        lv = None
        lv_status = "ignored_not_battle"

    if scene == "battle":
        if round_number is None:
            if ctx.last_round is not None:
                round_number = ctx.last_round
                round_status = f"held_at_{ctx.last_round}_from_unreadable"
        elif ctx.last_round is not None and round_number < ctx.last_round:
            ctx.round_drop_streak += 1
            if (
                ctx.last_round >= ROUND_DROP_LV7_INFER_AFTER_ROUND
                and ctx.round_drop_streak >= ROUND_DROP_LV7_INFER_SAMPLES
            ):
                round_number = max(ctx.last_round, ROUND_7_LEVEL_GATE_ROUND)
                ctx.last_round = round_number
                round_status = f"inferred_{round_number}_from_raw_{raw_round}_drop_streak_{ctx.round_drop_streak}"
            else:
                round_number = ctx.last_round
                round_status = f"held_at_{ctx.last_round}_from_raw_{raw_round}"
        else:
            ctx.last_round = round_number
            ctx.round_drop_streak = 0
    else:
        round_number = None
        round_status = "ignored_not_battle"

    action = "continue"
    reason = ""
    treant_revive_lv = ctx.treant_revive_lv
    idina_death_lv = ctx.idina_death_lv

    ctx.other_allies_dead_streak = 0
    fresh = round_status == "read" and lv_status == "read" and round_number and lv
    if ctx.memory and fresh and not ctx.handover_triggered:
        ctx.rounds.setdefault(round_number, [lv, lv])[1] = lv
    if ctx.pending_gate and fresh and round_number == ctx.pending_gate[1] and lv >= ctx.pending_gate[0]:
        ctx.pending_gate = None

    if scene != "battle":
        action = "observe"
        reason = f"not in battle scene: {scene}"
    elif lv is None:
        if ctx.handover_triggered:
            action = "handover"
            reason = (
                f"manual handover active (LV unreadable; "
                f"goal R{ctx.final_goal_round} LV{ctx.final_goal_lv})"
            )
        else:
            action = "observe"
            reason = "lv unreadable"
    elif ctx.mode in ("all_allies_survive", "red_boss") or ctx.require_all_allies_alive_before_lv > 0:
        if dead_ally_slots is not None:
            current_dead_slots = [str(s) for s in dead_ally_slots if s]
        elif slot_status_map is not None:
            current_dead_slots = [str(s) for s, alive in slot_status_map.items() if not alive]
        elif any_ally_dead:
            current_dead_slots = [str(dead_ally_slot or "ally")]
        else:
            current_dead_slots = []

        tracked_slots = set(ctx.slot_dead_streaks.keys()) | set(current_dead_slots)
        for slot_key in tracked_slots:
            if slot_key in current_dead_slots:
                ctx.slot_dead_streaks[slot_key] = ctx.slot_dead_streaks.get(slot_key, 0) + 1
            else:
                ctx.slot_dead_streaks[slot_key] = 0

        ctx.ally_dead_streak = max(ctx.slot_dead_streaks.values(), default=0)
        confirm_needed = max(1, int(ctx.death_confirm_samples or 1))
        confirmed_dead_slots = [
            slot_key
            for slot_key in current_dead_slots
            if ctx.slot_dead_streaks.get(slot_key, 0) >= confirm_needed
        ]
        confirmed_any_ally_dead = bool(confirmed_dead_slots)
        confirmed_dead_slot = confirmed_dead_slots[0] if confirmed_dead_slots else None

        level_gate = paced_level_gate(ctx, round_number, lv, healthy=not confirmed_any_ally_dead)
        target_lv = ctx.require_all_allies_alive_before_lv or 60
        target_round = ctx.require_all_allies_alive_through_round or 7

        if ctx.handover_triggered:
            action = "handover"
            reason = (
                f"manual handover active (R{round_number} LV{lv}; "
                f"goal R{ctx.final_goal_round} LV{ctx.final_goal_lv})"
            )
        elif level_gate is not None and not ctx.gate_target_reached:
            min_lv, gate_round = level_gate
            action = "restart"
            reason = f"LV below {min_lv} by round {gate_round}"
        elif (
            not ctx.gate_target_reached
            and (round_number is None or round_number <= target_round or lv < target_lv)
            and confirmed_any_ally_dead
        ):
            action = "restart"
            slot_info = (
                f" in {confirmed_dead_slot}"
                if confirmed_dead_slot and confirmed_dead_slot != "ally"
                else ""
            )
            reason = f"ally{slot_info} dead before reaching target LV{target_lv} at round {target_round}"
        elif (
            round_number is not None
            and round_number >= target_round
            and lv >= target_lv
            and not current_dead_slots
        ):
            ctx.gate_target_reached = not ctx.pause_on_last_gate
            if ctx.handover_on_gate_pass:
                ctx.handover_triggered = True
                action = "handover"
                reason = (
                    f"target R{target_round} LV{target_lv} reached with all allies alive; "
                    f"manual handover active (goal R{ctx.final_goal_round} LV{ctx.final_goal_lv})"
                )
            else:
                action = "continue"
                reason = ""
        elif (
            current_dead_slots
            and not ctx.gate_target_reached
            and (round_number is None or round_number <= target_round or lv < target_lv)
        ):
            action = "continue"
            pending_slot = current_dead_slots[0]
            pending_streak = ctx.slot_dead_streaks.get(pending_slot, 1)
            reason = f"ally death candidate in {pending_slot} ({pending_streak}/{confirm_needed})"
        else:
            action = "continue"
            reason = ""
    elif lv < treant_revive_lv:
        if critical_other_ally_dead:
            action = "restart"
            reason = f"other ally dead while under LV{treant_revive_lv}"
        elif not treant_alive:
            action = "restart"
            reason = f"treant dead before LV{treant_revive_lv}"
        elif treant_alive and not icegirl_alive and lv < idina_death_lv:
            action = "restart"
            reason = f"Idina dead before LV{idina_death_lv}"
    else:
        icegirl_death_requires_restart = not icegirl_alive and lv < idina_death_lv
        if treant_alive and not ctx.waiting_treant_revive:
            ctx.treant_revived_after_55 = True
        if icegirl_death_requires_restart:
            action = "restart"
            reason = f"Idina dead before LV{idina_death_lv}"
        elif ctx.waiting_treant_revive:
            if (
                ctx.treant_dead_seen_at_round is not None
                and (raw_round is not None or round_number is not None)
            ):
                if raw_round is not None and raw_round < ctx.treant_dead_seen_at_round:
                    action = "restart"
                    reason = "round reset before treant revive; restarting"
                elif round_number == ctx.treant_dead_seen_at_round:
                    action = "wait_next_sample"
                    reason = "waiting for next round after treant death"
                elif treant_alive:
                    ctx.treant_revived_after_55 = True
                    ctx.waiting_treant_revive = False
                    if icegirl_death_requires_restart:
                        action = "restart"
                        reason = (
                            f"treant revived after LV{treant_revive_lv} on next round; "
                            f"Idina dead before LV{idina_death_lv}, restarting"
                        )
                    else:
                        action = "continue"
                        reason = f"treant revived after LV{treant_revive_lv} on next round"
                else:
                    action = "restart"
                    reason = f"treant did not revive after LV{treant_revive_lv}"
            elif treant_alive:
                ctx.treant_revived_after_55 = True
                ctx.waiting_treant_revive = False
                if icegirl_death_requires_restart:
                    action = "restart"
                    reason = (
                        f"treant revived after LV{treant_revive_lv} on next round; "
                        f"Idina dead before LV{idina_death_lv}, restarting"
                    )
                else:
                    action = "continue"
                    reason = f"treant revived after LV{treant_revive_lv} on next round"
            elif (
                ctx.treant_dead_seen_at_round is None
                and ctx.treant_dead_seen_at_sample is not None
                and sample > ctx.treant_dead_seen_at_sample
            ):
                action = "restart"
                reason = f"treant did not revive after LV{treant_revive_lv}; round unreadable fallback"
        elif not treant_alive:
            if ctx.treant_revived_after_55:
                action = "continue"
                reason = f"treant dead after prior LV{treant_revive_lv} revive; continuing"
            else:
                ctx.waiting_treant_revive = True
                ctx.treant_dead_seen_at_sample = sample
                ctx.treant_dead_seen_at_round = round_number if round_number is not None else ctx.last_round
                action = "wait_next_sample"
                reason = f"treant dead after LV{treant_revive_lv}; checking next round for revive"

    # On the tree profile, a configured LV gate can also be above the revive threshold.
    # Death and pending revival decisions take priority at every level.
    if (scene == "battle" and action == "continue" and lv is not None
            and ctx.mode == "classic" and not ctx.require_all_allies_alive_before_lv):
        level_gate = paced_level_gate(
            ctx, round_number, lv,
            healthy=treant_alive and icegirl_alive and other_characters_alive and not any_ally_dead,
        )
        if level_gate is not None:
            min_lv, gate_round = level_gate
            action = "restart"
            reason = f"LV below {min_lv} by round {gate_round}"
    if ctx.pause_on_last_gate and scene == "battle" and not ctx.handover_triggered:
        if fresh and round_number > ctx.final_goal_round:
            action, reason = "restart", "pause target round passed"
        elif (fresh and round_number == ctx.final_goal_round and lv >= ctx.final_goal_lv
              and action == "continue" and not ctx.pending_gate):
            require_five = ctx.mode in ("all_allies_survive", "red_boss") or ctx.require_all_allies_alive_before_lv
            if not require_five or not (any_ally_dead or dead_ally_slots or
                                         (slot_status_map and not all(slot_status_map.values()))):
                action, reason = "pause", "verify_goal"
    if ctx.pending_gate and action == "continue" and not reason:
        reason = f"adaptive catch-up: R{ctx.pending_gate[1]} LV{ctx.pending_gate[0]}"
    return {
        "raw_lv": raw_lv,
        "effective_lv": lv,
        "last_lv": ctx.last_lv,
        "raw_round": raw_round,
        "round": round_number,
        "last_round": ctx.last_round,
        "round_status": round_status,
        "lv_status": lv_status,
        "action": action,
        "reason": reason,
        "treant_revive_lv": treant_revive_lv,
        "idina_death_lv": idina_death_lv,
        "treant_revived_after_55": ctx.treant_revived_after_55,
        "other_allies_dead_streak": ctx.other_allies_dead_streak,
        "ally_dead_streak": ctx.ally_dead_streak,
        "slot_dead_streaks": dict(ctx.slot_dead_streaks),
        "handover_triggered": ctx.handover_triggered,
        "adaptive_pace": ctx.memory is not None,
        "pace_grace": bool(ctx.pending_gate and action == "continue"),
        "pace_allowance": ctx.memory.grace(round_number) if ctx.memory and round_number in ctx.memory.rows else 0,
    }


def evaluate_menu(ctx: RuleContext, menu_lv: int | None) -> tuple[str, str]:
    if ctx.pause_on_last_gate:
        return "menu_stop", "existing pause; no input sent"
    if ctx.handover_triggered:
        return "menu_wait_victory", "manual handover active; waiting without auto-click"
    if ctx.mode in ("all_allies_survive", "red_boss") or ctx.require_all_allies_alive_before_lv > 0:
        target_lv = ctx.require_all_allies_alive_before_lv or 60
        if menu_lv is not None and menu_lv < target_lv:
            return "menu_restart", f"pause/menu before LV{target_lv}; restarting"
        if menu_lv is None:
            return "menu_continue", "pause/menu LV unreadable; tapping continue"
        return "menu_wait_victory", f"pause/menu at or after LV{target_lv}; waiting for victory screen"
    treant_revive_lv = ctx.treant_revive_lv
    if menu_lv is not None and menu_lv < treant_revive_lv:
        return "menu_restart", f"pause/menu before LV{treant_revive_lv}; restarting"
    if ctx.waiting_treant_revive:
        return "menu_restart", "pause/menu before treant revive; restarting"
    if menu_lv is None:
        return "menu_continue", "pause/menu LV unreadable; tapping continue"
    return "menu_wait_victory", f"pause/menu at or after LV{treant_revive_lv}; waiting for victory screen"


def effective_menu_lv(ctx: RuleContext, raw_menu_lv: int | None) -> int | None:
    if ctx.last_lv is not None and (raw_menu_lv is None or raw_menu_lv < ctx.last_lv):
        return ctx.last_lv
    if raw_menu_lv is not None:
        ctx.last_lv = max(ctx.last_lv or raw_menu_lv, raw_menu_lv)
    return raw_menu_lv


def metric_float(metrics: dict[str, Any], key: str) -> float:
    try:
        return float(metrics.get(key, 0.0) or 0.0)
    except (TypeError, ValueError):
        return 0.0


def effective_treant_alive(
    metrics: dict[str, Any],
    lv: int | None,
    round_number: int | None,
    last_round: int | None,
    treant_revive_lv: int = DEFAULT_TREANT_REVIVE_LV,
) -> bool:
    treant_revive_lv = normalize_treant_revive_lv(treant_revive_lv)
    raw_alive = bool(metrics.get("alive_guess"))
    core_hp_bar_score = metric_float(metrics, "core_hp_bar_score")
    hp_bar_score = metric_float(metrics, "hp_bar_score")
    hp_horizontal_score = metric_float(metrics, "hp_horizontal_score")
    hp_horizontal_rows = metric_float(metrics, "hp_horizontal_rows")
    hp_color_ratio = metric_float(metrics, "hp_color_ratio")
    green_ratio = metric_float(metrics, "green_ratio")
    skill_green_ratio = metric_float(metrics, "skill_green_ratio")
    body_score = metric_float(metrics, "body_score")
    body_bright_ratio = metric_float(metrics, "body_bright_ratio")
    strong_horizontal_hp_alive = (
        hp_horizontal_score >= TREANT_HORIZONTAL_HP_ALIVE_MIN
        and hp_horizontal_rows >= TREANT_HORIZONTAL_HP_ROWS_ALIVE_MIN
        and hp_color_ratio >= TREANT_HORIZONTAL_HP_COLOR_ALIVE_MIN
        and body_score >= TREANT_VISIBLE_BODY_ALIVE_MIN
    )
    visible_hp_band_alive = (
        hp_horizontal_score >= TREANT_VISIBLE_HP_BAND_ALIVE_MIN
        and hp_horizontal_rows >= TREANT_VISIBLE_HP_BAND_ROWS_ALIVE_MIN
        and hp_color_ratio >= TREANT_HORIZONTAL_HP_COLOR_ALIVE_MIN
        and (
            body_score >= TREANT_VISIBLE_BODY_ALIVE_MIN
            or green_ratio >= TREANT_VISIBLE_HP_BAND_GREEN_MIN
            or skill_green_ratio >= TREANT_VISIBLE_HP_BAND_SKILL_GREEN_MIN
        )
    )
    visible_low_color_hp_band_alive = (
        raw_alive
        and hp_horizontal_score >= TREANT_VISIBLE_LOW_COLOR_HP_BAND_ALIVE_MIN
        and hp_horizontal_rows >= TREANT_VISIBLE_HP_BAND_ROWS_ALIVE_MIN
        and body_score >= TREANT_VISIBLE_BODY_ALIVE_MIN
    )
    if not raw_alive:
        if strong_horizontal_hp_alive or visible_hp_band_alive:
            return True
        return False
    if lv is None or lv >= treant_revive_lv:
        return raw_alive

    late_pre_revive_round = round_number is not None and round_number >= TREANT_STRICT_HP_ROUND
    if not late_pre_revive_round:
        return raw_alive

    if (
        green_ratio >= TREANT_VISIBLE_GREEN_ALIVE_MIN
        or skill_green_ratio >= TREANT_VISIBLE_SKILL_GREEN_ALIVE_MIN
        or strong_horizontal_hp_alive
        or visible_hp_band_alive
        or visible_low_color_hp_band_alive
    ):
        return raw_alive
    if (
        body_score >= TREANT_VISIBLE_BODY_ALIVE_MIN
        and hp_color_ratio >= TREANT_VISIBLE_BODY_HP_COLOR_MIN
    ):
        return raw_alive
    if (
        body_score >= TREANT_VISIBLE_OCCLUDED_BODY_ALIVE_MIN
        and body_bright_ratio >= TREANT_VISIBLE_BODY_BRIGHT_ALIVE_MIN
    ):
        return raw_alive
    if (
        core_hp_bar_score <= 0.001
        and hp_color_ratio < TREANT_WEAK_HP_COLOR_MAX
        and hp_bar_score < TREANT_WEAK_HP_BAR_ALIVE_MIN
    ):
        return False
    return raw_alive


def effective_icegirl_alive(
    metrics: dict[str, Any],
    round_number: int | None,
    lv: int | None = None,
) -> bool:
    raw_alive = bool(metrics.get("alive_guess"))
    hp_bar_score = metric_float(metrics, "hp_bar_score")
    hp_color_ratio = metric_float(metrics, "hp_color_ratio")
    pale_ratio = metric_float(metrics, "pale_ratio")
    skill_blue_ratio = metric_float(metrics, "skill_blue_ratio")
    if (
        not raw_alive
        and round_number is not None
        and round_number < ICEGIRL_STRICT_HP_ROUND
        and hp_color_ratio >= ICEGIRL_EARLY_HP_COLOR_ALIVE_MIN
    ):
        return True
    if (
        raw_alive
        and (
            pale_ratio >= ICEGIRL_VISIBLE_PALE_ALIVE_MIN
            or skill_blue_ratio >= ICEGIRL_VISIBLE_BLUE_ALIVE_MIN
        )
    ):
        return True
    if (
        raw_alive
        and lv is not None
        and lv < 60
        and skill_blue_ratio < ICEGIRL_SKILL_BLUE_ALIVE_MIN
        and hp_bar_score <= 0.001
        and hp_color_ratio < ICEGIRL_NO_HP_COLOR_MAX
    ):
        return False
    if (
        raw_alive
        and round_number is not None
        and round_number >= ICEGIRL_STRICT_HP_ROUND
        and skill_blue_ratio >= ICEGIRL_SKILL_BLUE_ALIVE_MIN
    ):
        return True
    if (
        raw_alive
        and round_number is not None
        and round_number >= ICEGIRL_STRICT_HP_ROUND
        and hp_bar_score <= 0.001
        and hp_color_ratio < ICEGIRL_NO_HP_COLOR_MAX
    ):
        return False
    return raw_alive


def other_ally_slot_alive(
    characters: dict[str, Any], slot: str, default: bool = True
) -> bool:
    other_allies = characters.get("other_allies", {})
    slots_alive = other_allies.get("slots_alive", {})
    if isinstance(slots_alive, dict) and slot in slots_alive:
        if bool(slots_alive[slot]):
            return True
        metrics_key = OTHER_ALLY_SLOT_KEYS.get(slot)
        metrics = characters.get(metrics_key) if metrics_key is not None else None
        if slot == "center" and isinstance(metrics, dict):
            if other_center_occluded_alive_evidence(metrics):
                return True
        return isinstance(metrics, dict) and other_ally_weak_alive_evidence(metrics)

    metrics_key = OTHER_ALLY_SLOT_KEYS.get(slot)
    if metrics_key is None:
        return default
    metrics = characters.get(metrics_key)
    if isinstance(metrics, dict) and "alive_guess" in metrics:
        return bool(metrics.get("alive_guess"))
    return default


def other_ally_slot_alive_from_metrics(
    metrics: dict[str, Any], slot: str, default: bool = True
) -> bool:
    if not isinstance(metrics, dict):
        return default
    if bool(metrics.get("alive_guess", default)):
        return True
    if slot == "center" and other_center_occluded_alive_evidence(metrics):
        return True
    return other_ally_weak_alive_evidence(metrics)


def other_center_occluded_alive_evidence(metrics: dict[str, Any]) -> bool:
    hp_color_ratio = metric_float(metrics, "hp_color_ratio")
    body_score = metric_float(metrics, "body_score")
    body_bright_ratio = metric_float(metrics, "body_bright_ratio")
    body_edge_ratio = metric_float(metrics, "body_edge_ratio")
    body_contrast = metric_float(metrics, "body_contrast")
    return (
        hp_color_ratio >= OTHER_CENTER_OCCLUDED_HP_COLOR_MIN
        and body_score >= OTHER_CENTER_OCCLUDED_BODY_MIN
        and body_bright_ratio >= OTHER_CENTER_OCCLUDED_BRIGHT_MIN
        and body_edge_ratio >= OTHER_CENTER_OCCLUDED_EDGE_MIN
        and body_contrast >= OTHER_CENTER_OCCLUDED_CONTRAST_MIN
    )


def other_ally_weak_alive_evidence(metrics: dict[str, Any]) -> bool:
    hp_score = metric_float(metrics, "hp_horizontal_score")
    hp_color_ratio = metric_float(metrics, "hp_color_ratio")
    body_score = metric_float(metrics, "body_score")
    return (
        hp_score >= OTHER_SLOT_WEAK_HP_SCORE_ALIVE_MIN
        and hp_color_ratio >= OTHER_SLOT_WEAK_HP_COLOR_ALIVE_MIN
        and body_score >= OTHER_SLOT_WEAK_BODY_ALIVE_MIN
    )


def critical_other_ally_dead_through_round10(
    characters: dict[str, Any],
    round_number: int | None,
    formation: dict[str, str] | None = None,
) -> bool:
    if (
        round_number is None
        or round_number > OTHER_ALLY_CRITICAL_RESTART_THROUGH_ROUND
    ):
        return False
    return not effective_other_allies_alive(characters, round_number, formation)


def effective_other_allies_alive(
    characters: dict[str, Any],
    round_number: int | None,
    formation: dict[str, str] | None = None,
) -> bool:
    if formation is not None:
        monitored_slots = {
            formation[role]
            for role in OTHER_ALLY_ROLES
            if role in formation
        }
        if not monitored_slots:
            return True

        for slot in monitored_slots:
            metrics = slot_metrics(characters, slot)
            if not other_ally_slot_alive_from_metrics(metrics, slot, default=True):
                return False

        if round_number is None:
            return True

        if "lower_left" in monitored_slots:
            lower_left_metrics = slot_metrics(characters, "lower_left")
            if lower_left_strict_dead_by_metrics(lower_left_metrics, round_number):
                return False

        if "center" in monitored_slots:
            center_metrics = slot_metrics(characters, "center")
            if center_strict_dead_by_metrics(center_metrics, round_number):
                return False

        return True

    other_allies = characters.get("other_allies", {})
    raw_alive = bool(other_allies.get("alive_guess", True))
    slots_alive = other_allies.get("slots_alive", {})
    has_slot_detail = isinstance(slots_alive, dict) and bool(slots_alive)
    if not raw_alive and not has_slot_detail:
        return False

    for slot in OTHER_ALLY_SLOT_KEYS:
        if not other_ally_slot_alive(characters, slot, default=True):
            return False

    if round_number is None:
        return raw_alive

    lower_left_metrics = characters.get("other_lower_left", {})
    if lower_left_strict_dead_by_metrics(lower_left_metrics, round_number):
        return False

    center_metrics = characters.get("other_center", {})
    if center_strict_dead_by_metrics(center_metrics, round_number):
        return False

    return True


def lower_left_strict_dead_by_metrics(
    lower_left_metrics: dict[str, Any], round_number: int | None
) -> bool:
    if round_number is None:
        return False
    lower_left_has_hp_detail = isinstance(lower_left_metrics, dict) and any(
        key in lower_left_metrics
        for key in ("hp_alive_guess", "hp_horizontal_score", "hp_color_ratio")
    )
    lower_left_raw_alive = bool(lower_left_metrics.get("alive_guess", True))
    lower_left_hp_alive = bool(lower_left_metrics.get("hp_alive_guess"))
    lower_left_hp_score = metric_float(lower_left_metrics, "hp_horizontal_score")
    lower_left_hp_color = metric_float(lower_left_metrics, "hp_color_ratio")
    lower_left_body_score = metric_float(lower_left_metrics, "body_score")
    lower_left_body_bright = metric_float(lower_left_metrics, "body_bright_ratio")
    lower_left_body_edge = metric_float(lower_left_metrics, "body_edge_ratio")
    lower_left_body_contrast = metric_float(lower_left_metrics, "body_contrast")
    lower_left_has_near_hp_with_body = (
        lower_left_hp_score >= OTHER_LOWER_LEFT_NEAR_HP_ALIVE_MIN
        and lower_left_hp_color >= OTHER_LOWER_LEFT_NEAR_HP_COLOR_MIN
        and lower_left_body_score >= OTHER_LOWER_LEFT_BODY_CONFIRM_MIN
    )
    lower_left_has_occluded_body = (
        lower_left_body_score >= OTHER_LOWER_LEFT_OCCLUDED_BODY_MIN
        and lower_left_body_bright >= OTHER_LOWER_LEFT_OCCLUDED_BRIGHT_MIN
        and lower_left_body_edge >= OTHER_LOWER_LEFT_OCCLUDED_EDGE_MIN
        and lower_left_body_contrast >= OTHER_LOWER_LEFT_OCCLUDED_CONTRAST_MIN
    )
    if (
        round_number >= OTHER_LOWER_LEFT_STRICT_HP_ROUND
        and round_number <= OTHER_ALLY_CRITICAL_RESTART_THROUGH_ROUND
        and lower_left_has_hp_detail
        and lower_left_raw_alive
        and not (
            lower_left_hp_alive
            or lower_left_hp_score >= OTHER_LOWER_LEFT_ROUND9_HP_ALIVE_MIN
            or lower_left_has_near_hp_with_body
            or lower_left_has_occluded_body
        )
    ):
        return True
    return False


def center_strict_dead_by_metrics(
    center_metrics: dict[str, Any], round_number: int | None
) -> bool:
    if round_number is None:
        return False
    center_raw_alive = bool(center_metrics.get("alive_guess", True))
    center_hp_alive = bool(center_metrics.get("hp_alive_guess"))
    center_hp_score = metric_float(center_metrics, "hp_horizontal_score")
    center_has_strong_hp = (
        center_hp_alive or center_hp_score >= OTHER_CENTER_STRONG_HP_MIN
    )
    center_body_score = metric_float(center_metrics, "body_score")
    center_has_weak_alive_evidence = (
        center_hp_score >= OTHER_CENTER_WEAK_HP_MIN
        and center_body_score >= OTHER_CENTER_WEAK_BODY_MIN
    )
    if (
        round_number >= OTHER_CENTER_BODY_STRICT_ROUND
        and center_raw_alive
        and not center_has_strong_hp
        and not center_has_weak_alive_evidence
        and center_body_score < OTHER_CENTER_BODY_MIN
    ):
        return True
    return False


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(args: list[str], timeout: float = 30) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, text=True, capture_output=True, timeout=timeout)


def adb_devices(adb_path: str) -> list[tuple[str, str]]:
    proc = run([adb_path, "devices"], timeout=15)
    if proc.returncode:
        raise RuntimeError(f"ADB devices failed: {proc.stderr.strip()}")
    devices: list[tuple[str, str]] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line or line.startswith("List of devices"):
            continue
        parts = line.split()
        if len(parts) >= 2:
            devices.append((parts[0], parts[1]))
    return devices


def local_emulator(serial: str) -> bool:
    match = re.fullmatch(r"(?:127\.0\.0\.1:|localhost:|emulator-)([1-9][0-9]{0,4})", serial)
    return bool(match and int(match[1]) <= 65535)


def select_emulator(target: str, devices: list[tuple[str, str]]) -> str:
    online = [s for s, state in devices if state == "device" and local_emulator(s)]
    if target == "auto":
        if len(online) != 1:
            raise RuntimeError(f"Expected one local emulator, found {len(online)}. Select an emulator explicitly.")
        return online[0]
    if target not in online:
        raise RuntimeError(f"Local emulator {target} is not online. Check ADB and the selected port.")
    return target


def bind_emulator(args: argparse.Namespace) -> None:
    # Pin one local emulator before any capture or input.
    if args.serial != "auto" and not local_emulator(args.serial):
        raise ValueError("Use auto, 127.0.0.1:PORT, localhost:PORT or emulator-NNNN.")
    devices = adb_devices(args.adb)
    if (":" in args.serial and not getattr(args, "skip_connect", False)
            and (args.serial, "device") not in devices):
        run([args.adb, "connect", args.serial], timeout=5)
        devices = adb_devices(args.adb)
    args.serial = select_emulator(args.serial, devices)
    args.skip_connect = True


def ensure_device(args: argparse.Namespace) -> None:
    if getattr(args, "skip_connect", False):
        return

    if args.serial in ("auto", ""):
        args.serial = select_emulator("auto", adb_devices(args.adb))
        return

    if ":" in args.serial:
        run([args.adb, "connect", args.serial], timeout=15)


def should_retry_adb(proc: subprocess.CompletedProcess[str]) -> bool:
    if proc.returncode == 0:
        return False
    text = f"{proc.stdout}\n{proc.stderr}".lower()
    return any(marker in text for marker in ADB_RETRY_ERRORS)


def adb(args: argparse.Namespace, adb_args: list[str], timeout: float = 30) -> subprocess.CompletedProcess[str]:
    ensure_device(args)
    proc = run([args.adb, "-s", args.serial, *adb_args], timeout=timeout)
    # A lost acknowledgement does not prove that a tap failed.
    if adb_args[:3] != ["shell", "input", "tap"] and should_retry_adb(proc) and not getattr(args, "zak_stream", False):
        ensure_device(args)
        proc = run([args.adb, "-s", args.serial, *adb_args], timeout=timeout)
    return proc


def tap(args: argparse.Namespace, x: int, y: int) -> None:
    if getattr(args, "device_kind", "emulator") == "usb":
        args.usb_stream.tap((x, y))
        return
    proc = adb(args, ["shell", "input", "tap", str(x), str(y)], timeout=10)
    if proc.returncode != 0:
        raise RuntimeError(
            f"ADB tap failed at ({x},{y}) using {args.serial}: "
            f"stdout={proc.stdout.strip()} stderr={proc.stderr.strip()}"
        )


def reset_capture_outputs(h264_path: Path, frame_path: Path, frames_dir: Path) -> None:
    if h264_path.exists():
        h264_path.unlink()
    if frame_path.exists():
        frame_path.unlink()
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)


def read_exact(stream: Any, size: int) -> bytes:
    chunks: list[bytes] = []
    remaining = size
    while remaining > 0:
        chunk = stream.read(remaining)
        if not chunk:
            raise EOFError("stream ended")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def read_png(stream: Any) -> bytes:
    signature = read_exact(stream, len(PNG_SIGNATURE))
    if signature != PNG_SIGNATURE:
        window = signature
        while PNG_SIGNATURE not in window:
            byte = stream.read(1)
            if not byte:
                raise EOFError("PNG signature not found")
            window = (window + byte)[-len(PNG_SIGNATURE) :]

    chunks = [PNG_SIGNATURE]
    while True:
        header = read_exact(stream, 8)
        length = int.from_bytes(header[:4], "big")
        chunk_type = header[4:8]
        payload_crc = read_exact(stream, length + 4)
        chunks.append(header)
        chunks.append(payload_crc)
        if chunk_type == b"IEND":
            return b"".join(chunks)


def zak_video_filter(fps: float) -> str:
    # Fixed byte count for the reader. Never stretch a rotated stream into a match.
    return (f"fps={fps:g},scale=720:1280:flags=area:"
            "force_original_aspect_ratio=decrease,pad=720:1280:(ow-iw)/2:(oh-ih)/2")


class StreamFrameSource:
    def __init__(self, args: argparse.Namespace, run_dir: Path) -> None:
        self.args = args
        self.run_dir = run_dir
        self.usb = getattr(args, "device_kind", "emulator") == "usb"
        self.raw = self.usb or getattr(args, "zak_stream", False)
        self.size = args.usb.stream_size(args.usb_layout) if self.usb else (720, 1280)
        self.adb_proc: subprocess.Popen[bytes] | None = None
        self.ffmpeg_proc: subprocess.Popen[bytes] | None = None
        self.frames: queue.Queue[tuple[float, bytes]] = queue.Queue(maxsize=4)
        self.errors: queue.Queue[str] = queue.Queue()
        self.stream_ended = threading.Event()
        self.thread: threading.Thread | None = None

    def start(self) -> None:
        self.stop()
        ensure_device(self.args)
        adb_cmd = [
            self.args.adb,
            "-s",
            self.args.serial,
            "exec-out",
            "screenrecord",
            "--output-format=h264",
            "--time-limit",
            "180",
            "-",
        ]
        if self.usb:
            self.args.usb_stream.check()
            w, h = self.size
            adb_cmd = [*self.args.usb.prefix(self.args), "exec-out", "screenrecord",
                       "--output-format=h264", "--size", f"{w}x{h}", "--time-limit", "180", "-"]
        ffmpeg_cmd = [
            FFMPEG,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            "pipe:0",
            "-vf",
            f"fps={self.args.analysis_fps:g}",
            "-f",
            "image2pipe",
            "-vcodec",
            "png",
            "pipe:1",
        ]
        if self.raw:
            self.stream_ended.clear()
            vf = zak_video_filter(self.args.analysis_fps)
            if self.usb:
                # screenrecord preserves the physical aspect ratio. Do not letterbox a second time.
                vf = f"fps={self.args.analysis_fps:g},scale={w}:{h}:flags=area"
            ffmpeg_cmd = [
                FFMPEG, "-loglevel", "error", "-threads", "1", "-probesize", "32",
                "-analyzeduration", "0", "-f", "h264", "-i", "pipe:0",
                "-vf", vf, "-threads", "1",
                "-f", "rawvideo", "-pix_fmt", "bgr24", "pipe:1",
            ]
            self.frames = queue.Queue(maxsize=1)
        self.adb_proc = subprocess.Popen(
            adb_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        self.ffmpeg_proc = subprocess.Popen(
            ffmpeg_cmd,
            stdin=self.adb_proc.stdout,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        if self.adb_proc.stdout is not None:
            self.adb_proc.stdout.close()
        self.thread = threading.Thread(target=self._read_frames, daemon=True)
        self.thread.start()
        append_startup_trace(self.run_dir, "stream_started")

    def stop(self) -> None:
        for proc in (self.ffmpeg_proc, self.adb_proc):
            if proc is not None and proc.poll() is None:
                proc.terminate()
        time.sleep(0.05)
        for proc in (self.ffmpeg_proc, self.adb_proc):
            if proc is not None and proc.poll() is None:
                proc.kill()
        if self.thread is not None:
            self.thread.join(timeout=0.5)
        self.ffmpeg_proc = None
        self.adb_proc = None

    def _read_frames(self) -> None:
        frames = self.frames
        ended = self.stream_ended
        try:
            if self.ffmpeg_proc is None or self.ffmpeg_proc.stdout is None:
                raise RuntimeError("ffmpeg stream is not open")
            stream = self.ffmpeg_proc.stdout
            while True:
                png = read_exact(stream, self.size[0] * self.size[1] * 3) if self.raw else read_png(stream)
                item = (time.perf_counter(), png)
                while frames.full():
                    try:
                        frames.get_nowait()
                    except queue.Empty:
                        break
                frames.put_nowait(item)
        except Exception as exc:
            self.errors.put(f"{type(exc).__name__}: {exc}")
        finally:
            ended.set()

    def ensure_started(self) -> None:
        if (
            self.adb_proc is None
            or self.ffmpeg_proc is None
            or self.adb_proc.poll() is not None
            or self.ffmpeg_proc.poll() is not None
        ):
            self.start()

    def next_frame(self, timeout: float) -> bytes:
        if self.raw:
            return self.next_raw_frame(timeout)
        self.ensure_started()
        try:
            _captured_at, png = self.frames.get(timeout=timeout)
        except queue.Empty as exc:
            error = ""
            while not self.errors.empty():
                error = self.errors.get_nowait()
            self.start()
            raise RuntimeError(f"stream produced no frame within {timeout:g}s {error}".strip()) from exc

        while True:
            try:
                _captured_at, png = self.frames.get_nowait()
            except queue.Empty:
                return png

    def next_raw_frame(self, timeout: float) -> bytes:
        # screenrecord exits after 180 seconds. EOF must renew the stream
        # without resetting the battle state or repeating a tap.
        for attempt in range(3):
            self.ensure_started()
            deadline = time.perf_counter() + timeout
            while time.perf_counter() < deadline:
                try:
                    stamp, data = self.frames.get(timeout=.08)
                    if time.perf_counter() - stamp < .25:
                        return data
                except queue.Empty:
                    if self.stream_ended.is_set():
                        break
            append_startup_trace(self.run_dir, f"stream_renewal={attempt + 1}")
            self.stop()
        if getattr(self, "usb", False):
            raise RuntimeError("No fresh USB video. Check Android H.264 screenrecord and FFmpeg.")
        raise RuntimeError("No fresh 9:16 H.264 video from the selected emulator. Check screenrecord and FFmpeg.")

    def capture_frames(self, sample: int) -> list[Path]:
        h264_path = self.run_dir / f"sample_{sample:03d}.h264"
        frame_path = self.run_dir / f"sample_{sample:03d}.png"
        frames_dir = self.run_dir / f"sample_{sample:03d}_frames"
        reset_capture_outputs(h264_path, frame_path, frames_dir)

        retries = max(1, int(getattr(self.args, "capture_retries", 1)))
        timeout = max(3.0, float(getattr(self.args, "capture_seconds", 1)) + 2.0)
        last_error = ""
        for attempt in range(1, retries + 1):
            try:
                png = self.next_frame(timeout)
                frame = frames_dir / "frame_001.png"
                frame.write_bytes(png)
                shutil.copyfile(frame, frame_path)
                if attempt > 1:
                    append_startup_trace(self.run_dir, f"stream_capture_retry_recovered={sample} attempt={attempt}")
                return [frame]
            except RuntimeError as exc:
                last_error = str(exc)
                append_startup_trace(
                    self.run_dir,
                    f"stream_capture_attempt_failed={sample} attempt={attempt}/{retries} error={last_error}",
                )
                if attempt < retries:
                    time.sleep(0.1)
        raise RuntimeError(f"stream capture failed after {retries} attempt(s): {last_error}")


def decode_frames(args: argparse.Namespace, h264_path: Path, frames_dir: Path) -> list[Path]:
    ffmpeg = [
        FFMPEG,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "h264",
        "-i",
        str(h264_path),
        "-vf",
        f"fps={args.analysis_fps:g}",
        str(frames_dir / "frame_%03d.png"),
    ]
    subprocess.run(ffmpeg, check=True, timeout=20)
    frames = sorted(frames_dir.glob("frame_*.png"))
    if not frames:
        raise RuntimeError(f"ffmpeg produced no frames from {h264_path}")
    return frames


def capture_frames(
    args: argparse.Namespace,
    run_dir: Path,
    sample: int,
    stream_source: StreamFrameSource | None = None,
) -> list[Path]:
    if args.capture_mode == "stream":
        if stream_source is None:
            raise RuntimeError("stream capture mode requires StreamFrameSource")
        return stream_source.capture_frames(sample)

    h264_path = run_dir / f"sample_{sample:03d}.h264"
    frame_path = run_dir / f"sample_{sample:03d}.png"
    frames_dir = run_dir / f"sample_{sample:03d}_frames"
    capture_retries = max(1, int(getattr(args, "capture_retries", 1)))
    last_error = ""

    for attempt in range(1, capture_retries + 1):
        reset_capture_outputs(h264_path, frame_path, frames_dir)
        try:
            ensure_device(args)
            if args.capture_mode == "device-file":
                device_path = f"/sdcard/codex_capture_{sample:03d}.h264"
                adb(args, ["shell", "rm", "-f", device_path], timeout=10)
                proc = adb(
                    args,
                    [
                        "shell",
                        "screenrecord",
                        "--output-format=h264",
                        "--time-limit",
                        str(args.capture_seconds),
                        device_path,
                    ],
                    timeout=args.capture_seconds + 10,
                )
                last_error = f"{proc.stdout}\n{proc.stderr}"
                if proc.returncode == 0:
                    pull = adb(args, ["pull", device_path, str(h264_path)], timeout=30)
                    last_error = f"{pull.stdout}\n{pull.stderr}"
                    adb(args, ["shell", "rm", "-f", device_path], timeout=10)
                if not h264_path.exists() or h264_path.stat().st_size == 0:
                    raise RuntimeError(last_error)
            else:
                cmd = [
                    args.adb,
                    "-s",
                    args.serial,
                    "exec-out",
                    "screenrecord",
                    "--output-format=h264",
                    "--time-limit",
                    str(args.capture_seconds),
                    "-",
                ]
                with h264_path.open("wb") as out:
                    proc = subprocess.run(cmd, stdout=out, stderr=subprocess.PIPE, timeout=args.capture_seconds + 10)
                last_error = proc.stderr.decode(errors="replace")
                if not h264_path.exists() or h264_path.stat().st_size == 0:
                    raise RuntimeError(last_error)

            frames = decode_frames(args, h264_path, frames_dir)
            shutil.copyfile(frames[-1], frame_path)
            if attempt > 1:
                append_startup_trace(run_dir, f"capture_retry_recovered={sample} attempt={attempt}")
            return frames
        except (RuntimeError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            append_startup_trace(
                run_dir,
                f"capture_attempt_failed={sample} attempt={attempt}/{capture_retries} error={last_error}",
            )
            if attempt >= capture_retries:
                break
            ensure_device(args)
            time.sleep(0.2)

    raise RuntimeError(f"capture failed after {capture_retries} attempt(s): {last_error}")


def capture_failure_item(capture_sample: int, error: BaseException, consecutive_failures: int) -> dict[str, Any]:
    return {
        "sample": None,
        "capture_sample": capture_sample,
        "frame_index": None,
        "scene": "capture_error",
        "action": "capture_skip",
        "reason": "capture failed after retries; skipping sample",
        "error_type": type(error).__name__,
        "error": str(error),
        "consecutive_capture_failures": consecutive_failures,
    }


def read_state(root: Path, frame: Path, sample_dir: Path, vision_module: Any, lv_module: Any) -> dict[str, Any]:
    probe = vision_module.probe(frame, sample_dir)
    lv_result = lv_module.read_lv(root, Path(probe["rois"]["lv"]["roi"]))
    round_module = read_state.round_module
    round_result = round_module.read_round(root, Path(probe["rois"]["round"]["roi"]))
    return {
        "scene": probe["scene_guess"]["state"],
        "scene_metrics": probe["scene_guess"]["metrics"],
        "lv": lv_result["lv"],
        "lv_text": lv_result["text"],
        "lv_scores": lv_result["scores"],
        "lv_min_score": lv_result.get("min_score"),
        "round": round_result["round"],
        "round_text": round_result["text"],
        "round_score": round_result["score"],
        "characters": probe["characters"],
        "frame": str(frame),
        "probe_json": probe["json"],
    }


def restart_battle(args: argparse.Namespace) -> None:
    tap(args, *TAP_PAUSE)
    time.sleep(args.pause_restart_delay)
    tap(args, *TAP_RESTART)
    time.sleep(args.restart_start_delay)
    tap(args, *TAP_START)
    time.sleep(args.after_start_delay)


def pause_at_goal(args, ctx, state, source, run_dir, zak, reader, vision):
    """One guarded pause only. A changed screen must never fall through to a retry."""
    if args.dry_run:
        return
    phone = args.device_kind == "usb"
    red = ctx.mode in ("red_boss", "all_allies_survive") or ctx.require_all_allies_alive_before_lv > 0
    r, lv = state["round"], state["effective_lv"]
    image, visible, paused = None, [], False
    status, reason = "handover", "unverified_menu"

    def read():
        if source is None:
            frames = capture_frames(args, run_dir, state["capture_sample"] + 1)
            frame = vision.read_image(frames[-1])
        else:
            data = np.frombuffer(source.next_frame(timeout=2), dtype=np.uint8)
            frame = data.reshape((1280, 720, 3)) if phone else cv2.imdecode(data, cv2.IMREAD_COLOR)
        if frame is None or frame.shape != (1280, 720, 3):
            raise zak.SceneChanged("display_changed")
        return frame, zak.scene(frame)

    def hp_slots(characters):
        slots = set()
        for slot in state["formation"].values():
            metrics = slot_metrics(characters, slot)
            if metrics.get("red_hp_rows", 0) >= 3 or (not red and metrics.get("hp_alive_guess")):
                slots.add(slot)
        return slots

    try:
        if phone:
            before = source.tap(TAP_PAUSE)
        else:
            if zak.check_game(args) != (720, 1280):
                raise zak.SceneChanged("display_changed")
            before, kind = read()
            if kind != "battle":
                raise zak.SceneChanged("input_target_changed")
            tap(args, *TAP_PAUSE)
        visible = sorted(hp_slots(state["characters"]) & hp_slots(vision.character_metrics(before)))
        image, r, lv = zak.verified_menu(lambda *a, **kw: zak.wait_for_scene(read, *a, **kw), reader)
        paused = True
        if r != ctx.final_goal_round or lv is None or lv < ctx.final_goal_lv:
            status, reason = "review", "hud_uncertain"
        elif len(visible) < (5 if red else 1):
            status, reason = "review", "survival_unverified"
        else:
            status, reason = "goal", "verify_goal"
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError, cv2.error) as exc:
        append_startup_trace(run_dir, f"goal_pause: {exc}")
        if isinstance(exc, zak.SceneChanged):
            reason = str(exc)

    count = state["restart_count"]
    result = dict(boss="red_boss" if red else "classic", status=status, reason=reason,
                  paused=paused, round=r, lv=lv, stable_hp_slots=visible, restarts=count)
    path = run_dir / "pause-result.json"
    if paused:
        write_image(run_dir / f"{status}_{count}_paused.png", image)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(result, indent=2), encoding="utf-8")
    temp.replace(path)
    if status == "goal":
        finish_legacy_pace(ctx, "goal")
    scene = "menu" if paused else "unknown"
    append_log(run_dir / "rule_run.jsonl", dict(result, action=status, scene=scene, effective_lv=lv,
                                              sample=state["sample"], restart_count=count))
    print(f"sample={state['sample']} scene={scene} round={r} lv={lv} action={status} "
          f"restarts={count} reason={reason}", flush=True)


def restart_from_menu(args: argparse.Namespace) -> None:
    tap(args, *TAP_RESTART)
    time.sleep(args.restart_start_delay)
    tap(args, *TAP_START)
    time.sleep(args.after_start_delay)


def post_restart_settle_delay(args: argparse.Namespace) -> float:
    return max(float(args.sample_delay), float(args.post_restart_settle_delay))


def append_log(log_path: Path, item: dict[str, Any]) -> None:
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(item, ensure_ascii=False) + "\n")


def append_startup_trace(run_dir: Path, message: str) -> None:
    trace_path = run_dir / "startup_trace.log"
    with trace_path.open("a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")


def write_image(path: Path, image: np.ndarray) -> None:
    ok, data = cv2.imencode(path.suffix or ".png", image)
    if not ok:
        raise RuntimeError(f"Could not encode image: {path}")
    data.tofile(str(path))


def annotate_victory_screenshot(
    source_path: Path,
    output_path: Path,
    *,
    effective_lv: int | None,
    last_round: int | None,
) -> bool:
    try:
        data = np.fromfile(str(source_path), dtype=np.uint8)
    except OSError:
        return False
    if data.size == 0:
        return False

    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None:
        return False

    h, w = image.shape[:2]
    label = f"LV {effective_lv}" if effective_lv is not None else "LV unreadable"

    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = max(0.75, min(w, h) / 760.0)
    thickness = max(2, int(round(font_scale * 2)))
    (text_w, text_h), baseline = cv2.getTextSize(label, font, font_scale, thickness)
    pad_x = max(16, int(w * 0.035))
    pad_y = max(12, int(h * 0.012))
    x1 = max(8, int((w - text_w) / 2) - pad_x)
    y1 = max(8, int(h * 0.035))
    x2 = min(w - 8, x1 + text_w + pad_x * 2)
    y2 = min(h - 8, y1 + text_h + baseline + pad_y * 2)

    overlay = image.copy()
    cv2.rectangle(overlay, (x1, y1), (x2, y2), (16, 23, 42), -1)
    image = cv2.addWeighted(overlay, 0.62, image, 0.38, 0)
    cv2.rectangle(image, (x1, y1), (x2, y2), (95, 190, 255), max(1, thickness - 1))
    text_x = x1 + pad_x
    text_y = y1 + pad_y + text_h
    cv2.putText(image, label, (text_x, text_y), font, font_scale, (6, 10, 18), thickness + 2, cv2.LINE_AA)
    cv2.putText(image, label, (text_x, text_y), font, font_scale, (255, 255, 255), thickness, cv2.LINE_AA)
    write_image(output_path, image)
    return True


def save_top_right_lv_crop(source_path: Path, output_path: Path) -> bool:
    try:
        data = np.fromfile(str(source_path), dtype=np.uint8)
    except OSError:
        return False
    if data.size == 0:
        return False

    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None:
        return False

    h, w = image.shape[:2]
    x1 = int(w * 0.70)
    y1 = int(h * 0.015)
    x2 = w
    y2 = int(h * 0.18)
    crop = image[y1:y2, x1:x2].copy()
    if crop.size == 0:
        return False

    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    gray = cv2.createCLAHE(clipLimit=4.0, tileGridSize=(8, 8)).apply(gray)
    gray = cv2.GaussianBlur(gray, (0, 0), 0.6)
    sharp = cv2.addWeighted(gray, 1.8, cv2.GaussianBlur(gray, (0, 0), 2.2), -0.8, 0)
    enhanced = cv2.normalize(sharp, None, 0, 255, cv2.NORM_MINMAX)
    enhanced = cv2.resize(enhanced, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
    enhanced = cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)
    write_image(output_path, enhanced)
    return True


def save_last_battle_frame(frame: Path, run_dir: Path) -> Path | None:
    target = run_dir / "last_battle_frame.png"
    try:
        shutil.copyfile(frame, target)
    except OSError:
        return None
    return target


def save_victory_snapshot(
    run_dir: Path,
    frame: Path,
    state: dict[str, Any],
    *,
    effective_lv: int | None,
    raw_lv: int | None,
    last_round: int | None,
    action: str,
    reason: str,
    top_right_source_frame: Path | None = None,
) -> dict[str, Any]:
    screenshot_path = run_dir / "victory.png"
    display_screenshot_path = run_dir / "victory_with_lv.png"
    top_right_lv_screenshot_path = run_dir / "victory_top_right_lv_clear.png"
    meta_path = run_dir / "victory.json"
    shutil.copyfile(frame, screenshot_path)
    display_screenshot = screenshot_path
    if annotate_victory_screenshot(
        screenshot_path,
        display_screenshot_path,
        effective_lv=effective_lv,
        last_round=last_round,
    ):
        display_screenshot = display_screenshot_path
    top_right_crop_source = screenshot_path
    if top_right_source_frame is not None and top_right_source_frame.exists():
        top_right_crop_source = top_right_source_frame
    top_right_lv_screenshot = ""
    if save_top_right_lv_crop(top_right_crop_source, top_right_lv_screenshot_path):
        top_right_lv_screenshot = str(top_right_lv_screenshot_path)
    metadata = {
        "captured_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "scene": state.get("scene"),
        "action": action,
        "reason": reason,
        "lv": effective_lv,
        "raw_lv": raw_lv,
        "last_round": last_round,
        "sample": state.get("sample"),
        "capture_sample": state.get("capture_sample"),
        "frame_index": state.get("frame_index"),
        "source_frame": str(frame),
        "screenshot": str(screenshot_path),
        "display_screenshot": str(display_screenshot),
        "top_right_lv_screenshot": top_right_lv_screenshot,
        "top_right_lv_source_frame": str(top_right_crop_source),
    }
    meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "victory_screenshot": str(display_screenshot),
        "victory_raw_screenshot": str(screenshot_path),
        "victory_top_right_lv_screenshot": top_right_lv_screenshot,
        "victory_meta": str(meta_path),
        "victory_lv": effective_lv,
        "victory_round": last_round,
    }


def should_save_result_snapshot(ctx: RuleContext) -> bool:
    return ctx.last_lv is not None or ctx.last_round is not None


def save_result_snapshot_from_context(
    run_dir: Path,
    frame: Path,
    state: dict[str, Any],
    ctx: RuleContext,
    *,
    raw_lv: int | None,
    action: str,
    reason: str,
    top_right_source_frame: Path | None = None,
) -> dict[str, Any]:
    if not should_save_result_snapshot(ctx):
        return {}
    return save_victory_snapshot(
        run_dir,
        frame,
        state,
        effective_lv=ctx.last_lv,
        raw_lv=raw_lv,
        last_round=ctx.last_round,
        action=action,
        reason=reason,
        top_right_source_frame=top_right_source_frame,
    )


def capture_sequence(max_samples: int):
    sample = 1
    while max_samples <= 0 or sample <= max_samples:
        yield sample
        sample += 1


def in_pre_round10_critical_window(ctx: RuleContext) -> bool:
    return (
        ctx.last_round is None
        or ctx.last_round <= OTHER_ALLY_CRITICAL_RESTART_THROUGH_ROUND
    )


def select_frames(
    frames: list[Path], frame_mode: str, *, critical_scan: bool = False
) -> list[tuple[int, Path]]:
    indexed = list(enumerate(frames, start=1))
    if frame_mode == "latest" and indexed and not critical_scan:
        return [indexed[-1]]
    return indexed


def cleanup_sample_artifacts(run_dir: Path, sample: int) -> dict[str, int]:
    prefix = f"sample_{sample:03d}"
    deleted = {"files": 0, "dirs": 0}

    for path in (run_dir / f"{prefix}.h264", run_dir / f"{prefix}.png"):
        if path.exists() and path.is_file():
            path.unlink()
            deleted["files"] += 1

    for path in [run_dir / f"{prefix}_frames", *run_dir.glob(f"{prefix}_frame_*_probe")]:
        if path.exists():
            if path.is_dir():
                shutil.rmtree(path)
                deleted["dirs"] += 1
            elif path.is_file():
                path.unlink()
                deleted["files"] += 1

    return deleted


def should_keep_sample_artifacts(state: dict[str, Any]) -> bool:
    action = str(state.get("action", ""))
    unknown_streak = int(state.get("unknown_scene_streak") or 0)
    prep_retry_count = int(state.get("prep_retry_count") or 0)
    if (
        state.get("scene") == "unknown"
        and unknown_streak >= UNKNOWN_DIAGNOSTIC_KEEP_STREAK
        and (unknown_streak - UNKNOWN_DIAGNOSTIC_KEEP_STREAK) % UNKNOWN_DIAGNOSTIC_KEEP_EVERY == 0
    ):
        return True
    if action == "start_retry":
        return prep_retry_count in (1, 2, 3, 10) or (
            prep_retry_count > 0 and prep_retry_count % 60 == 0
        )
    return action in ARTIFACT_KEEP_ACTIONS


def prep_start_settle_delay(args: argparse.Namespace) -> float:
    return max(float(args.after_start_delay), PREP_START_SETTLE_DELAY)


def limit_reached(count: int, limit: int) -> bool:
    return limit > 0 and count >= limit


def is_post55_resolution(reason: str) -> bool:
    return (
        reason.startswith("treant revived after LV")
        or reason.startswith("treant did not revive after LV")
        or reason == "round reset before treant revive; restarting"
        or reason == "pause/menu before treant revive; restarting"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--run-dir", default="")
    parser.add_argument("--adb", default=ADB_DEFAULT)
    parser.add_argument("--serial", default=SERIAL_DEFAULT)
    parser.add_argument("--device-kind", choices=("emulator", "usb"), default="emulator")
    parser.add_argument("--probe-boss", choices=("zak", "classic", "red_boss"), default="zak")
    parser.add_argument("--max-samples", type=int, default=20)
    parser.add_argument("--max-restarts", type=int, default=5)
    parser.add_argument("--capture-seconds", type=int, default=1)
    parser.add_argument("--analysis-fps", type=float, default=4.0)
    parser.add_argument("--frame-mode", choices=["all", "latest"], default="all")
    parser.add_argument("--critical-frame-scan", action="store_true")
    parser.add_argument("--capture-mode", choices=["exec-out", "device-file", "stream"], default="exec-out")
    parser.add_argument("--sample-delay", type=float, default=0.2)
    parser.add_argument("--pause-restart-delay", type=float, default=0.3)
    parser.add_argument("--restart-start-delay", type=float, default=0.3)
    parser.add_argument("--after-start-delay", type=float, default=0.3)
    parser.add_argument("--post-restart-settle-delay", type=float, default=1.2)
    parser.add_argument("--start-from-prep", action="store_true")
    parser.add_argument("--start-retries", type=int, default=3)
    parser.add_argument("--resume-menu", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--pid-file", default="")
    parser.add_argument("--skip-connect", action="store_true")
    parser.add_argument("--stop-after-post55-resolution", action="store_true")
    parser.add_argument("--cleanup-temp-after-sample", action="store_true")
    parser.add_argument("--keep-decision-artifacts", action="store_true")
    parser.add_argument("--capture-retries", type=int, default=3)
    parser.add_argument("--max-consecutive-capture-failures", type=int, default=5)
    parser.add_argument("--rules-config", default="")
    parser.add_argument("--formation-config", default="")
    parser.add_argument("--zak-pause-round", type=int, choices=range(1, 15))
    parser.add_argument("--zak-resume", action="store_true")
    probe = parser.add_mutually_exclusive_group()
    probe.add_argument("--list-emulators", action="store_true")
    probe.add_argument("--check-emulator", action="store_true")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    if args.device_kind == "usb":
        args.usb = load_module(root / "outputs" / "mumu-usb.py", "mumu_usb")
    if args.list_emulators or args.check_emulator:
        # Do not create or overwrite a battle log during device setup.
        import sys
        import tempfile
        try:
            if args.device_kind == "usb" and args.list_emulators:
                info = args.usb.inventory(args.adb)
            elif args.device_kind == "usb":
                zak = load_module(root / "outputs" / "mumu-zak.py", "mumu_zak")
                with tempfile.TemporaryDirectory() as folder:
                    source, kind = args.usb.open_phone(sys.modules[__name__], args, root,
                                                       Path(folder), zak.scene, args.probe_boss, probe=True)
                    try:
                        info = dict(serial=args.serial, width=args.usb_layout[0], height=args.usb_layout[1],
                                    scene=kind, rect=source.view.rect)
                    finally:
                        source.stop()
            elif args.list_emulators:
                devices = adb_devices(args.adb)
                info = {"devices": [s for s, state in devices if state == "device" and local_emulator(s)]}
            else:
                zak = load_module(root / "outputs" / "mumu-zak.py", "mumu_zak")
                with tempfile.TemporaryDirectory() as folder:
                    if args.probe_boss == "zak":
                        info = zak.probe_emulator(sys.modules[__name__], args, Path(folder))
                    else:
                        vision = load_module(root / "outputs" / "mumu-vision-probe.py", "vision")
                        info = zak.probe_emulator(sys.modules[__name__], args, Path(folder), vision)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
            print(json.dumps({"error": str(exc)}))
            raise SystemExit(1)
        print(json.dumps(info))
        return
    run_dir = Path(args.run_dir) if args.run_dir else root / "work" / "mumu_rule_run"
    if not run_dir.is_absolute():
        run_dir = root / run_dir
    run_dir.mkdir(parents=True, exist_ok=True)
    log_path = run_dir / "rule_run.jsonl"
    if log_path.exists():
        log_path.unlink()
    append_startup_trace(run_dir, f"pid={os.getpid()} parsed_args")
    if args.pid_file:
        pid_path = Path(args.pid_file)
        if not pid_path.is_absolute():
            pid_path = root / pid_path
        pid_path.parent.mkdir(parents=True, exist_ok=True)
        pid_path.write_text(str(os.getpid()), encoding="utf-8")
        append_startup_trace(run_dir, f"pid_file_written={pid_path}")

    append_startup_trace(run_dir, "loading_modules")
    vision_module = load_module(root / "outputs" / "mumu-vision-probe.py", "mumu_vision_probe")
    lv_module = load_module(root / "outputs" / "mumu-read-lv-template.py", "mumu_read_lv_template")
    read_state.round_module = load_module(
        root / "outputs" / "mumu-read-round-template.py", "mumu_read_round_template"
    )

    zak = load_module(root / "outputs" / "mumu-zak.py", "mumu_zak")
    if load_extended_rule_settings(args.rules_config)[3] == "zak":
        import sys
        zak.monitor(sys.modules[__name__], args, root, run_dir, lv_module, read_state.round_module)
        return
    if args.zak_pause_round or args.zak_resume:
        raise ValueError("Zak controls require the zak profile")

    append_startup_trace(run_dir, "ensure_device_start")
    if args.device_kind == "emulator":
        bind_emulator(args)
    append_startup_trace(run_dir, f"ensure_device_done serial={args.serial}")

    level_gates, treant_revive_lv, idina_death_lv = load_rule_settings(args.rules_config)
    append_startup_trace(run_dir, f"level_gates={level_gates}")
    append_startup_trace(run_dir, f"treant_revive_lv={treant_revive_lv}")
    append_startup_trace(run_dir, f"idina_death_lv={idina_death_lv}")
    formation = load_formation(args.formation_config)
    append_startup_trace(run_dir, f"formation={formation}")
    ctx = make_rule_context(args.rules_config)
    pause_reader = zak.Reader(root, lv_module, read_state.round_module)
    append_startup_trace(
        run_dir,
        f"rule_mode={ctx.mode} req_allies_lv={ctx.require_all_allies_alive_before_lv} "
        f"death_confirm={ctx.death_confirm_samples} handover={ctx.handover_on_gate_pass}",
    )
    restart_count = 0
    prep_retry_count = 0
    logical_sample = 0
    consecutive_capture_failures = 0
    handover_snapshot_saved = False
    last_handover_lv: int | None = None
    last_handover_round: int | None = None
    if args.device_kind == "usb":
        import sys
        boss = "red_boss" if ctx.mode in ("all_allies_survive", "red_boss") else "classic"
        stream_source, _ = args.usb.open_phone(sys.modules[__name__], args, root, run_dir, zak.scene, boss)
        args.resume_menu = False
        args.start_retries = 1
    else:
        stream_source = StreamFrameSource(args, run_dir) if args.capture_mode == "stream" else None
    last_battle_frame_path: Path | None = None
    if stream_source is not None:
        atexit.register(stream_source.stop)

    for capture_sample in capture_sequence(args.max_samples):
        keep_sample_artifacts = False
        try:
            append_startup_trace(run_dir, f"capture_start={capture_sample}")
            try:
                frames = capture_frames(args, run_dir, capture_sample, stream_source)
            except (RuntimeError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
                if args.device_kind == "usb" and not isinstance(exc, args.usb.FrameNotReady):
                    raise
                consecutive_capture_failures += 1
                state = capture_failure_item(capture_sample, exc, consecutive_capture_failures)
                keep_sample_artifacts = keep_sample_artifacts or should_keep_sample_artifacts(state)
                append_log(log_path, state)
                append_startup_trace(
                    run_dir,
                    f"capture_skip={capture_sample} consecutive={consecutive_capture_failures} error={type(exc).__name__}: {exc}",
                )
                print(
                    f"capture={capture_sample} action=capture_skip "
                    f"failures={consecutive_capture_failures} reason={state['reason']}"
                )
                if limit_reached(consecutive_capture_failures, args.max_consecutive_capture_failures):
                    print(f"max consecutive capture failures reached: {consecutive_capture_failures}")
                    return
                time.sleep(args.sample_delay)
                continue
            consecutive_capture_failures = 0
            append_startup_trace(run_dir, f"capture_done={capture_sample} frames={len(frames)}")
            batch_interrupted = False

            critical_frame_scan = (
                args.critical_frame_scan
                and args.frame_mode == "latest"
                and in_pre_round10_critical_window(ctx)
            )
            selected_frames = select_frames(
                frames,
                args.frame_mode,
                critical_scan=critical_frame_scan,
            )
            selected_mode = (
                f"{args.frame_mode}+pre_round10_all"
                if critical_frame_scan
                else args.frame_mode
            )
            append_startup_trace(
                run_dir,
                f"selected_frames={len(selected_frames)} mode={selected_mode} total={len(frames)}",
            )

            for frame_index, frame in selected_frames:
                logical_sample += 1
                sample_dir = run_dir / f"sample_{capture_sample:03d}_frame_{frame_index:03d}_probe"
                state = read_state(root, frame, sample_dir, vision_module, lv_module)
                if args.device_kind == "usb":
                    kind = stream_source.current_scene
                    if kind == "menu" or (kind == "prep" and ctx.last_round is not None):
                        print("USB manual handover; no input sent.", flush=True)
                        return
                    if kind != "unknown":
                        state["scene"] = kind
                    elif state["scene"] != "victory":
                        return
                state.update(
                    {
                        "sample": logical_sample,
                        "capture_sample": capture_sample,
                        "frame_index": frame_index,
                    }
                )
                if state["scene"] == "unknown":
                    ctx.unknown_scene_streak += 1
                else:
                    ctx.unknown_scene_streak = 0
                state["unknown_scene_streak"] = ctx.unknown_scene_streak

                if state["scene"] == "victory":
                    raw_victory_lv = state["lv"]
                    victory_lv = effective_menu_lv(ctx, raw_victory_lv)
                    action = "victory_stop"
                    finish_legacy_pace(ctx, action)
                    reason = "victory screen reached; stopping without confirmation click"
                    state.update(
                        {
                            "action": action,
                            "reason": reason,
                            "restart_count": restart_count,
                            "raw_lv": raw_victory_lv,
                            "effective_lv": victory_lv,
                            "last_lv": ctx.last_lv,
                            "last_round": ctx.last_round,
                        }
                    )
                    state.update(
                        save_victory_snapshot(
                            run_dir,
                            frame,
                            state,
                            effective_lv=victory_lv,
                            raw_lv=raw_victory_lv,
                            last_round=ctx.last_round,
                            action=action,
                            reason=reason,
                            top_right_source_frame=last_battle_frame_path,
                        )
                    )
                    keep_sample_artifacts = True
                    append_log(log_path, state)
                    print(
                        f"capture={capture_sample} frame={frame_index} sample={logical_sample} "
                        f"scene=victory lv={victory_lv} raw_lv={raw_victory_lv} "
                        f"last_round={ctx.last_round} action={action} reason={reason}"
                    )
                    return

                if state["scene"] == "reward":
                    raw_reward_lv = state["lv"]
                    if should_save_result_snapshot(ctx):
                        action = "result_snapshot_stop"
                        reason = (
                            "reward/result screen reached after battle; "
                            "saving final screenshot without continuing"
                        )
                        result_lv = ctx.last_lv
                        state.update(
                            {
                                "action": action,
                                "reason": reason,
                                "restart_count": restart_count,
                                "raw_lv": raw_reward_lv,
                                "effective_lv": result_lv,
                                "last_lv": ctx.last_lv,
                                "round": None,
                                "raw_round": None,
                                "last_round": ctx.last_round,
                            }
                        )
                        state.update(
                            save_result_snapshot_from_context(
                                run_dir,
                                frame,
                                state,
                                ctx,
                                raw_lv=raw_reward_lv,
                                action=action,
                                reason=reason,
                                top_right_source_frame=last_battle_frame_path,
                            )
                        )
                        keep_sample_artifacts = True
                        append_log(log_path, state)
                        print(
                            f"capture={capture_sample} frame={frame_index} sample={logical_sample} "
                            f"scene=reward lv={result_lv} raw_lv={raw_reward_lv} "
                            f"last_round={ctx.last_round} action={action} reason={reason}"
                        )
                        return

                    action = "reward_continue"
                    reason = "reward screen reached without battle context; tapping once to continue"
                    state.update(
                        {
                            "lv": None,
                            "raw_lv": None,
                            "effective_lv": None,
                            "round": None,
                            "raw_round": None,
                            "action": action,
                            "reason": reason,
                            "restart_count": restart_count,
                        }
                    )
                    keep_sample_artifacts = keep_sample_artifacts or should_keep_sample_artifacts(state)
                    append_log(log_path, state)
                    print(
                        f"capture={capture_sample} frame={frame_index} sample={logical_sample} "
                        f"scene=reward action={action} reason={reason}"
                    )
                    if not args.dry_run:
                        tap(args, *TAP_REWARD_CONTINUE)
                    time.sleep(max(args.sample_delay, 0.5))
                    batch_interrupted = True
                    break

                if state["scene"] == "ranking":
                    action = "ranking_close"
                    reason = "ranking screen reached; closing without starting battle"
                    state.update(
                        {
                            "lv": None,
                            "raw_lv": None,
                            "effective_lv": None,
                            "round": None,
                            "raw_round": None,
                            "action": action,
                            "reason": reason,
                            "restart_count": restart_count,
                        }
                    )
                    keep_sample_artifacts = keep_sample_artifacts or should_keep_sample_artifacts(state)
                    append_log(log_path, state)
                    print(
                        f"capture={capture_sample} frame={frame_index} sample={logical_sample} "
                        f"scene=ranking action={action} reason={reason}"
                    )
                    if not args.dry_run:
                        tap(args, *TAP_RANKING_CLOSE)
                    time.sleep(max(args.sample_delay, 0.5))
                    batch_interrupted = True
                    break

                if state["scene"] == "no_resource":
                    raw_no_resource_lv = state["lv"]
                    action = "no_resource_stop"
                    reason = "resource insufficient; stopping without tapping Start Battle"
                    state.update(
                        {
                            "lv": None,
                            "raw_lv": raw_no_resource_lv,
                            "effective_lv": ctx.last_lv,
                            "round": None,
                            "raw_round": None,
                            "last_lv": ctx.last_lv,
                            "last_round": ctx.last_round,
                            "action": action,
                            "reason": reason,
                            "restart_count": restart_count,
                        }
                    )
                    if should_save_result_snapshot(ctx):
                        state.update(
                            save_result_snapshot_from_context(
                                run_dir,
                                frame,
                                state,
                                ctx,
                                raw_lv=raw_no_resource_lv,
                                action=action,
                                reason=(
                                    "resource/no-reward screen reached after battle; "
                                    "saving final screenshot with last LV"
                                ),
                                top_right_source_frame=last_battle_frame_path,
                            )
                        )
                    keep_sample_artifacts = True
                    append_log(log_path, state)
                    print(
                        f"capture={capture_sample} frame={frame_index} sample={logical_sample} "
                        f"scene=no_resource lv={ctx.last_lv} raw_lv={raw_no_resource_lv} "
                        f"last_round={ctx.last_round} action={action} reason={reason}"
                    )
                    return

                if state["scene"] == "exploring":
                    action = "exploring_wait"
                    reason = "auto exploration in progress; waiting without tapping Start Battle"
                    state.update(
                        {
                            "lv": None,
                            "raw_lv": None,
                            "effective_lv": None,
                            "round": None,
                            "raw_round": None,
                            "action": action,
                            "reason": reason,
                            "restart_count": restart_count,
                        }
                    )
                    keep_sample_artifacts = keep_sample_artifacts or should_keep_sample_artifacts(state)
                    append_log(log_path, state)
                    print(
                        f"capture={capture_sample} frame={frame_index} sample={logical_sample} "
                        f"scene=exploring action={action} reason={reason}"
                    )
                    time.sleep(max(args.sample_delay, 1.0))
                    batch_interrupted = True
                    break

                can_retry_start = args.start_retries <= 0 or prep_retry_count < args.start_retries
                if (
                    args.start_from_prep
                    and state["scene"] == "prep"
                    and can_retry_start
                    and not ctx.handover_triggered
                ):
                    prep_retry_count += 1
                    settle_delay = prep_start_settle_delay(args)
                    state.update(
                        {
                            "lv": None,
                            "raw_lv": None,
                            "effective_lv": None,
                            "round": None,
                            "raw_round": None,
                            "action": "start_retry",
                            "reason": "prep screen still visible; tapping battle",
                            "restart_count": restart_count,
                            "prep_retry_count": prep_retry_count,
                            "prep_start_settle_delay": settle_delay,
                        }
                    )
                    keep_sample_artifacts = keep_sample_artifacts or should_keep_sample_artifacts(state)
                    append_log(log_path, state)
                    print(
                        f"capture={capture_sample} frame={frame_index} sample={logical_sample} "
                        f"scene=prep action=start_retry reason=prep screen still visible; tapping battle"
                    )
                    if not args.dry_run:
                        tap(args, *TAP_START)
                    ctx = make_rule_context(args.rules_config)
                    handover_snapshot_saved = False
                    last_handover_lv = None
                    last_handover_round = None
                    time.sleep(settle_delay)
                    batch_interrupted = True
                    break

                if (args.resume_menu or ctx.pause_on_last_gate) and state["scene"] == "pause_or_menu":
                    raw_menu_lv = state["lv"]
                    menu_lv = effective_menu_lv(ctx, raw_menu_lv)
                    action, reason = evaluate_menu(ctx, menu_lv)
                    if action == "menu_restart":
                        restart_count += 1

                    state.update(
                        {
                            "action": action,
                            "reason": reason,
                            "restart_count": restart_count,
                            "raw_lv": raw_menu_lv,
                            "effective_lv": menu_lv,
                            "last_lv": ctx.last_lv,
                        }
                    )
                    keep_sample_artifacts = keep_sample_artifacts or should_keep_sample_artifacts(state)
                    append_log(log_path, state)
                    print(
                        f"capture={capture_sample} frame={frame_index} sample={logical_sample} "
                        f"scene=pause_or_menu lv={menu_lv} raw_lv={raw_menu_lv} "
                        f"action={action} reason={reason}"
                    )
                    if action == "menu_stop":
                        return
                    if not args.dry_run and not ctx.handover_triggered:
                        if action == "menu_restart":
                            restart_from_menu(args)
                        elif action == "menu_continue":
                            tap(args, *TAP_CONTINUE)
                    if args.stop_after_post55_resolution and is_post55_resolution(reason):
                        return
                    if action == "menu_restart":
                        ctx = make_rule_context(args.rules_config)
                        handover_snapshot_saved = False
                        last_handover_lv = None
                        last_handover_round = None
                        prep_retry_count = 0
                        if limit_reached(restart_count, args.max_restarts):
                            print(f"max restarts reached: {restart_count}")
                            return
                        time.sleep(post_restart_settle_delay(args))
                    elif action == "menu_wait_victory":
                        time.sleep(max(float(args.sample_delay), 0.3))
                    else:
                        time.sleep(1.5)
                    batch_interrupted = True
                    break

                if state["scene"] == "battle":
                    prep_retry_count = 0
                    level_gates, treant_revive_lv, idina_death_lv = reload_rule_settings_if_changed(
                        args.rules_config,
                        level_gates,
                        treant_revive_lv,
                        idina_death_lv,
                        run_dir,
                        ctx,
                    )
                    ctx.level_gates = level_gates
                    ctx.treant_revive_lv = treant_revive_lv
                    ctx.idina_death_lv = idina_death_lv
                    device = ("usb-" if args.device_kind == "usb" else "") + args.serial
                    sync_legacy_pace(ctx, root / "work", device, formation, dry_run=args.dry_run)

                lv = state["lv"]
                round_number = state.get("round")
                scene = state["scene"]
                round_for_character_checks = round_number
                if (
                    scene == "battle"
                    and round_number is not None
                    and ctx.last_round is not None
                    and round_number < ctx.last_round
                ):
                    round_for_character_checks = ctx.last_round

                treant_lv = lv
                if ctx.last_lv is not None and (treant_lv is None or treant_lv < ctx.last_lv):
                    treant_lv = ctx.last_lv
                treant_metrics = treant_metrics_for_role(state["characters"], formation)
                icegirl_metrics = character_metrics_for_role(state["characters"], formation, "C")
                treant_raw_alive = bool(treant_metrics.get("alive_guess"))
                treant_alive = effective_treant_alive(
                    treant_metrics,
                    treant_lv,
                    round_number,
                    ctx.last_round,
                    treant_revive_lv,
                )
                icegirl_raw_alive = bool(icegirl_metrics.get("alive_guess"))
                icegirl_alive = effective_icegirl_alive(
                    icegirl_metrics,
                    round_for_character_checks,
                    treant_lv,
                )
                other_characters_alive = effective_other_allies_alive(
                    state["characters"],
                    round_for_character_checks,
                    formation,
                )
                critical_other_ally_dead = critical_other_ally_dead_through_round10(
                    state["characters"],
                    round_for_character_checks,
                    formation,
                )
                other_characters_raw_alive = other_characters_alive
                any_ally_dead, dead_ally_slot, dead_ally_slots, slot_status_map = (
                    check_formation_allies_status(
                        state["characters"],
                        formation,
                    )
                )
                decision = evaluate_rule(
                    ctx,
                    sample=logical_sample,
                    scene=scene,
                    raw_lv=lv,
                    round_number=round_number,
                    treant_alive=treant_alive,
                    icegirl_alive=icegirl_alive,
                    other_characters_alive=other_characters_alive,
                    critical_other_ally_dead=critical_other_ally_dead,
                    any_ally_dead=any_ally_dead,
                    dead_ally_slot=dead_ally_slot,
                    dead_ally_slots=dead_ally_slots,
                    slot_status_map=slot_status_map,
                )
                action = decision["action"]
                reason = decision["reason"]

                slots_text = format_slot_status_summary(
                    slot_status_map,
                    decision.get("slot_dead_streaks"),
                    ctx.death_confirm_samples,
                )
                state.update(
                    {
                        "restart_count": restart_count,
                        "treant_raw_alive": treant_raw_alive,
                        "treant_effective_alive": treant_alive,
                        "icegirl_raw_alive": icegirl_raw_alive,
                        "icegirl_effective_alive": icegirl_alive,
                        "other_allies_raw_alive": other_characters_raw_alive,
                        "other_allies_effective_alive": other_characters_alive,
                        "critical_other_ally_dead": critical_other_ally_dead,
                        "any_ally_dead": any_ally_dead,
                        "dead_ally_slot": dead_ally_slot,
                        "dead_ally_slots": dead_ally_slots,
                        "slot_status_map": slot_status_map,
                        "slots_summary": slots_text,
                        "formation": formation,
                        "level_gates": [
                            {"round": gate_round, "min_lv": min_lv}
                            for gate_round, min_lv in level_gates
                        ],
                        "treant_revive_lv": treant_revive_lv,
                        "idina_death_lv": idina_death_lv,
                        **decision,
                    }
                )
                if scene == "battle" and (
                    decision["effective_lv"] is not None or decision["round"] is not None
                ):
                    saved_battle_frame = save_last_battle_frame(frame, run_dir)
                    if saved_battle_frame is not None:
                        last_battle_frame_path = saved_battle_frame
                        state["last_battle_frame"] = str(saved_battle_frame)
                if action == "handover":
                    finish_legacy_pace(ctx, action)
                    eff_lv = decision["effective_lv"]
                    eff_round = decision["round"]
                    if (
                        not handover_snapshot_saved
                        or (eff_lv is not None and (last_handover_lv is None or eff_lv > last_handover_lv))
                        or (eff_round is not None and (last_handover_round is None or eff_round > last_handover_round))
                    ):
                        state.update(
                            save_result_snapshot_from_context(
                                run_dir,
                                frame,
                                state,
                                ctx,
                                raw_lv=lv,
                                action=action,
                                reason=reason,
                                top_right_source_frame=last_battle_frame_path,
                            )
                        )
                        handover_snapshot_saved = True
                        if eff_lv is not None:
                            last_handover_lv = eff_lv
                        if eff_round is not None:
                            last_handover_round = eff_round
                keep_sample_artifacts = keep_sample_artifacts or should_keep_sample_artifacts(state)
                append_log(log_path, state)
                print(
                    f"capture={capture_sample} frame={frame_index} sample={logical_sample} "
                    f"scene={scene} lv={decision['effective_lv']} raw_lv={decision['raw_lv']} "
                    f"last_lv={decision['last_lv']} round={decision['round']} raw_round={decision['raw_round']} "
                    f"round_status={decision['round_status']} "
                    f"treant={treant_alive} raw_treant={treant_raw_alive} "
                    f"icegirl={icegirl_alive} raw_icegirl={icegirl_raw_alive} "
                    f"others={other_characters_alive} raw_others={other_characters_raw_alive} "
                    f"critical_other={critical_other_ally_dead} any_ally_dead={any_ally_dead} "
                    f"other_streak={decision['other_allies_dead_streak']} "
                    f"ally_streak={decision['ally_dead_streak']} slots={slots_text} "
                    f"handover={decision['handover_triggered']} "
                    f"action={action} restarts={restart_count} reason={reason}"
                )

                if action == "pause":
                    pause_at_goal(args, ctx, state, stream_source, run_dir, zak, pause_reader, vision_module)
                    return
                if action == "restart" and not ctx.handover_triggered:
                    restart_count += 1
                    if not args.dry_run:
                        restart_battle(args)
                        finish_legacy_pace(ctx, action)
                    if args.stop_after_post55_resolution and is_post55_resolution(reason):
                        return
                    ctx = make_rule_context(args.rules_config)
                    handover_snapshot_saved = False
                    last_handover_lv = None
                    last_handover_round = None
                    prep_retry_count = 0
                    if limit_reached(restart_count, args.max_restarts):
                        print(f"max restarts reached: {restart_count}")
                        return
                    time.sleep(post_restart_settle_delay(args))
                    batch_interrupted = True
                    break
                if args.stop_after_post55_resolution and is_post55_resolution(reason):
                    return

            if not batch_interrupted:
                time.sleep(args.sample_delay)
        finally:
            if args.cleanup_temp_after_sample and not (
                args.keep_decision_artifacts and keep_sample_artifacts
            ):
                deleted = cleanup_sample_artifacts(run_dir, capture_sample)
                append_startup_trace(
                    run_dir,
                    f"cleanup_done={capture_sample} files={deleted['files']} dirs={deleted['dirs']}",
                )
            elif args.cleanup_temp_after_sample:
                append_startup_trace(
                    run_dir,
                    f"cleanup_skipped_keep_decision_artifacts={capture_sample}",
                )


if __name__ == "__main__":
    main()
