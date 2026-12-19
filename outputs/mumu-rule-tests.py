from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from pathlib import Path


def load_runner():
    path = Path(__file__).with_name("mumu-rule-runner.py")
    spec = importlib.util.spec_from_file_location("mumu_rule_runner", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def add_python_deps() -> None:
    start = Path(__file__).resolve()
    for base in start.parents:
        deps = base / "work" / "python_deps"
        if deps.exists():
            deps_text = str(deps)
            if deps_text not in sys.path:
                sys.path.insert(0, deps_text)
            return


def load_round_reader():
    add_python_deps()
    path = Path(__file__).with_name("mumu-read-round-template.py")
    spec = importlib.util.spec_from_file_location("mumu_read_round_template", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_summary():
    path = Path(__file__).with_name("mumu-run-summary.py")
    spec = importlib.util.spec_from_file_location("mumu_run_summary", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_case(name: str, samples: list[dict], expected_actions: list[str]) -> None:
    runner = load_runner()
    ctx = runner.RuleContext()
    actions: list[str] = []
    reasons: list[str] = []
    for idx, sample in enumerate(samples, start=1):
        decision = runner.evaluate_rule(ctx, sample=idx, scene="battle", **sample)
        actions.append(decision["action"])
        reasons.append(decision["reason"])

    if actions != expected_actions:
        raise AssertionError(f"{name}: actions {actions} != {expected_actions}; reasons={reasons}")

    print(f"PASS {name}: {actions}")


def run_case_with_effective_lv(
    name: str,
    samples: list[dict],
    expected_actions: list[str],
    expected_effective_lv: list[int | None],
) -> None:
    runner = load_runner()
    ctx = runner.RuleContext()
    actions: list[str] = []
    effective_lv: list[int | None] = []
    reasons: list[str] = []
    for idx, sample in enumerate(samples, start=1):
        decision = runner.evaluate_rule(ctx, sample=idx, scene="battle", **sample)
        actions.append(decision["action"])
        effective_lv.append(decision["effective_lv"])
        reasons.append(decision["reason"])

    if actions != expected_actions:
        raise AssertionError(f"{name}: actions {actions} != {expected_actions}; reasons={reasons}")
    if effective_lv != expected_effective_lv:
        raise AssertionError(f"{name}: effective LV {effective_lv} != {expected_effective_lv}")

    print(f"PASS {name}: {actions} effective_lv={effective_lv}")


def run_menu_case(name: str, ctx_setup: str, menu_lv: int | None, expected_action: str, expected_reason: str) -> None:
    runner = load_runner()
    ctx = runner.RuleContext()
    if ctx_setup == "waiting_post55_revive":
        runner.evaluate_rule(
            ctx,
            sample=1,
            scene="battle",
            raw_lv=56,
            round_number=10,
            treant_alive=False,
            icegirl_alive=True,
        )

    action, reason = runner.evaluate_menu(ctx, menu_lv)
    if (action, reason) != (expected_action, expected_reason):
        raise AssertionError(
            f"{name}: menu decision {(action, reason)} != {(expected_action, expected_reason)}"
        )

    print(f"PASS {name}: {action} reason={reason}")


def run_menu_holds_prior_lv_case() -> None:
    runner = load_runner()
    ctx = runner.RuleContext()
    runner.evaluate_rule(
        ctx,
        sample=1,
        scene="battle",
        raw_lv=59,
        round_number=11,
        treant_alive=True,
        icegirl_alive=True,
    )

    menu_lv = runner.effective_menu_lv(ctx, 50)
    action, reason = runner.evaluate_menu(ctx, menu_lv)
    if menu_lv != 59 or action != "menu_wait_victory":
        raise AssertionError(
            "menu LV should hold prior battle LV59 and wait for victory instead of restarting from raw LV50, "
            f"got menu_lv={menu_lv} action={action} reason={reason}"
        )

    print("PASS menu holds prior battle LV when menu OCR drops")


def run_cleanup_case() -> None:
    runner = load_runner()
    with tempfile.TemporaryDirectory() as temp_dir:
        run_dir = Path(temp_dir)
        keep_log = run_dir / "rule_run.jsonl"
        keep_log.write_text("{}\n", encoding="utf-8")
        (run_dir / "console.log").write_text("console\n", encoding="utf-8")
        (run_dir / "startup_trace.log").write_text("trace\n", encoding="utf-8")

        (run_dir / "sample_001.h264").write_bytes(b"h264")
        (run_dir / "sample_001.png").write_bytes(b"png")
        frames_dir = run_dir / "sample_001_frames"
        frames_dir.mkdir()
        (frames_dir / "frame_001.png").write_bytes(b"frame")
        probe_dir = run_dir / "sample_001_frame_001_probe"
        probe_dir.mkdir()
        (probe_dir / "vision_probe.json").write_text("{}", encoding="utf-8")

        runner.cleanup_sample_artifacts(run_dir, 1)

        removed = [
            "sample_001.h264",
            "sample_001.png",
            "sample_001_frames",
            "sample_001_frame_001_probe",
        ]
        leftovers = [name for name in removed if (run_dir / name).exists()]
        if leftovers:
            raise AssertionError(f"cleanup left sample artifacts behind: {leftovers}")
        if not keep_log.exists():
            raise AssertionError("cleanup removed rule_run.jsonl")

    print("PASS cleanup removes per-sample temp artifacts and keeps logs")


def run_victory_snapshot_case() -> None:
    runner = load_runner()
    with tempfile.TemporaryDirectory() as temp_dir:
        run_dir = Path(temp_dir)
        frame = run_dir / "sample_001.png"
        battle_frame = run_dir / "last_battle_frame.png"
        image = runner.np.zeros((180, 100, 3), dtype=runner.np.uint8)
        image[:] = (30, 25, 20)
        runner.write_image(frame, image)
        battle_image = runner.np.zeros((180, 100, 3), dtype=runner.np.uint8)
        battle_image[:] = (90, 90, 90)
        runner.write_image(battle_frame, battle_image)
        state = {
            "scene": "pause_or_menu",
            "sample": 7,
            "capture_sample": 3,
            "frame_index": 1,
        }

        snapshot = runner.save_victory_snapshot(
            run_dir,
            frame,
            state,
            effective_lv=62,
            raw_lv=62,
            last_round=15,
            action="victory_stop",
            reason="victory screen reached; stopping without confirmation click",
            top_right_source_frame=battle_frame,
        )

        screenshot = Path(snapshot["victory_screenshot"])
        raw_screenshot = Path(snapshot["victory_raw_screenshot"])
        meta_path = Path(snapshot["victory_meta"])
        if not raw_screenshot.exists():
            raise AssertionError("raw victory screenshot was not copied")
        if not screenshot.exists() or screenshot.name != "victory_with_lv.png":
            raise AssertionError(f"labeled victory screenshot was not created, got {screenshot}")
        if not meta_path.exists():
            raise AssertionError("victory metadata was not written")
        metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        if metadata["lv"] != 62 or metadata["last_round"] != 15:
            raise AssertionError(f"victory metadata should record reached LV and round, got {metadata}")
        if Path(metadata["display_screenshot"]).name != "victory_with_lv.png":
            raise AssertionError(f"victory metadata should point to labeled screenshot, got {metadata}")
        clear_lv = Path(metadata["top_right_lv_screenshot"])
        if not clear_lv.exists() or clear_lv.name != "victory_top_right_lv_clear.png":
            raise AssertionError(f"victory metadata should point to clear top-right LV crop, got {metadata}")
        if Path(snapshot["victory_top_right_lv_screenshot"]).name != "victory_top_right_lv_clear.png":
            raise AssertionError(f"snapshot should return clear top-right LV crop, got {snapshot}")
        if Path(metadata["top_right_lv_source_frame"]).name != "last_battle_frame.png":
            raise AssertionError(f"top-right LV crop should use last battle frame, got {metadata}")

        runner.cleanup_sample_artifacts(run_dir, 1)
        if not screenshot.exists() or not raw_screenshot.exists() or not meta_path.exists() or not clear_lv.exists():
            raise AssertionError("cleanup should not remove victory snapshot files")

    print("PASS victory snapshot persists labeled screenshot and final LV metadata")


def run_result_snapshot_candidate_case() -> None:
    runner = load_runner()
    blank = runner.RuleContext()
    if runner.should_save_result_snapshot(blank):
        raise AssertionError("reward/result snapshot should require prior battle progress")

    with_lv = runner.RuleContext()
    with_lv.last_lv = 62
    if not runner.should_save_result_snapshot(with_lv):
        raise AssertionError("reward/result snapshot should save after battle LV was observed")

    with_round = runner.RuleContext()
    with_round.last_round = 15
    if not runner.should_save_result_snapshot(with_round):
        raise AssertionError("reward/result snapshot should save after battle round was observed")

    with tempfile.TemporaryDirectory() as temp_dir:
        run_dir = Path(temp_dir)
        frame = run_dir / "sample_no_resource.png"
        image = runner.np.zeros((180, 100, 3), dtype=runner.np.uint8)
        image[:] = (18, 20, 24)
        runner.write_image(frame, image)
        state = {
            "scene": "no_resource",
            "sample": 99,
            "capture_sample": 99,
            "frame_index": 1,
        }
        ctx = runner.RuleContext()
        ctx.last_lv = 62
        ctx.last_round = 13
        snapshot = runner.save_result_snapshot_from_context(
            run_dir,
            frame,
            state,
            ctx,
            raw_lv=None,
            action="no_resource_stop",
            reason="resource/no-reward screen reached after battle; saving final screenshot with last LV",
        )
        screenshot = Path(snapshot["victory_screenshot"])
        meta_path = Path(snapshot["victory_meta"])
        if not screenshot.exists() or screenshot.name != "victory_with_lv.png":
            raise AssertionError(f"no-resource fallback should create labeled screenshot, got {screenshot}")
        metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        if metadata["lv"] != 62 or metadata["last_round"] != 13:
            raise AssertionError(f"no-resource fallback should record last LV/round, got {metadata}")
        clear_lv = Path(metadata["top_right_lv_screenshot"])
        if not clear_lv.exists() or clear_lv.name != "victory_top_right_lv_clear.png":
            raise AssertionError(f"no-resource fallback should create clear top-right LV crop, got {metadata}")

    print("PASS reward/result fallback saves final screenshot from prior battle progress")


def run_keep_decision_artifacts_case() -> None:
    runner = load_runner()
    kept_actions = [
        "exploring_wait",
        "restart",
        "menu_restart",
        "menu_continue",
        "menu_wait_victory",
        "no_resource_stop",
        "ranking_close",
        "result_snapshot_stop",
        "victory_stop",
        "wait_next_sample",
        "reward_continue",
    ]
    dropped_actions = ["continue", "observe", "capture_skip"]

    for action in kept_actions:
        if not runner.should_keep_sample_artifacts({"action": action}):
            raise AssertionError(f"{action} should keep sample artifacts")
    for action in dropped_actions:
        if runner.should_keep_sample_artifacts({"action": action}):
            raise AssertionError(f"{action} should not keep sample artifacts")
    if runner.should_keep_sample_artifacts({"action": "start_retry"}):
        raise AssertionError("start_retry without retry count should not keep sample artifacts")
    if runner.should_keep_sample_artifacts({"action": "start_retry", "prep_retry_count": 4}):
        raise AssertionError("prep retry 4 should not keep sample artifacts")
    for retry_count in (1, 2, 3, 10, 60):
        if not runner.should_keep_sample_artifacts(
            {"action": "start_retry", "prep_retry_count": retry_count}
        ):
            raise AssertionError(f"prep retry {retry_count} should keep diagnostic artifacts")
    if runner.should_keep_sample_artifacts(
        {"action": "observe", "scene": "unknown", "unknown_scene_streak": 9}
    ):
        raise AssertionError("unknown streak 9 should not keep sample artifacts")
    if not runner.should_keep_sample_artifacts(
        {"action": "observe", "scene": "unknown", "unknown_scene_streak": 10}
    ):
        raise AssertionError("unknown streak 10 should keep sample artifacts")
    if runner.should_keep_sample_artifacts(
        {"action": "observe", "scene": "unknown", "unknown_scene_streak": 39}
    ):
        raise AssertionError("unknown streak 39 should not keep sample artifacts")
    if not runner.should_keep_sample_artifacts(
        {"action": "observe", "scene": "unknown", "unknown_scene_streak": 40}
    ):
        raise AssertionError("unknown streak 40 should keep sample artifacts")

    print("PASS decision artifacts are kept only for inspectable actions")


def run_summary_battle_only_case() -> None:
    summary_module = load_summary()
    records = [
        {
            "scene": "prep",
            "lv": 55,
            "effective_lv": 55,
            "round": None,
            "action": "start_retry",
            "reason": "prep screen still visible; tapping battle",
        },
        *[
            {
                "scene": "unknown",
                "unknown_scene_streak": index,
                "action": "observe",
                "reason": "",
            }
            for index in range(1, 41)
        ],
        {
            "scene": "battle",
            "effective_lv": 49,
            "round": 7,
            "action": "restart",
            "reason": "LV below 50 by round 7",
        },
        {
            "scene": "battle",
            "effective_lv": 48,
            "round": 5,
            "action": "restart",
            "reason": "treant dead before LV55",
        },
    ]
    summary = summary_module.summarize(records)
    if summary["battle_max_lv"] != 49 or summary["max_lv"] != 49:
        raise AssertionError(f"summary should ignore prep LV for max, got {summary}")
    if summary["battle_max_round"] != 7:
        raise AssertionError(f"summary should use battle round only, got {summary}")
    if summary["battle_lv55_or_higher"] != 0:
        raise AssertionError(f"prep LV55 should not count as battle LV55+, got {summary}")
    if len(summary["level_gate_restarts"]) != 1:
        raise AssertionError(f"summary should count one level gate restart, got {summary}")
    if len(summary["death_like_restarts"]) != 1:
        raise AssertionError(f"summary should count one death-like restart, got {summary}")
    if summary["unknown_samples"] != 40 or summary["longest_unknown_streak"] != 40:
        raise AssertionError(f"summary should count unknown streak diagnostics, got {summary}")
    if len(summary["unknown_diagnostic_samples"]) != 2:
        raise AssertionError(f"summary should expose unknown diagnostic samples, got {summary}")

    print("PASS summary uses battle-only progress and flags death-like restarts")


def run_capture_retry_case() -> None:
    runner = load_runner()
    with tempfile.TemporaryDirectory() as temp_dir:
        run_dir = Path(temp_dir)
        args = SimpleNamespace(
            capture_mode="exec-out",
            adb="adb",
            serial="serial",
            capture_seconds=1,
            analysis_fps=1,
            capture_retries=2,
        )

        calls = {"screenrecord": 0, "ffmpeg": 0}
        original_run = runner.subprocess.run
        original_ensure_device = runner.ensure_device

        def fake_run(cmd, *positional, **kwargs):
            if cmd[0] == runner.FFMPEG:
                calls["ffmpeg"] += 1
                if calls["ffmpeg"] == 1:
                    return subprocess.CompletedProcess(cmd, 0)
                output_pattern = Path(cmd[-1])
                output_pattern.parent.mkdir(parents=True, exist_ok=True)
                (output_pattern.parent / "frame_001.png").write_bytes(b"frame")
                return subprocess.CompletedProcess(cmd, 0)

            calls["screenrecord"] += 1
            stdout = kwargs.get("stdout")
            if stdout is not None:
                stdout.write(b"h264")
            return subprocess.CompletedProcess(cmd, 0, stderr=b"")

        try:
            runner.subprocess.run = fake_run
            runner.ensure_device = lambda _args: None
            frames = runner.capture_frames(args, run_dir, 1)
        finally:
            runner.subprocess.run = original_run
            runner.ensure_device = original_ensure_device

        if len(frames) != 1:
            raise AssertionError(f"capture retry produced {len(frames)} frames")
        if calls != {"screenrecord": 2, "ffmpeg": 2}:
            raise AssertionError(f"unexpected retry calls: {calls}")

    print("PASS capture retry handles empty ffmpeg output")


def run_restart_click_timing_case() -> None:
    runner = load_runner()
    args = SimpleNamespace(
        sample_delay=0.1,
        pause_restart_delay=0.3,
        restart_start_delay=0.3,
        after_start_delay=0.3,
        post_restart_settle_delay=1.2,
    )
    taps: list[tuple[int, int]] = []
    sleeps: list[float] = []
    original_tap = runner.tap
    original_sleep = runner.time.sleep

    try:
        runner.tap = lambda _args, x, y: taps.append((x, y))
        runner.time.sleep = lambda seconds: sleeps.append(seconds)

        runner.restart_battle(args)
        if taps != [runner.TAP_PAUSE, runner.TAP_RESTART, runner.TAP_START]:
            raise AssertionError(f"restart battle taps {taps}")
        if sleeps != [0.3, 0.3, 0.3]:
            raise AssertionError(f"restart battle sleeps {sleeps}")

        taps.clear()
        sleeps.clear()
        runner.restart_from_menu(args)
        if taps != [runner.TAP_RESTART, runner.TAP_START]:
            raise AssertionError(f"restart from menu taps {taps}")
        if sleeps != [0.3, 0.3]:
            raise AssertionError(f"restart from menu sleeps {sleeps}")
        if runner.post_restart_settle_delay(args) != 1.2:
            raise AssertionError("post-restart settle delay should not shorten to sample delay")
        if runner.prep_start_settle_delay(args) != 3.0:
            raise AssertionError("prep start should wait at least 3 seconds for battle transition")
        args.after_start_delay = 4.0
        if runner.prep_start_settle_delay(args) != 4.0:
            raise AssertionError("prep start should honor a longer configured after-start delay")
    finally:
        runner.tap = original_tap
        runner.time.sleep = original_sleep

    print("PASS restart click timing uses configured 0.3s delays")


def run_configurable_level_gates_case() -> None:
    runner = load_runner()
    ctx = runner.RuleContext(level_gates=[
        {"round": 2, "min_lv": 40},
        {"round": 7, "min_lv": 47},
    ])

    round1_decision = runner.evaluate_rule(
        ctx,
        sample=1,
        scene="battle",
        raw_lv=39,
        round_number=1,
        treant_alive=True,
        icegirl_alive=True,
    )
    if round1_decision["action"] != "continue":
        raise AssertionError(f"round 1 should not apply round 2 gate, got {round1_decision}")

    round2_decision = runner.evaluate_rule(
        ctx,
        sample=2,
        scene="battle",
        raw_lv=39,
        round_number=2,
        treant_alive=True,
        icegirl_alive=True,
    )
    if round2_decision["action"] != "restart" or round2_decision["reason"] != "LV below 40 by round 2":
        raise AssertionError(f"custom round 2 gate should restart at LV39, got {round2_decision}")

    ctx = runner.RuleContext(level_gates=[
        {"round": 2, "min_lv": 40},
        {"round": 7, "min_lv": 47},
    ])
    round7_decision = runner.evaluate_rule(
        ctx,
        sample=1,
        scene="battle",
        raw_lv=46,
        round_number=7,
        treant_alive=True,
        icegirl_alive=True,
    )
    if round7_decision["action"] != "restart" or round7_decision["reason"] != "LV below 47 by round 7":
        raise AssertionError(f"custom round 7 gate should restart at LV46, got {round7_decision}")

    ctx = runner.RuleContext(level_gates=[
        {"round": 7, "min_lv": 48},
    ])
    round7_lv49_decision = runner.evaluate_rule(
        ctx,
        sample=1,
        scene="battle",
        raw_lv=49,
        round_number=7,
        treant_alive=True,
        icegirl_alive=True,
    )
    if round7_lv49_decision["action"] != "continue":
        raise AssertionError(
            f"round 7 LV49 should pass configured LV48 gate, got {round7_lv49_decision}"
        )

    print("PASS configurable LV gates override built-in level thresholds")


def run_rules_config_file_case() -> None:
    runner = load_runner()
    with tempfile.TemporaryDirectory() as temp_dir:
        rules_path = Path(temp_dir) / "rules.json"
        rules_path.write_text(
            '{"level_gates":[{"round":3,"min_lv":41},{"round":8,"min_lv":52}],"treant_revive_lv":52,"idina_death_lv":58}',
            encoding="utf-8",
        )
        settings_gates, treant_revive_lv, idina_death_lv = runner.load_rule_settings(rules_path)
        gates = runner.load_level_gates(rules_path)

    if settings_gates != ((3, 41), (8, 52)):
        raise AssertionError(f"rules settings should load sorted gates, got {settings_gates}")
    if treant_revive_lv != 52:
        raise AssertionError(f"rules settings should load custom treant revive LV52, got {treant_revive_lv}")
    if idina_death_lv != 58:
        raise AssertionError(f"rules settings should load custom Idina death LV58, got {idina_death_lv}")
    if gates != ((3, 41), (8, 52)):
        raise AssertionError(f"rules config should load sorted gates, got {gates}")

    ctx = runner.RuleContext(
        level_gates=gates,
        treant_revive_lv=treant_revive_lv,
        idina_death_lv=idina_death_lv,
    )
    decision = runner.evaluate_rule(
        ctx,
        sample=1,
        scene="battle",
        raw_lv=51,
        round_number=8,
        treant_alive=True,
        icegirl_alive=True,
    )
    if decision["action"] != "restart" or decision["reason"] != "LV below 52 by round 8":
        raise AssertionError(f"rules config gate should drive restart reason, got {decision}")

    print("PASS rules config file supplies configurable LV gates")


def run_configurable_treant_revive_lv_case() -> None:
    runner = load_runner()
    ctx = runner.RuleContext(treant_revive_lv=52)
    before_threshold = runner.evaluate_rule(
        ctx,
        sample=1,
        scene="battle",
        raw_lv=51,
        round_number=9,
        treant_alive=False,
        icegirl_alive=True,
    )
    if (
        before_threshold["action"] != "restart"
        or before_threshold["reason"] != "treant dead before LV52"
    ):
        raise AssertionError(f"custom treant threshold should restart below LV52, got {before_threshold}")

    ctx = runner.RuleContext(treant_revive_lv=52)
    at_threshold = runner.evaluate_rule(
        ctx,
        sample=1,
        scene="battle",
        raw_lv=52,
        round_number=9,
        treant_alive=False,
        icegirl_alive=True,
    )
    if (
        at_threshold["action"] != "wait_next_sample"
        or at_threshold["reason"] != "treant dead after LV52; checking next round for revive"
    ):
        raise AssertionError(f"custom treant threshold should wait for revive at LV52, got {at_threshold}")

    ctx = runner.RuleContext(treant_revive_lv=52)
    menu_action, menu_reason = runner.evaluate_menu(ctx, 51)
    if (menu_action, menu_reason) != ("menu_restart", "pause/menu before LV52; restarting"):
        raise AssertionError(f"custom treant threshold should restart menu below LV52, got {(menu_action, menu_reason)}")
    menu_action, menu_reason = runner.evaluate_menu(ctx, 52)
    if (menu_action, menu_reason) != ("menu_wait_victory", "pause/menu at or after LV52; waiting for victory screen"):
        raise AssertionError(f"custom treant threshold should wait for victory at LV52, got {(menu_action, menu_reason)}")

    weak_live_metrics = {
        "alive_guess": True,
        "hp_color_ratio": 0.2386,
        "hp_bar_score": 0.1096,
        "core_hp_bar_score": 0.0,
        "green_ratio": 0.1518,
        "skill_green_ratio": 0.2054,
    }
    if runner.effective_treant_alive(weak_live_metrics, 51, 9, 8, treant_revive_lv=52):
        raise AssertionError("custom LV52 threshold should still apply strict pre-threshold treant check at LV51")
    if not runner.effective_treant_alive(weak_live_metrics, 52, 9, 8, treant_revive_lv=52):
        raise AssertionError("custom LV52 threshold should stop strict pre-threshold treant check at LV52")

    print("PASS configurable treant revive LV threshold")


def run_configurable_idina_death_lv_case() -> None:
    runner = load_runner()
    ctx = runner.RuleContext(idina_death_lv=58)
    before_threshold = runner.evaluate_rule(
        ctx,
        sample=1,
        scene="battle",
        raw_lv=57,
        round_number=10,
        treant_alive=True,
        icegirl_alive=False,
    )
    if (
        before_threshold["action"] != "restart"
        or before_threshold["reason"] != "Idina dead before LV58"
    ):
        raise AssertionError(f"custom Idina threshold should restart below LV58, got {before_threshold}")

    ctx = runner.RuleContext(idina_death_lv=58)
    at_threshold = runner.evaluate_rule(
        ctx,
        sample=1,
        scene="battle",
        raw_lv=58,
        round_number=10,
        treant_alive=True,
        icegirl_alive=False,
    )
    if at_threshold["action"] != "continue":
        raise AssertionError(f"custom Idina threshold should stop restart at LV58, got {at_threshold}")

    ctx = runner.RuleContext(treant_revive_lv=62, idina_death_lv=58)
    pre_abala_threshold = runner.evaluate_rule(
        ctx,
        sample=1,
        scene="battle",
        raw_lv=58,
        round_number=10,
        treant_alive=True,
        icegirl_alive=False,
    )
    if pre_abala_threshold["action"] != "continue":
        raise AssertionError(
            f"custom Idina threshold should apply before the Abala revive threshold, got {pre_abala_threshold}"
        )

    print("PASS configurable Idina death LV threshold")


def run_formation_role_mapping_case() -> None:
    runner = load_runner()
    formation = runner.normalize_formation(
        {
            "roles": {
                "A": "lower_left",
                "B": "center",
                "C": "left",
                "D": "right",
                "E": "bottom",
            }
        }
    )
    characters = {
        "slots": {
            "left": {
                "alive_guess": False,
                "hp_bar_score": 0.0,
                "hp_color_ratio": 0.01,
                "pale_ratio": 0.01,
                "skill_blue_ratio": 0.0,
            },
            "bottom": {
                "alive_guess": True,
                "hp_bar_score": 0.02,
                "core_hp_bar_score": 0.02,
                "green_ratio": 0.1,
                "skill_green_ratio": 0.0,
                "body_score": 0.2,
                "hp_horizontal_score": 0.4,
                "hp_horizontal_rows": 5,
                "hp_color_ratio": 0.1,
            },
            "right": {"alive_guess": True, "hp_alive_guess": True, "hp_horizontal_score": 0.5, "hp_color_ratio": 0.2, "body_score": 0.2},
            "center": {"alive_guess": True, "hp_alive_guess": True, "hp_horizontal_score": 0.5, "hp_color_ratio": 0.2, "body_score": 0.2},
            "lower_left": {"alive_guess": True, "hp_alive_guess": True, "hp_horizontal_score": 0.5, "hp_color_ratio": 0.2, "body_score": 0.2},
        }
    }

    icegirl_metrics = runner.character_metrics_for_role(characters, formation, "C")
    treant_metrics = runner.character_metrics_for_role(characters, formation, "E")
    decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=54,
        round_number=8,
        treant_alive=runner.effective_treant_alive(treant_metrics, 54, 8, None),
        icegirl_alive=runner.effective_icegirl_alive(icegirl_metrics, 8, 54),
        other_characters_alive=runner.effective_other_allies_alive(characters, 8, formation),
        critical_other_ally_dead=runner.critical_other_ally_dead_through_round10(characters, 8, formation),
    )
    if decision["action"] != "restart" or decision["reason"] != "Idina dead before LV60":
        raise AssertionError(f"formation-mapped C death should restart, got {decision}")

    print("PASS formation maps C/E role checks to configured slots")


def run_formation_abd_mapping_case() -> None:
    runner = load_runner()
    formation = runner.normalize_formation(
        {
            "roles": {
                "A": "right",
                "B": "center",
                "C": "left",
                "D": "lower_left",
                "E": "bottom",
            }
        }
    )
    alive_other = {
        "alive_guess": True,
        "hp_alive_guess": True,
        "hp_horizontal_score": 0.5,
        "hp_color_ratio": 0.2,
        "body_score": 0.2,
        "body_bright_ratio": 0.3,
        "body_edge_ratio": 0.2,
        "body_contrast": 0.2,
    }
    characters = {
        "slots": {
            "right": {
                "alive_guess": False,
                "hp_alive_guess": False,
                "hp_horizontal_score": 0.0,
                "hp_color_ratio": 0.0,
                "body_score": 0.01,
                "body_bright_ratio": 0.01,
                "body_edge_ratio": 0.01,
                "body_contrast": 0.01,
            },
            "center": dict(alive_other),
            "lower_left": dict(alive_other),
            "left": {
                "alive_guess": True,
                "hp_bar_score": 0.02,
                "hp_color_ratio": 0.1,
                "pale_ratio": 0.2,
                "skill_blue_ratio": 0.1,
            },
            "bottom": {
                "alive_guess": True,
                "hp_bar_score": 0.02,
                "core_hp_bar_score": 0.02,
                "green_ratio": 0.2,
                "skill_green_ratio": 0.0,
                "body_score": 0.2,
                "hp_horizontal_score": 0.4,
                "hp_horizontal_rows": 5,
                "hp_color_ratio": 0.1,
            },
        }
    }

    if runner.effective_other_allies_alive(characters, 9, formation):
        raise AssertionError("formation-mapped A at right should be treated as dead")
    if not runner.critical_other_ally_dead_through_round10(characters, 9, formation):
        raise AssertionError("formation-mapped A death should be critical through round 10")

    decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=49,
        round_number=9,
        treant_alive=True,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(characters, 9, formation),
        critical_other_ally_dead=runner.critical_other_ally_dead_through_round10(characters, 9, formation),
    )
    if decision["action"] != "restart" or decision["reason"] != "other ally dead while under LV55":
        raise AssertionError(f"formation-mapped A/B/D death should restart, got {decision}")

    print("PASS formation maps A/B/D critical death checks to configured slots")


def run_formation_config_file_case() -> None:
    runner = load_runner()
    with tempfile.TemporaryDirectory() as temp_dir:
        formation_path = Path(temp_dir) / "formation.json"
        formation_path.write_text(
            '{"roles":{"A":"right","B":"center","C":"left","D":"lower_left","E":"bottom"}}',
            encoding="utf-8",
        )
        formation = runner.load_formation(formation_path)

    if formation["C"] != "left" or formation["A"] != "right" or formation["E"] != "bottom":
        raise AssertionError(f"formation config should map roles to slots, got {formation}")

    print("PASS formation config file supplies role-to-slot mapping")


def run_default_formation_uses_current_grid_case() -> None:
    runner = load_runner()
    formation = runner.normalize_formation()
    expected = {
        "A": "grid5",
        "B": "center",
        "C": "right",
        "D": "left",
        "E": "bottom",
    }
    if formation != expected:
        raise AssertionError(f"default formation should use current 12357 grid slots, got {formation}")

    print("PASS default formation uses current 12357 grid slots")


def run_formation_grid_alias_case() -> None:
    runner = load_runner()
    formation = runner.normalize_formation(
        {
            "roles": {
                "A": "grid4",
                "B": "2",
                "C": "grid3",
                "D": "1",
                "E": "grid7",
            }
        }
    )

    expected = {
        "A": "lower_left",
        "B": "center",
        "C": "right",
        "D": "left",
        "E": "bottom",
    }
    if formation != expected:
        raise AssertionError(f"grid aliases should map to hex order {expected}, got {formation}")

    extended = runner.normalize_formation(
        {
            "roles": {
                "A": "grid6",
                "B": "grid5",
                "C": "grid8",
                "D": "grid1",
                "E": "grid7",
            }
        }
    )
    expected_extended = {
        "A": "grid6",
        "B": "grid5",
        "C": "grid8",
        "D": "left",
        "E": "bottom",
    }
    if extended != expected_extended:
        raise AssertionError(
            f"extended grid aliases should include non-pet slots 5/6/8, got {extended}"
        )

    print("PASS formation grid aliases map hex order to role slots")


def run_round_ocr_1_to_15_case() -> None:
    round_reader = load_round_reader()
    root = Path(__file__).resolve().parents[1]
    for expected_round in range(1, 16):
        image = root / "work" / "mumu_vision_probe" / f"round{expected_round}_roi.png"
        result = round_reader.read_round(root, image)
        if result["round"] != expected_round:
            raise AssertionError(
                f"round{expected_round} ROI should read as {expected_round}, got {result}"
            )

    print("PASS round OCR templates read 1 through 15")


def run_late_round_icegirl_no_hp_override_case() -> None:
    runner = load_runner()
    dead_metrics = {
        "alive_guess": True,
        "hp_bar_score": 0.0,
        "hp_color_ratio": 0.0295,
        "pale_ratio": 0.1307,
        "skill_blue_ratio": 0.02,
    }
    alive_without_bar_early_metrics = {
        "alive_guess": True,
        "hp_bar_score": 0.0,
        "hp_color_ratio": 0.0677,
        "pale_ratio": 0.0535,
        "skill_blue_ratio": 0.02,
    }
    alive_high_hp_early_metrics = {
        "alive_guess": False,
        "hp_bar_score": 0.0,
        "hp_color_ratio": 0.2683,
        "pale_ratio": 0.0335,
        "skill_blue_ratio": 0.02,
    }
    alive_skill_metrics = {
        "alive_guess": True,
        "hp_bar_score": 0.0,
        "hp_color_ratio": 0.022,
        "pale_ratio": 0.181,
        "skill_blue_ratio": 0.277,
    }
    sample2009_skill_metrics = {
        "alive_guess": True,
        "hp_bar_score": 0.0,
        "hp_color_ratio": 0.0233,
        "pale_ratio": 0.1749,
        "skill_blue_ratio": 0.1182,
    }

    if runner.effective_icegirl_alive(dead_metrics, 9):
        raise AssertionError("late-round icegirl with no HP evidence should be treated as dead")
    if not runner.effective_icegirl_alive(dead_metrics, 7):
        raise AssertionError("before round 8, pale/body evidence should still be accepted")
    if runner.effective_icegirl_alive(dead_metrics, 7, 59):
        raise AssertionError("LV59 icegirl with no HP or skill evidence should be treated as dead")
    if not runner.effective_icegirl_alive(alive_without_bar_early_metrics, 1):
        raise AssertionError("early-round icegirl alive fixture should remain alive")
    if not runner.effective_icegirl_alive(alive_high_hp_early_metrics, 2):
        raise AssertionError("early-round icegirl with strong HP color should remain alive")
    if not runner.effective_icegirl_alive(alive_skill_metrics, 10):
        raise AssertionError("icegirl active skill overlay should remain alive even when HP is obscured")
    if not runner.effective_icegirl_alive(alive_skill_metrics, 7, 59):
        raise AssertionError("LV59 icegirl active skill overlay should remain alive even when HP is obscured")
    for round_number in (7, 9, 10):
        if not runner.effective_icegirl_alive(sample2009_skill_metrics, round_number, 52):
            raise AssertionError(
                f"sample2009 icegirl visible skill/body evidence at round {round_number} should remain alive"
            )

    early_decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=37,
        round_number=2,
        treant_alive=True,
        icegirl_alive=runner.effective_icegirl_alive(alive_high_hp_early_metrics, 2),
        other_characters_alive=True,
    )
    if early_decision["action"] != "continue":
        raise AssertionError(f"early-round icegirl with strong HP color should continue, got {early_decision}")

    decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=49,
        round_number=9,
        treant_alive=True,
        icegirl_alive=runner.effective_icegirl_alive(dead_metrics, 9),
        other_characters_alive=True,
    )
    if decision["action"] != "restart" or "Idina dead" not in decision["reason"]:
        raise AssertionError(f"late-round icegirl no-HP state should restart, got {decision}")

    skill_decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=55,
        round_number=10,
        treant_alive=True,
        icegirl_alive=runner.effective_icegirl_alive(alive_skill_metrics, 10),
        other_characters_alive=True,
    )
    if skill_decision["action"] != "continue":
        raise AssertionError(f"icegirl skill overlay should continue, got {skill_decision}")

    for round_number in (7, 9, 10):
        sample2009_decision = runner.evaluate_rule(
            runner.RuleContext(),
            sample=1,
            scene="battle",
            raw_lv=54,
            round_number=round_number,
            treant_alive=True,
            icegirl_alive=runner.effective_icegirl_alive(
                sample2009_skill_metrics, round_number, 54
            ),
            other_characters_alive=True,
        )
        if sample2009_decision["action"] != "continue":
            raise AssertionError(
                f"sample2009 icegirl visible skill/body state at round {round_number} should continue, "
                f"got {sample2009_decision}"
            )

    print("PASS late-round icegirl no-HP evidence overrides pale false alive")


def run_pre_round10_center_body_override_case() -> None:
    runner = load_runner()
    dead_center_characters = {
        "other_left": {"alive_guess": True, "body_score": 0.1931},
        "other_center": {
            "alive_guess": True,
            "hp_alive_guess": False,
            "hp_horizontal_score": 0.0,
            "hp_horizontal_rows": 0,
            "hp_color_ratio": 0.0,
            "body_alive_guess": True,
            "body_score": 0.1681,
            "body_bright_ratio": 0.1731,
            "body_edge_ratio": 0.1647,
            "body_contrast": 0.1698,
        },
        "other_allies": {
            "alive_guess": True,
            "slots_alive": {"left": True, "center": True},
        },
    }
    alive_center_characters = {
        "other_left": {"alive_guess": True, "body_score": 0.1931},
        "other_center": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.6483,
            "hp_horizontal_rows": 33,
            "hp_color_ratio": 0.3901,
            "body_alive_guess": True,
            "body_score": 0.2397,
            "body_bright_ratio": 0.4571,
            "body_edge_ratio": 0.175,
            "body_contrast": 0.1986,
        },
        "other_allies": {
            "alive_guess": True,
            "slots_alive": {"left": True, "center": True},
        },
    }

    if runner.effective_other_allies_alive(dead_center_characters, 8):
        raise AssertionError("pre-round10 center ally with weak body evidence should be treated as dead")
    if not runner.critical_other_ally_dead_through_round10(dead_center_characters, 8):
        raise AssertionError("pre-round10 weak center ally should be critical")
    if not runner.critical_other_ally_dead_through_round10(dead_center_characters, 10):
        raise AssertionError("weak center ally should still be critical at round 10")
    if not runner.effective_other_allies_alive(alive_center_characters, 8):
        raise AssertionError("pre-round10 center ally with strong body evidence should remain alive")

    decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=52,
        round_number=8,
        treant_alive=True,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(dead_center_characters, 8),
        critical_other_ally_dead=runner.critical_other_ally_dead_through_round10(dead_center_characters, 8),
    )
    if decision["action"] != "restart" or "other ally dead" not in decision["reason"]:
        raise AssertionError(f"pre-round10 center dead state should restart, got {decision}")

    print("PASS pre-round10 center weak-body evidence overrides HP-line false alive")


def run_round1_center_body_warmup_case() -> None:
    runner = load_runner()
    round1_characters = {
        "other_left": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.5419,
            "hp_horizontal_rows": 26,
            "hp_color_ratio": 0.234,
            "body_alive_guess": True,
            "body_score": 0.1891,
        },
        "other_lower_left": {
            "alive_guess": True,
            "hp_alive_guess": False,
            "body_alive_guess": True,
            "body_score": 0.1504,
        },
        "other_center": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.5655,
            "hp_horizontal_rows": 38,
            "hp_color_ratio": 0.274,
            "body_alive_guess": True,
            "body_score": 0.1746,
            "body_bright_ratio": 0.1568,
            "body_edge_ratio": 0.1813,
            "body_contrast": 0.1762,
        },
        "other_allies": {
            "alive_guess": True,
            "slots_alive": {"left": True, "lower_left": True, "center": True},
        },
    }

    if not runner.effective_other_allies_alive(round1_characters, 1):
        raise AssertionError("round 1 center warmup frame with live HP and slots should remain alive")
    if runner.critical_other_ally_dead_through_round10(round1_characters, 1):
        raise AssertionError("round 1 center warmup frame should not be critical")

    decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=34,
        round_number=1,
        treant_alive=True,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(round1_characters, 1),
        critical_other_ally_dead=runner.critical_other_ally_dead_through_round10(round1_characters, 1),
    )
    if decision["action"] != "continue":
        raise AssertionError(f"round 1 center warmup frame should continue, got {decision}")

    print("PASS round 1 center body warmup does not trigger other-ally restart")


def run_center_strong_hp_borderline_body_case() -> None:
    runner = load_runner()
    characters = {
        "other_left": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.529,
            "body_score": 0.1706,
        },
        "other_lower_left": {
            "alive_guess": True,
            "body_alive_guess": True,
            "body_score": 0.1501,
        },
        "other_center": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.5655,
            "hp_horizontal_rows": 38,
            "hp_color_ratio": 0.274,
            "body_alive_guess": True,
            "body_score": 0.1764,
        },
        "other_allies": {
            "alive_guess": True,
            "slots_alive": {"left": True, "lower_left": True, "center": True},
        },
    }
    transient_weak_body_characters = {
        "other_left": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.529,
            "body_score": 0.2164,
        },
        "other_lower_left": {
            "alive_guess": True,
            "body_alive_guess": True,
            "body_score": 0.1645,
            "body_bright_ratio": 0.1999,
            "body_edge_ratio": 0.1331,
            "body_contrast": 0.1847,
        },
        "other_center": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.5724,
            "hp_horizontal_rows": 34,
            "hp_color_ratio": 0.2815,
            "body_alive_guess": True,
            "body_score": 0.151,
            "body_bright_ratio": 0.1368,
            "body_edge_ratio": 0.1637,
            "body_contrast": 0.1429,
        },
        "other_allies": {
            "alive_guess": True,
            "slots_alive": {"left": True, "lower_left": True, "center": True},
        },
    }
    skill_overlay_center_characters = {
        "other_left": {
            "alive_guess": True,
            "hp_alive_guess": False,
            "hp_horizontal_score": 0.0,
            "hp_horizontal_rows": 0,
            "hp_color_ratio": 0.0247,
            "body_alive_guess": True,
            "body_score": 0.2725,
        },
        "other_lower_left": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.24,
            "hp_horizontal_rows": 18,
            "hp_color_ratio": 0.21,
            "body_alive_guess": True,
            "body_score": 0.236,
        },
        "other_center": {
            "alive_guess": True,
            "hp_alive_guess": False,
            "hp_horizontal_score": 0.1517,
            "hp_horizontal_rows": 13,
            "hp_color_ratio": 0.0956,
            "body_alive_guess": True,
            "body_score": 0.1466,
        },
        "other_allies": {
            "alive_guess": True,
            "slots_alive": {"left": True, "lower_left": True, "center": True},
        },
    }
    lower_left_dead_skill_overlay_characters = {
        **skill_overlay_center_characters,
        "other_lower_left": {
            "alive_guess": True,
            "hp_alive_guess": False,
            "hp_horizontal_score": 0.0,
            "hp_horizontal_rows": 0,
            "hp_color_ratio": 0.0,
            "body_alive_guess": True,
            "body_score": 0.236,
        },
    }
    sample449_center_cutin_characters = {
        "other_left": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.5655,
            "hp_horizontal_rows": 22,
            "hp_color_ratio": 0.298,
            "body_alive_guess": True,
            "body_score": 0.1829,
            "body_bright_ratio": 0.2365,
            "body_edge_ratio": 0.1556,
            "body_contrast": 0.1872,
        },
        "other_lower_left": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.46,
            "hp_horizontal_rows": 31,
            "hp_color_ratio": 0.107,
            "body_alive_guess": True,
            "body_score": 0.1863,
            "body_bright_ratio": 0.2636,
            "body_edge_ratio": 0.1816,
            "body_contrast": 0.1482,
        },
        "other_center": {
            "alive_guess": False,
            "hp_alive_guess": False,
            "hp_horizontal_score": 0.0,
            "hp_horizontal_rows": 0,
            "hp_color_ratio": 0.0292,
            "body_alive_guess": False,
            "body_score": 0.1387,
            "body_bright_ratio": 0.1679,
            "body_edge_ratio": 0.1417,
            "body_contrast": 0.1181,
        },
        "other_allies": {
            "alive_guess": False,
            "slots_alive": {"left": True, "lower_left": True, "center": False},
        },
    }
    sample521_lower_left_near_hp_characters = {
        "other_left": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.6,
            "hp_horizontal_rows": 65,
            "hp_color_ratio": 0.5621,
            "body_alive_guess": True,
            "body_score": 0.2367,
        },
        "other_lower_left": {
            "alive_guess": True,
            "hp_alive_guess": False,
            "hp_horizontal_score": 0.1771,
            "hp_horizontal_rows": 15,
            "hp_color_ratio": 0.1373,
            "body_alive_guess": True,
            "body_score": 0.1991,
        },
        "other_center": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.3138,
            "hp_horizontal_rows": 22,
            "hp_color_ratio": 0.326,
            "body_alive_guess": True,
            "body_score": 0.21,
        },
        "other_allies": {
            "alive_guess": True,
            "slots_alive": {"left": True, "lower_left": True, "center": True},
        },
    }
    sample1786_lower_left_cutin_characters = {
        "other_left": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.6172,
            "hp_horizontal_rows": 33,
            "hp_color_ratio": 0.3158,
            "body_alive_guess": True,
            "body_score": 0.1722,
            "body_bright_ratio": 0.1944,
            "body_edge_ratio": 0.1599,
            "body_contrast": 0.1753,
        },
        "other_lower_left": {
            "alive_guess": True,
            "hp_alive_guess": False,
            "hp_horizontal_score": 0.0,
            "hp_horizontal_rows": 1,
            "hp_color_ratio": 0.005,
            "body_alive_guess": True,
            "body_score": 0.2513,
            "body_bright_ratio": 0.5465,
            "body_edge_ratio": 0.1813,
            "body_contrast": 0.1725,
        },
        "other_center": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.331,
            "hp_horizontal_rows": 16,
            "hp_color_ratio": 0.0588,
            "body_alive_guess": True,
            "body_score": 0.2288,
            "body_bright_ratio": 0.4314,
            "body_edge_ratio": 0.1757,
            "body_contrast": 0.1814,
        },
        "other_allies": {
            "alive_guess": True,
            "slots_alive": {"left": True, "lower_left": True, "center": True},
        },
    }
    sample870_lower_left_heal_overlay_characters = {
        "other_left": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.5448,
            "hp_horizontal_rows": 72,
            "hp_color_ratio": 0.5402,
            "body_alive_guess": True,
            "body_score": 0.2253,
            "body_bright_ratio": 0.3697,
            "body_edge_ratio": 0.1727,
            "body_contrast": 0.2103,
        },
        "other_lower_left": {
            "alive_guess": True,
            "hp_alive_guess": False,
            "hp_horizontal_score": 0.1514,
            "hp_horizontal_rows": 12,
            "hp_color_ratio": 0.142,
            "body_alive_guess": True,
            "body_score": 0.1988,
            "body_bright_ratio": 0.2641,
            "body_edge_ratio": 0.158,
            "body_contrast": 0.2141,
        },
        "other_center": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.2414,
            "hp_horizontal_rows": 21,
            "hp_color_ratio": 0.3314,
            "body_alive_guess": True,
            "body_score": 0.2079,
            "body_bright_ratio": 0.2956,
            "body_edge_ratio": 0.1885,
            "body_contrast": 0.1828,
        },
        "other_allies": {
            "alive_guess": True,
            "slots_alive": {"left": True, "lower_left": True, "center": True},
        },
    }

    if not runner.effective_other_allies_alive(characters, 2):
        raise AssertionError("strong center HP with borderline body score should remain alive")
    if runner.critical_other_ally_dead_through_round10(characters, 2):
        raise AssertionError("strong center HP should not trigger A/B/D restart")
    if not runner.effective_other_allies_alive(transient_weak_body_characters, 3):
        raise AssertionError("strong center HP should survive one transient weak body frame")
    if runner.critical_other_ally_dead_through_round10(transient_weak_body_characters, 3):
        raise AssertionError("transient weak body frame with strong HP should not trigger A/B/D restart")
    if not runner.effective_other_allies_alive(skill_overlay_center_characters, 10):
        raise AssertionError("center with weak HP/body evidence during skill overlay should remain alive")
    if runner.critical_other_ally_dead_through_round10(skill_overlay_center_characters, 10):
        raise AssertionError("skill overlay center weak HP/body evidence should not trigger A/B/D restart")
    if runner.effective_other_allies_alive(lower_left_dead_skill_overlay_characters, 10):
        raise AssertionError("lower-left with no HP at round 10 should be treated as dead")
    if not runner.critical_other_ally_dead_through_round10(lower_left_dead_skill_overlay_characters, 10):
        raise AssertionError("lower-left with no HP at round 10 should trigger A/B/D restart")
    if not runner.effective_other_allies_alive(sample449_center_cutin_characters, 5):
        raise AssertionError("sample449 center cut-in overlay should not be treated as B dead")
    if runner.critical_other_ally_dead_through_round10(sample449_center_cutin_characters, 5):
        raise AssertionError("sample449 center cut-in overlay should not trigger A/B/D restart")
    if not runner.effective_other_allies_alive(sample521_lower_left_near_hp_characters, 2):
        raise AssertionError("sample521 lower-left near HP plus body evidence should remain alive")
    if runner.critical_other_ally_dead_through_round10(sample521_lower_left_near_hp_characters, 2):
        raise AssertionError("sample521 lower-left near HP plus body evidence should not trigger A/B/D restart")
    if not runner.effective_other_allies_alive(sample1786_lower_left_cutin_characters, 2):
        raise AssertionError("sample1786 lower-left cut-in overlay should not be treated as A dead")
    if runner.critical_other_ally_dead_through_round10(sample1786_lower_left_cutin_characters, 2):
        raise AssertionError("sample1786 lower-left cut-in overlay should not trigger A/B/D restart")
    if not runner.effective_other_allies_alive(sample870_lower_left_heal_overlay_characters, 2):
        raise AssertionError("sample870 lower-left heal overlay should not be treated as A dead")
    if runner.critical_other_ally_dead_through_round10(sample870_lower_left_heal_overlay_characters, 2):
        raise AssertionError("sample870 lower-left heal overlay should not trigger A/B/D restart")

    decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=37,
        round_number=2,
        treant_alive=True,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(characters, 2),
        critical_other_ally_dead=runner.critical_other_ally_dead_through_round10(characters, 2),
    )
    if decision["action"] != "continue":
        raise AssertionError(f"strong center HP false A/B/D death should continue, got {decision}")

    transient_decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=39,
        round_number=3,
        treant_alive=True,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(transient_weak_body_characters, 3),
        critical_other_ally_dead=runner.critical_other_ally_dead_through_round10(
            transient_weak_body_characters, 3
        ),
    )
    if transient_decision["action"] != "continue":
        raise AssertionError(f"transient weak center body with strong HP should continue, got {transient_decision}")

    overlay_decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=54,
        round_number=10,
        treant_alive=True,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(
            skill_overlay_center_characters, 10
        ),
        critical_other_ally_dead=runner.critical_other_ally_dead_through_round10(
            skill_overlay_center_characters, 10
        ),
    )
    if overlay_decision["action"] != "continue":
        raise AssertionError(f"skill overlay center weak HP/body evidence should continue, got {overlay_decision}")

    lower_left_dead_decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=53,
        round_number=10,
        treant_alive=True,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(
            lower_left_dead_skill_overlay_characters, 10
        ),
        critical_other_ally_dead=runner.critical_other_ally_dead_through_round10(
            lower_left_dead_skill_overlay_characters, 10
        ),
    )
    if lower_left_dead_decision["action"] != "restart":
        raise AssertionError(f"lower-left no HP at round 10 should restart, got {lower_left_dead_decision}")

    sample449_decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=49,
        round_number=5,
        treant_alive=True,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(
            sample449_center_cutin_characters, 5
        ),
        critical_other_ally_dead=runner.critical_other_ally_dead_through_round10(
            sample449_center_cutin_characters, 5
        ),
    )
    if sample449_decision["action"] != "continue":
        raise AssertionError(f"sample449 center cut-in should continue, got {sample449_decision}")

    sample521_decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=38,
        round_number=2,
        treant_alive=True,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(
            sample521_lower_left_near_hp_characters, 2
        ),
        critical_other_ally_dead=runner.critical_other_ally_dead_through_round10(
            sample521_lower_left_near_hp_characters, 2
        ),
    )
    if sample521_decision["action"] != "continue":
        raise AssertionError(f"sample521 lower-left near HP should continue, got {sample521_decision}")

    sample1786_decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=40,
        round_number=2,
        treant_alive=True,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(
            sample1786_lower_left_cutin_characters, 2
        ),
        critical_other_ally_dead=runner.critical_other_ally_dead_through_round10(
            sample1786_lower_left_cutin_characters, 2
        ),
    )
    if sample1786_decision["action"] != "continue":
        raise AssertionError(f"sample1786 lower-left cut-in should continue, got {sample1786_decision}")

    sample870_decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=38,
        round_number=2,
        treant_alive=True,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(
            sample870_lower_left_heal_overlay_characters, 2
        ),
        critical_other_ally_dead=runner.critical_other_ally_dead_through_round10(
            sample870_lower_left_heal_overlay_characters, 2
        ),
    )
    if sample870_decision["action"] != "continue":
        raise AssertionError(f"sample870 lower-left heal overlay should continue, got {sample870_decision}")

    print("PASS strong center HP prevents borderline center-body false A/B/D death")


def run_round_drop_infers_round7_level_gate_case() -> None:
    run_case(
        "round OCR drop after round 5 still enforces LV50 gate",
        [
            {"raw_lv": 46, "round_number": 5, "treant_alive": True, "icegirl_alive": True},
            {"raw_lv": 46, "round_number": 1, "treant_alive": True, "icegirl_alive": True},
            {"raw_lv": 46, "round_number": 1, "treant_alive": True, "icegirl_alive": True},
            {"raw_lv": 46, "round_number": 3, "treant_alive": True, "icegirl_alive": True},
        ],
        ["continue", "continue", "continue", "restart"],
    )


def run_effective_treant_alive_case() -> None:
    runner = load_runner()
    late_dead_metrics = {
        "alive_guess": True,
        "hp_color_ratio": 0.2386,
        "hp_bar_score": 0.1096,
        "core_hp_bar_score": 0.0,
        "green_ratio": 0.1518,
        "skill_green_ratio": 0.2054,
    }
    strong_hp_metrics = {
        "alive_guess": True,
        "hp_color_ratio": 0.35,
        "hp_bar_score": 0.0,
        "core_hp_bar_score": 0.0,
        "green_ratio": 0.08,
        "skill_green_ratio": 0.05,
    }
    core_hp_metrics = {
        "alive_guess": True,
        "hp_color_ratio": 0.20,
        "hp_bar_score": 0.0,
        "core_hp_bar_score": 0.02,
        "green_ratio": 0.08,
        "skill_green_ratio": 0.05,
    }
    skill_occluded_alive_metrics = {
        "alive_guess": True,
        "hp_color_ratio": 0.2655,
        "hp_bar_score": 0.0,
        "core_hp_bar_score": 0.0,
        "green_ratio": 0.2112,
        "skill_green_ratio": 0.3287,
    }
    late_live_round10_metrics = {
        "alive_guess": True,
        "hp_color_ratio": 0.2299,
        "hp_bar_score": 0.113,
        "core_hp_bar_score": 0.0,
        "green_ratio": 0.1314,
        "skill_green_ratio": 0.1816,
    }
    late_live_round9_metrics = {
        "alive_guess": True,
        "hp_color_ratio": 0.2081,
        "hp_bar_score": 0.1174,
        "core_hp_bar_score": 0.0,
        "green_ratio": 0.0299,
        "skill_green_ratio": 0.0451,
    }
    icewall_occluded_live_metrics = {
        "alive_guess": True,
        "hp_color_ratio": 0.2265,
        "hp_bar_score": 0.0751,
        "core_hp_bar_score": 0.0,
        "green_ratio": 0.2156,
        "skill_green_ratio": 0.2421,
    }
    visible_body_live_metrics = {
        "alive_guess": True,
        "hp_color_ratio": 0.1794,
        "hp_bar_score": 0.0,
        "core_hp_bar_score": 0.0,
        "green_ratio": 0.0771,
        "skill_green_ratio": 0.0497,
        "body_score": 0.1265,
    }
    shield_occluded_live_metrics = {
        "alive_guess": True,
        "hp_color_ratio": 0.0539,
        "hp_bar_score": 0.0,
        "hp_horizontal_score": 0.1576,
        "hp_horizontal_rows": 17,
        "core_hp_bar_score": 0.0,
        "green_ratio": 0.0374,
        "skill_green_ratio": 0.0249,
        "body_score": 0.1861,
        "body_bright_ratio": 0.2535,
    }
    bright_skill_hp_live_metrics = {
        "alive_guess": False,
        "hp_color_ratio": 0.8003,
        "hp_horizontal_score": 0.8222,
        "hp_horizontal_rows": 105,
        "hp_bar_score": 0.0,
        "core_hp_bar_score": 0.0,
        "green_ratio": 0.0025,
        "skill_green_ratio": 0.0044,
        "body_score": 0.2626,
    }
    current_formation_hp_band_live_metrics = {
        "alive_guess": True,
        "hp_color_ratio": 0.0952,
        "hp_horizontal_score": 0.2152,
        "hp_horizontal_rows": 14,
        "hp_bar_score": 0.0,
        "core_hp_bar_score": 0.0,
        "green_ratio": 0.0718,
        "skill_green_ratio": 0.1169,
        "body_score": 0.1364,
        "body_bright_ratio": 0.101,
    }
    current_formation_low_color_hp_band_live_metrics = {
        "alive_guess": True,
        "hp_color_ratio": 0.0392,
        "hp_horizontal_score": 0.1515,
        "hp_horizontal_rows": 14,
        "hp_bar_score": 0.0,
        "core_hp_bar_score": 0.0,
        "green_ratio": 0.0248,
        "skill_green_ratio": 0.0175,
        "body_score": 0.1362,
        "body_bright_ratio": 0.0885,
    }
    center_treant_overlay_metrics = {
        "alive_guess": True,
        "hp_alive_guess": True,
        "hp_color_ratio": 0.1458,
        "hp_horizontal_score": 0.4448,
        "hp_horizontal_rows": 22,
        "hp_bar_score": 0.1026,
        "core_hp_bar_score": 0.1026,
        "green_ratio": 0.1428,
        "skill_green_ratio": 0.1428,
        "body_score": 0.215,
        "body_bright_ratio": 0.255,
    }
    center_without_treant_metrics = {
        "alive_guess": True,
        "hp_alive_guess": True,
        "hp_color_ratio": 0.1414,
        "hp_horizontal_score": 0.1966,
        "hp_horizontal_rows": 12,
        "hp_bar_score": 0.0,
        "core_hp_bar_score": 0.0,
        "green_ratio": 0.0051,
        "skill_green_ratio": 0.0051,
        "body_score": 0.0713,
        "body_bright_ratio": 0.018,
    }

    if runner.effective_treant_alive(late_dead_metrics, 49, 8, 5):
        raise AssertionError("late pre-LV55 treant with weak core/HP evidence should be treated as dead")
    if not runner.effective_treant_alive(late_dead_metrics, 49, 1, 5):
        raise AssertionError("round OCR drop before strict round 8 should not make treant look dead")
    if not runner.effective_treant_alive(strong_hp_metrics, 49, 8, 5):
        raise AssertionError("late pre-LV55 treant with strong HP color should remain alive")
    if not runner.effective_treant_alive(core_hp_metrics, 49, 8, 5):
        raise AssertionError("late pre-LV55 treant with core HP evidence should remain alive")
    if not runner.effective_treant_alive(skill_occluded_alive_metrics, 53, 9, 7):
        raise AssertionError("late pre-LV55 treant with skill-occluded HP but visible body should remain alive")
    if not runner.effective_treant_alive(late_live_round10_metrics, 54, 10, 9):
        raise AssertionError("LV54 round10 visible live treant should not restart as dead")
    if not runner.effective_treant_alive(late_live_round9_metrics, 52, 9, 8):
        raise AssertionError("LV52 round9 visible live treant should not restart as dead")
    if not runner.effective_treant_alive(icewall_occluded_live_metrics, 54, 9, 8):
        raise AssertionError("LV54 round9 icewall-occluded live treant should not restart as dead")
    if not runner.effective_treant_alive(visible_body_live_metrics, 54, 11, 10):
        raise AssertionError("LV54 round11 visible live treant body should not restart as dead")
    if not runner.effective_treant_alive(shield_occluded_live_metrics, 53, 11, 10):
        raise AssertionError("LV53 round11 shield-occluded visible treant should remain alive")
    if not runner.effective_treant_alive(bright_skill_hp_live_metrics, 46, 5, 5):
        raise AssertionError("LV46 treant with visible horizontal HP during bright skill should remain alive")
    if not runner.effective_treant_alive(current_formation_hp_band_live_metrics, 53, 8, 8):
        raise AssertionError("current formation treant with visible HP band should remain alive before LV55")
    if not runner.effective_treant_alive(current_formation_low_color_hp_band_live_metrics, 47, 9, 8):
        raise AssertionError("current formation treant with low-color visible HP band should remain alive before LV55")
    if not runner.center_treant_overlay_alive(center_treant_overlay_metrics):
        raise AssertionError("center treant overlay should be recognized from green body plus HP evidence")
    if runner.center_treant_overlay_alive(center_without_treant_metrics):
        raise AssertionError("center slot without green treant evidence must not stand in for Abala")
    overlay_characters = {
        "slots": {
            "bottom": current_formation_low_color_hp_band_live_metrics,
            "center": center_treant_overlay_metrics,
        }
    }
    selected_treant_metrics = runner.treant_metrics_for_role(overlay_characters, {"E": "bottom"})
    if selected_treant_metrics is not center_treant_overlay_metrics:
        raise AssertionError("bottom Abala should use center overlay metrics when current formation is covered")
    dead_overlay_characters = {
        "slots": {
            "bottom": {"alive_guess": False},
            "center": center_without_treant_metrics,
        }
    }
    selected_dead_treant_metrics = runner.treant_metrics_for_role(dead_overlay_characters, {"E": "bottom"})
    if selected_dead_treant_metrics is not dead_overlay_characters["slots"]["bottom"]:
        raise AssertionError("center metrics without green treant evidence should not mask dead Abala")
    if not runner.effective_treant_alive(late_dead_metrics, 56, 8, 5):
        raise AssertionError("post-LV55 treant revive logic should still receive raw alive before revive handling")

    decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=53,
        round_number=9,
        treant_alive=runner.effective_treant_alive(skill_occluded_alive_metrics, 53, 9, 7),
        icegirl_alive=True,
        other_characters_alive=True,
    )
    if decision["action"] != "continue":
        raise AssertionError(f"skill-occluded live treant before LV55 should continue, got {decision}")

    print("PASS effective treant alive tightens late pre-LV55 weak HP evidence")


def run_pre_round10_abd_required_case() -> None:
    runner = load_runner()
    left_dead_characters = {
        "other_left": {"alive_guess": False, "body_score": 0.02},
        "other_lower_left": {"alive_guess": True, "body_score": 0.21},
        "other_center": {"alive_guess": True, "body_score": 0.24},
        "other_allies": {
            "alive_guess": True,
            "slots_alive": {"left": False, "lower_left": True, "center": True},
        },
    }
    lower_left_dead_characters = {
        "other_left": {"alive_guess": True, "body_score": 0.21},
        "other_lower_left": {"alive_guess": False, "body_score": 0.02},
        "other_center": {"alive_guess": True, "body_score": 0.24},
        "other_allies": {
            "alive_guess": True,
            "slots_alive": {"left": True, "lower_left": False, "center": True},
        },
    }
    center_dead_characters = {
        "other_left": {"alive_guess": True, "body_score": 0.21},
        "other_lower_left": {"alive_guess": True, "body_score": 0.21},
        "other_center": {"alive_guess": False, "body_score": 0.02},
        "other_allies": {
            "alive_guess": True,
            "slots_alive": {"left": True, "lower_left": True, "center": False},
        },
    }
    left_occluded_alive_characters = {
        "other_left": {
            "alive_guess": False,
            "hp_alive_guess": False,
            "hp_horizontal_score": 0.171,
            "hp_horizontal_rows": 8,
            "hp_color_ratio": 0.1325,
            "body_alive_guess": False,
            "body_score": 0.1375,
            "body_bright_ratio": 0.1412,
            "body_edge_ratio": 0.1276,
            "body_contrast": 0.148,
        },
        "other_lower_left": {"alive_guess": True, "body_score": 0.1533},
        "other_center": {"alive_guess": True, "hp_alive_guess": True, "hp_horizontal_score": 0.5793},
        "other_allies": {
            "alive_guess": False,
            "slots_alive": {"left": False, "lower_left": True, "center": True},
        },
    }
    left_dim_alive_characters = {
        "other_left": {
            "alive_guess": False,
            "hp_alive_guess": False,
            "hp_horizontal_score": 0.171,
            "hp_horizontal_rows": 8,
            "hp_color_ratio": 0.1554,
            "body_alive_guess": False,
            "body_score": 0.0934,
            "body_bright_ratio": 0.0823,
            "body_edge_ratio": 0.0827,
            "body_contrast": 0.1135,
        },
        "other_lower_left": {"alive_guess": True, "body_score": 0.1503},
        "other_center": {"alive_guess": True, "hp_alive_guess": True, "hp_horizontal_score": 0.5655},
        "other_allies": {
            "alive_guess": False,
            "slots_alive": {"left": False, "lower_left": True, "center": True},
        },
    }

    if runner.effective_other_allies_alive(left_dead_characters, 5):
        raise AssertionError("left ally dead through round 10 should be treated as dead")
    if runner.effective_other_allies_alive(lower_left_dead_characters, 5):
        raise AssertionError("lower-left ally dead through round 10 should be treated as dead")
    if runner.effective_other_allies_alive(center_dead_characters, 5):
        raise AssertionError("center ally dead through round 10 should be treated as dead")
    if not runner.effective_other_allies_alive(left_occluded_alive_characters, 6):
        raise AssertionError("left ally with weak but visible HP/body evidence should remain alive")
    if not runner.effective_other_allies_alive(left_dim_alive_characters, 7):
        raise AssertionError("left ally with dim visible HP/body evidence should remain alive")
    if not runner.critical_other_ally_dead_through_round10(center_dead_characters, 5):
        raise AssertionError("center ally should be critical before round 10")
    if not runner.critical_other_ally_dead_through_round10(center_dead_characters, 10):
        raise AssertionError("center ally should still be critical at round 10")
    if runner.critical_other_ally_dead_through_round10(center_dead_characters, 11):
        raise AssertionError("center ally should not be critical after round 10")

    left_decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=48,
        round_number=5,
        treant_alive=True,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(left_dead_characters, 5),
        critical_other_ally_dead=True,
    )
    lower_left_decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=48,
        round_number=5,
        treant_alive=True,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(lower_left_dead_characters, 5),
        critical_other_ally_dead=True,
    )
    center_decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=48,
        round_number=5,
        treant_alive=True,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(center_dead_characters, 5),
        critical_other_ally_dead=True,
    )
    for name, decision in [
        ("left", left_decision),
        ("lower-left", lower_left_decision),
        ("center", center_decision),
    ]:
        if decision["action"] != "restart" or "other ally dead" not in decision["reason"]:
            raise AssertionError(f"{name} dead through round 10 should restart, got {decision}")

    round10_decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=54,
        round_number=10,
        treant_alive=True,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(center_dead_characters, 10),
        critical_other_ally_dead=True,
    )
    if round10_decision["action"] != "restart":
        raise AssertionError(f"center dead at round 10 should restart by other-ally rule, got {round10_decision}")

    round11_decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=54,
        round_number=11,
        treant_alive=True,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(center_dead_characters, 11),
        critical_other_ally_dead=False,
    )
    if round11_decision["action"] != "continue":
        raise AssertionError(f"center dead after round 10 should not restart by other-ally rule, got {round11_decision}")

    print("PASS A/B/D allies dead through round 10 restart immediately")


def run_current_formation_a_hp_priority_case() -> None:
    runner = load_runner()
    sample603_characters = {
        "other_left": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.5483,
            "hp_horizontal_rows": 36,
            "hp_color_ratio": 0.2884,
            "body_alive_guess": True,
            "body_score": 0.2237,
        },
        "other_lower_left": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.2429,
            "hp_horizontal_rows": 27,
            "hp_color_ratio": 0.1186,
            "body_alive_guess": True,
            "body_score": 0.1622,
        },
        "other_center": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.5655,
            "hp_horizontal_rows": 34,
            "hp_color_ratio": 0.2513,
            "body_alive_guess": True,
            "body_score": 0.1445,
        },
        "other_allies": {
            "alive_guess": True,
            "slots_alive": {"left": True, "lower_left": True, "center": True},
        },
    }
    sample604_characters = {
        "other_left": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.569,
            "hp_horizontal_rows": 44,
            "hp_color_ratio": 0.293,
            "body_alive_guess": True,
            "body_score": 0.1948,
        },
        "other_lower_left": {
            "alive_guess": True,
            "hp_alive_guess": False,
            "hp_horizontal_score": 0.1686,
            "hp_horizontal_rows": 22,
            "hp_color_ratio": 0.0878,
            "body_alive_guess": True,
            "body_score": 0.1326,
        },
        "other_center": {
            "alive_guess": True,
            "hp_alive_guess": True,
            "hp_horizontal_score": 0.5655,
            "hp_horizontal_rows": 21,
            "hp_color_ratio": 0.2189,
            "body_alive_guess": False,
            "body_score": 0.1352,
        },
        "other_allies": {
            "alive_guess": True,
            "slots_alive": {"left": True, "lower_left": True, "center": True},
        },
    }

    if not runner.effective_other_allies_alive(sample603_characters, 9):
        raise AssertionError("current formation A HP at sample603 should remain alive")
    if runner.critical_other_ally_dead_through_round10(sample603_characters, 9):
        raise AssertionError("current formation sample603 should not trigger A/B/D restart")
    if runner.effective_other_allies_alive(sample604_characters, 9):
        raise AssertionError("current formation A HP drop at sample604 should be treated as dead")
    if not runner.critical_other_ally_dead_through_round10(sample604_characters, 9):
        raise AssertionError("current formation A HP drop should trigger A/B/D restart")

    decision = runner.evaluate_rule(
        runner.RuleContext(),
        sample=1,
        scene="battle",
        raw_lv=49,
        round_number=9,
        treant_alive=False,
        icegirl_alive=True,
        other_characters_alive=runner.effective_other_allies_alive(sample604_characters, 9),
        critical_other_ally_dead=runner.critical_other_ally_dead_through_round10(
            sample604_characters, 9
        ),
    )
    if decision["action"] != "restart" or decision["reason"] != "other ally dead while under LV55":
        raise AssertionError(f"A death must take priority over treant death, got {decision}")

    print("PASS current formation A HP drop restarts before treant priority")


def run_profile_learning_cases() -> None:
    runner = load_runner()
    defaults = json.loads((Path(__file__).parents[1] / "tools" / "BossProfiles.json").read_text(encoding="utf-8-sig"))

    def step(ctx, r, lv, **overrides):
        hero = dict(treant_alive=True, icegirl_alive=True)
        hero.update(overrides)
        return runner.evaluate_rule(ctx, sample=1, scene="battle", raw_lv=lv, round_number=r, **hero)

    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        paths = set()
        for boss in ("classic", "red_boss"):
            rules = defaults[boss]["rules"]
            formation = runner.normalize_formation(defaults[boss]["roles"])
            config = work / (boss + ".json")
            config.write_text(json.dumps(rules))
            start = rules["level_gates"][0]["min_lv"]

            def sync(ctx, serial=runner.SERIAL_DEFAULT, dry=False):
                runner.sync_legacy_pace(ctx, work, serial, formation, dry_run=dry)
                return ctx

            def fresh():
                return sync(runner.make_rule_context(config))

            ctx = fresh()
            paths.add(ctx.memory.path)
            assert step(ctx, 4, start - 2)["action"] == "restart"
            assert not ctx.memory.path.exists()
            for i in range(8):
                ctx = fresh()
                step(ctx, 3, start - 2)
                assert step(ctx, 4, start - 1)["pace_grace"]
                step(ctx, 4, start + (1 if i % 3 == 0 else 0))
                step(ctx, 5, start + 1)
                outcome = "restart"
                if boss == "red_boss":
                    outcome = step(ctx, 7, 60)["action"]
                    assert outcome == "pause"
                    outcome = "goal"  # Simulate a verified frozen menu.
                runner.finish_legacy_pace(ctx, outcome)
                runner.finish_legacy_pace(ctx, outcome)
                assert fresh().memory.attempts == i + 1
            ctx = fresh()
            assert ctx.memory.grace(4) == 2
            assert step(ctx, 4, start - 2)["pace_grace"]
            assert step(ctx, 4, start)["action"] == "continue"
            assert step(ctx, 5, start)["action"] == "continue"
            old = ctx.memory.path.read_bytes()
            assert sync(fresh(), "127.0.0.1:62001").memory.attempts == 0
            assert sync(fresh(), dry=True).memory is None
            runner.finish_legacy_pace(ctx, "unknown_scene")
            assert ctx.memory.path.read_bytes() == old

            if boss == "classic":
                assert step(fresh(), 4, 39, treant_alive=False)["action"] == "restart"
                assert step(fresh(), 7, 44, icegirl_alive=False)["action"] == "restart"
                assert step(fresh(), 10, 49)["action"] == "continue"
                assert step(fresh(), 10, 50)["action"] == "pause"
                assert step(fresh(), 7, 44)["pace_grace"]
                high = fresh()
                high.level_gates = ((11, 59), (13, 62))
                high.set_target(high.level_gates, {"pause_on_last_gate": True, "handover_on_gate_pass": False})
                sync(high)
                assert step(high, 11, 58)["pace_grace"]
                assert step(high, 11, 59)["action"] == "continue"
                assert step(high, 13, 61)["action"] == "continue"
                assert step(high, 13, 62)["action"] == "pause"
                revive = fresh()
                revive.level_gates = ((11, 59), (13, 62))
                revive.set_target(revive.level_gates, {"pause_on_last_gate": True, "handover_on_gate_pass": False})
                sync(revive)
                assert step(revive, 11, 58, treant_alive=False)["action"] == "wait_next_sample"
                assert step(revive, 12, 60, treant_alive=False)["action"] == "restart"
            else:
                assert step(fresh(), 7, 59)["action"] == "continue"
                assert step(fresh(), 8, 60)["action"] == "restart"
                ctx = fresh()
                for expected in ("continue", "continue", "restart"):
                    assert step(ctx, 7, 60, dead_ally_slots=["center"])["action"] == expected
                assert not ctx.handover_triggered
                ctx = fresh()
                for expected in ("continue", "continue", "restart"):
                    assert step(ctx, 4, 50, dead_ally_slots=["center"])["action"] == expected

            # A late hit in R5 cannot rescue R4. Three failed two-level trials remove the extension.
            for _ in range(3):
                ctx = fresh()
                step(ctx, 3, start - 2)
                assert step(ctx, 4, start - 2)["pace_grace"]
                step(ctx, 4, start - 1)
                assert step(ctx, 5, start + 1)["action"] == "restart"
                runner.finish_legacy_pace(ctx, "restart")
            assert fresh().memory.grace(4) == 1
            ctx = fresh()
            step(ctx, 3, start - 1)
            new = dict(rules, level_gates=[{"round": 4, "min_lv": start + 2}, *rules["level_gates"][1:]])
            config.write_text(json.dumps(new))
            ctx.level_gates, ctx.treant_revive_lv, ctx.idina_death_lv = runner.reload_rule_settings_if_changed(
                config, ctx.level_gates, ctx.treant_revive_lv, ctx.idina_death_lv, work, ctx)
            sync(ctx)
            assert ctx.memory.attempts == 0 and ctx.skip_learning
            assert step(ctx, 4, start)["action"] == "restart"
            runner.finish_legacy_pace(ctx, "restart")
            assert fresh().memory.attempts == 0
            config.write_text(json.dumps(dict(rules, adaptive_pace=False)))
            ctx = fresh()
            assert ctx.memory is None and step(ctx, 4, start - 1)["action"] == "restart"
            config.write_text(json.dumps(dict(rules, level_gates=[[1, 34], [5, 45], [9, 58], [12, 63], [13, 0]])))
            ctx = fresh()
            assert ctx.memory.eligible == (1, 5, 9)
            assert step(ctx, 1, 33)["pace_grace"]
            assert step(ctx, 1, 34)["action"] == "continue"
            assert step(ctx, 5, 44)["pace_grace"]
            assert step(ctx, 5, 45)["action"] == "continue"
            assert step(ctx, 7, 60)["action"] == "continue"
            assert step(ctx, 12, 62)["action"] == "continue"
            assert step(ctx, 12, None)["action"] != "pause"
            assert step(ctx, None, 63)["action"] != "pause"
            assert step(ctx, 12, 62)["action"] != "pause"
            assert step(ctx, 12, 63)["action"] == "pause"
            assert runner.evaluate_menu(ctx, 30)[0] == "menu_stop"
            assert step(fresh(), 13, 70)["action"] == "restart"
            if boss == "red_boss":
                ctx = fresh()
                for expected in ("continue", "continue", "restart"):
                    assert step(ctx, 12, 63, dead_ally_slots=["center"])["action"] == expected
            else:
                assert step(fresh(), 12, 63, treant_alive=False)["action"] == "wait_next_sample"
        assert len(paths) == 2 and all(p.exists() for p in paths)
    print("PASS custom adaptive gates, pause, survival, live edits and rollback")


def main() -> None:
    run_profile_learning_cases()
    run_case(
        "treant dead before LV55 restarts",
        [
            {"raw_lv": 54, "round_number": 9, "treant_alive": False, "icegirl_alive": True},
        ],
        ["restart"],
    )

    run_case(
        "icegirl dead while treant alive restarts before LV55",
        [
            {"raw_lv": 54, "round_number": 9, "treant_alive": True, "icegirl_alive": False},
        ],
        ["restart"],
    )

    run_case(
        "icegirl dead while treant alive restarts after LV55",
        [
            {"raw_lv": 56, "round_number": 10, "treant_alive": True, "icegirl_alive": False},
        ],
        ["restart"],
    )

    run_case(
        "non-critical other ally death before LV55 no longer restarts",
        [
            {
                "raw_lv": 54,
                "round_number": 5,
                "treant_alive": True,
                "icegirl_alive": True,
                "other_characters_alive": False,
            },
        ],
        ["continue"],
    )

    run_case(
        "late-round non-critical other ally death before LV55 no longer restarts",
        [
            {
                "raw_lv": 54,
                "round_number": 9,
                "treant_alive": True,
                "icegirl_alive": True,
                "other_characters_alive": False,
            },
        ],
        ["continue"],
    )

    run_case(
        "other ally death after LV55 no longer restarts",
        [
            {
                "raw_lv": 56,
                "round_number": 10,
                "treant_alive": True,
                "icegirl_alive": True,
                "other_characters_alive": False,
            },
        ],
        ["continue"],
    )

    run_case(
        "critical A/B/D death through round 10 is ignored after LV55",
        [
            {
                "raw_lv": 56,
                "round_number": 10,
                "treant_alive": True,
                "icegirl_alive": True,
                "critical_other_ally_dead": True,
            },
        ],
        ["continue"],
    )

    run_case(
        "non-critical other ally death does not keep confirmation state",
        [
            {
                "raw_lv": 54,
                "round_number": 5,
                "treant_alive": True,
                "icegirl_alive": True,
                "other_characters_alive": False,
            },
            {
                "raw_lv": 54,
                "round_number": 5,
                "treant_alive": True,
                "icegirl_alive": True,
                "other_characters_alive": True,
            },
            {
                "raw_lv": 54,
                "round_number": 5,
                "treant_alive": True,
                "icegirl_alive": True,
                "other_characters_alive": False,
            },
        ],
        ["continue", "continue", "continue"],
    )

    run_case(
        "round 3 below LV43 can continue",
        [
            {"raw_lv": 42, "round_number": 3, "treant_alive": True, "icegirl_alive": True},
        ],
        ["continue"],
    )

    run_case(
        "round 4 below LV43 restarts",
        [
            {"raw_lv": 42, "round_number": 4, "treant_alive": True, "icegirl_alive": True},
        ],
        ["restart"],
    )

    run_case(
        "round 4 at LV43 can continue",
        [
            {"raw_lv": 43, "round_number": 4, "treant_alive": True, "icegirl_alive": True},
        ],
        ["continue"],
    )

    run_case(
        "round 5 below LV43 restarts if round 4 was missed",
        [
            {"raw_lv": 42, "round_number": 5, "treant_alive": True, "icegirl_alive": True},
        ],
        ["restart"],
    )

    run_case(
        "round 6 below LV50 can continue",
        [
            {"raw_lv": 49, "round_number": 6, "treant_alive": True, "icegirl_alive": True},
        ],
        ["continue"],
    )

    run_case(
        "round 7 below LV50 restarts",
        [
            {"raw_lv": 49, "round_number": 7, "treant_alive": True, "icegirl_alive": True},
        ],
        ["restart"],
    )

    run_case(
        "round 7 at LV50 can continue",
        [
            {"raw_lv": 50, "round_number": 7, "treant_alive": True, "icegirl_alive": True},
        ],
        ["continue"],
    )

    run_case(
        "round 8 below LV50 restarts if round 7 was missed",
        [
            {"raw_lv": 49, "round_number": 8, "treant_alive": True, "icegirl_alive": True},
        ],
        ["restart"],
    )

    run_case(
        "round 9 below LV54 can continue",
        [
            {"raw_lv": 53, "round_number": 9, "treant_alive": True, "icegirl_alive": True},
        ],
        ["continue"],
    )

    run_case(
        "round 10 below LV54 restarts",
        [
            {"raw_lv": 53, "round_number": 10, "treant_alive": True, "icegirl_alive": True},
        ],
        ["restart"],
    )

    run_case(
        "round 10 at LV54 can continue",
        [
            {"raw_lv": 54, "round_number": 10, "treant_alive": True, "icegirl_alive": True},
        ],
        ["continue"],
    )

    run_case(
        "round 11 below LV54 restarts if round 10 was missed",
        [
            {"raw_lv": 53, "round_number": 11, "treant_alive": True, "icegirl_alive": True},
        ],
        ["restart"],
    )

    run_case(
        "treant dead after LV55 then revived next round continues",
        [
            {"raw_lv": 56, "round_number": 10, "treant_alive": False, "icegirl_alive": True},
            {"raw_lv": 57, "round_number": 11, "treant_alive": True, "icegirl_alive": True},
        ],
        ["wait_next_sample", "continue"],
    )

    run_case(
        "treant alive again on same round after LV55 is not accepted as revive",
        [
            {"raw_lv": 56, "round_number": 10, "treant_alive": False, "icegirl_alive": True},
            {"raw_lv": 56, "round_number": 10, "treant_alive": True, "icegirl_alive": True},
            {"raw_lv": 57, "round_number": 11, "treant_alive": True, "icegirl_alive": True},
        ],
        ["wait_next_sample", "wait_next_sample", "continue"],
    )

    run_case(
        "round reset after unreadable post-LV55 treant death is not accepted as revive",
        [
            {"raw_lv": 57, "round_number": 10, "treant_alive": False, "icegirl_alive": True},
            {"raw_lv": None, "round_number": None, "treant_alive": False, "icegirl_alive": True},
            {"raw_lv": 32, "round_number": 1, "treant_alive": True, "icegirl_alive": True},
        ],
        ["wait_next_sample", "wait_next_sample", "restart"],
    )

    run_case(
        "icegirl death before LV60 interrupts post-LV55 treant revive wait",
        [
            {"raw_lv": 56, "round_number": 10, "treant_alive": False, "icegirl_alive": True},
            {"raw_lv": 56, "round_number": 10, "treant_alive": True, "icegirl_alive": False},
        ],
        ["wait_next_sample", "restart"],
    )

    run_case(
        "treant dead after LV55 then still dead next round restarts",
        [
            {"raw_lv": 56, "round_number": 10, "treant_alive": False, "icegirl_alive": True},
            {"raw_lv": 57, "round_number": 11, "treant_alive": False, "icegirl_alive": True},
        ],
        ["wait_next_sample", "restart"],
    )

    run_case(
        "treant dead after one LV55 revive no longer requires another revive",
        [
            {"raw_lv": 56, "round_number": 10, "treant_alive": False, "icegirl_alive": True},
            {"raw_lv": 57, "round_number": 11, "treant_alive": True, "icegirl_alive": True},
            {"raw_lv": 58, "round_number": 12, "treant_alive": False, "icegirl_alive": True},
            {"raw_lv": 59, "round_number": 13, "treant_alive": False, "icegirl_alive": True},
        ],
        ["wait_next_sample", "continue", "continue", "continue"],
    )

    run_case(
        "visible treant at LV55 grants revive credit when death animation was missed",
        [
            {"raw_lv": 55, "round_number": 9, "treant_alive": True, "icegirl_alive": True},
            {"raw_lv": 56, "round_number": 10, "treant_alive": False, "icegirl_alive": True},
        ],
        ["continue", "continue"],
    )

    run_case(
        "other ally death is ignored after first LV55 treant revive",
        [
            {"raw_lv": 56, "round_number": 10, "treant_alive": False, "icegirl_alive": True},
            {"raw_lv": 57, "round_number": 11, "treant_alive": True, "icegirl_alive": True},
            {
                "raw_lv": 58,
                "round_number": 12,
                "treant_alive": True,
                "icegirl_alive": True,
                "other_characters_alive": False,
            },
        ],
        ["wait_next_sample", "continue", "continue"],
    )

    run_case(
        "icegirl death at LV60 no longer restarts",
        [
            {"raw_lv": 60, "round_number": 12, "treant_alive": True, "icegirl_alive": False},
        ],
        ["continue"],
    )

    run_case_with_effective_lv(
        "large LV drop keeps prior LV55 zone",
        [
            {"raw_lv": 56, "round_number": 10, "treant_alive": True, "icegirl_alive": True},
            {"raw_lv": 40, "round_number": 11, "treant_alive": False, "icegirl_alive": True},
        ],
        ["continue", "continue"],
        [56, 56],
    )

    run_case_with_effective_lv(
        "small LV drop keeps monotonic level",
        [
            {"raw_lv": 47, "round_number": 5, "treant_alive": True, "icegirl_alive": True},
            {"raw_lv": 45, "round_number": 5, "treant_alive": True, "icegirl_alive": True},
        ],
        ["continue", "continue"],
        [47, 47],
    )

    run_case_with_effective_lv(
        "unreadable LV keeps prior LV55 zone",
        [
            {"raw_lv": 55, "round_number": 10, "treant_alive": True, "icegirl_alive": True},
            {"raw_lv": None, "round_number": 11, "treant_alive": False, "icegirl_alive": True},
        ],
        ["continue", "continue"],
        [55, 55],
    )

    run_menu_case(
        "menu before LV55 restarts",
        "none",
        52,
        "menu_restart",
        "pause/menu before LV55; restarting",
    )

    run_menu_case(
        "menu after LV55 waits for victory when no treant death is pending",
        "none",
        57,
        "menu_wait_victory",
        "pause/menu at or after LV55; waiting for victory screen",
    )

    run_menu_case(
        "menu with unreadable LV continues with explicit reason",
        "none",
        None,
        "menu_continue",
        "pause/menu LV unreadable; tapping continue",
    )

    run_menu_case(
        "menu while waiting for post-LV55 treant revive restarts",
        "waiting_post55_revive",
        57,
        "menu_restart",
        "pause/menu before treant revive; restarting",
    )
    run_menu_holds_prior_lv_case()

    run_cleanup_case()
    run_victory_snapshot_case()
    run_result_snapshot_candidate_case()
    run_keep_decision_artifacts_case()
    run_summary_battle_only_case()
    run_capture_retry_case()
    run_restart_click_timing_case()
    run_configurable_level_gates_case()
    run_rules_config_file_case()
    run_configurable_treant_revive_lv_case()
    run_configurable_idina_death_lv_case()
    run_formation_role_mapping_case()
    run_formation_abd_mapping_case()
    run_formation_config_file_case()
    run_default_formation_uses_current_grid_case()
    run_formation_grid_alias_case()
    run_round_ocr_1_to_15_case()
    run_late_round_icegirl_no_hp_override_case()
    run_pre_round10_center_body_override_case()
    run_round1_center_body_warmup_case()
    run_center_strong_hp_borderline_body_case()
    run_round_drop_infers_round7_level_gate_case()
    run_effective_treant_alive_case()
    run_pre_round10_abd_required_case()
    run_current_formation_a_hp_priority_case()
    run_red_boss_mode_cases()
    run_red_boss_v4_gates_debounce_and_handover_cases()


def run_red_boss_mode_cases() -> None:
    runner = load_runner()
    ctx = runner.RuleContext(
        level_gates=[{"round": 7, "min_lv": 60}],
        mode="all_allies_survive",
        require_all_allies_alive_before_lv=60,
        require_all_allies_alive_through_round=7,
    )
    # 1. Round 3, all allies alive, LV 30 -> continue
    d1 = runner.evaluate_rule(
        ctx,
        sample=1,
        scene="battle",
        raw_lv=30,
        round_number=3,
        treant_alive=True,
        icegirl_alive=True,
        any_ally_dead=False,
    )
    assert d1["action"] == "continue", f"Expected continue, got {d1}"

    # 2. Round 4, ally dead in left slot -> restart
    d2 = runner.evaluate_rule(
        ctx,
        sample=2,
        scene="battle",
        raw_lv=40,
        round_number=4,
        treant_alive=True,
        icegirl_alive=True,
        any_ally_dead=True,
        dead_ally_slot="left",
    )
    assert d2["action"] == "restart", f"Expected restart on ally dead, got {d2}"
    assert "ally in left dead before" in d2["reason"], f"Unexpected reason: {d2['reason']}"

    # Reset ctx for round 7 check
    ctx7 = runner.RuleContext(
        level_gates=[{"round": 7, "min_lv": 60}],
        mode="all_allies_survive",
        require_all_allies_alive_before_lv=60,
        require_all_allies_alive_through_round=7,
    )
    # 3. Round 7, LV 58 (missed LV 60 gate) -> restart
    d3 = runner.evaluate_rule(
        ctx7,
        sample=1,
        scene="battle",
        raw_lv=58,
        round_number=7,
        treant_alive=True,
        icegirl_alive=True,
        any_ally_dead=False,
    )
    assert d3["action"] == "restart", f"Expected restart on LV gate, got {d3}"
    assert "LV below 60 by round 7" in d3["reason"], f"Unexpected reason: {d3['reason']}"

    # 4. Round 7, LV 60 (reached target!) -> continue
    d4 = runner.evaluate_rule(
        ctx7,
        sample=2,
        scene="battle",
        raw_lv=60,
        round_number=7,
        treant_alive=True,
        icegirl_alive=True,
        any_ally_dead=False,
    )
    assert d4["action"] == "continue", f"Expected continue when gate passed, got {d4}"

    # 5. Round 8+, LV 62, even if an ally dies -> continue!
    d5 = runner.evaluate_rule(
        ctx7,
        sample=3,
        scene="battle",
        raw_lv=62,
        round_number=8,
        treant_alive=True,
        icegirl_alive=True,
        any_ally_dead=True,
        dead_ally_slot="bottom",
    )
    assert d5["action"] == "continue", f"Expected continue after target LV60 reached, got {d5}"

    # 6. Menu check: menu before LV60 -> menu_restart; menu at or after LV60 -> menu_wait_victory
    m_act, m_reason = runner.evaluate_menu(ctx7, 55)
    assert m_act == "menu_restart", f"Expected menu_restart, got {m_act}"
    m_act2, m_reason2 = runner.evaluate_menu(ctx7, 60)
    assert m_act2 == "menu_wait_victory", f"Expected menu_wait_victory, got {m_act2}"

    print("PASS red boss mode (R7>=LV60, any ally death restart before R7/LV60)")


def run_red_boss_v4_gates_debounce_and_handover_cases() -> None:
    # This legacy profile must be independent of the active boss and user edits.
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "rules.json"
        path.write_text(json.dumps({
            "boss": "red_boss",
            "mode": "all_allies_survive",
            "level_gates": [[4, 51], [7, 60]],
            "require_all_allies_alive_before_lv": 60,
            "require_all_allies_alive_through_round": 7,
            "death_confirm_samples": 3,
            "handover_on_gate_pass": True,
            "final_goal": {"round": 14, "lv": 69},
        }), encoding="utf-8")
        check_red_boss_v4(path)


def check_red_boss_v4(rules_path: Path) -> None:
    add_python_deps()
    runner = load_runner()
    vision_path = Path(__file__).with_name("mumu-vision-probe.py")
    spec = importlib.util.spec_from_file_location("mumu_vision_probe", vision_path)
    assert spec is not None and spec.loader is not None
    vision = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vision)

    # 1. Verify rules.json defaults for Red Boss v4
    ctx_from_file = runner.make_rule_context(rules_path)
    assert ctx_from_file.level_gates == ((4, 51), (7, 60)), f"Unexpected gates: {ctx_from_file.level_gates}"
    assert ctx_from_file.death_confirm_samples == 3, f"Expected 3 confirm samples, got {ctx_from_file.death_confirm_samples}"
    assert ctx_from_file.handover_on_gate_pass is True, "Expected handover_on_gate_pass=True"
    assert ctx_from_file.final_goal_round == 14 and ctx_from_file.final_goal_lv == 69

    # 2. R4 < 51 restarts; R4 == 51 passes
    ctx_r4_fail = runner.make_rule_context(rules_path)
    d_r4_fail = runner.evaluate_rule(
        ctx_r4_fail,
        sample=1,
        scene="battle",
        raw_lv=50,
        round_number=4,
        treant_alive=True,
        icegirl_alive=True,
        any_ally_dead=False,
    )
    assert d_r4_fail["action"] == "restart" and "LV below 51 by round 4" in d_r4_fail["reason"], d_r4_fail

    ctx_r4_pass = runner.make_rule_context(rules_path)
    d_r4_pass = runner.evaluate_rule(
        ctx_r4_pass,
        sample=1,
        scene="battle",
        raw_lv=51,
        round_number=4,
        treant_alive=True,
        icegirl_alive=True,
        any_ally_dead=False,
    )
    assert d_r4_pass["action"] == "continue", f"Exact LV51 at R4 must pass, got {d_r4_pass}"

    # 3. Debounce (death_confirm_samples = 3): 2 frames dead -> continue; recover -> reset; 3 frames dead -> restart
    d_jump1 = runner.evaluate_rule(
        ctx_r4_pass,
        sample=2,
        scene="battle",
        raw_lv=54,
        round_number=5,
        treant_alive=True,
        icegirl_alive=True,
        any_ally_dead=True,
        dead_ally_slot="bottom",
        dead_ally_slots=["bottom"],
    )
    assert d_jump1["action"] == "continue" and d_jump1["ally_dead_streak"] == 1, d_jump1

    d_jump2 = runner.evaluate_rule(
        ctx_r4_pass,
        sample=3,
        scene="battle",
        raw_lv=54,
        round_number=5,
        treant_alive=True,
        icegirl_alive=True,
        any_ally_dead=True,
        dead_ally_slot="bottom",
        dead_ally_slots=["bottom"],
    )
    assert d_jump2["action"] == "continue" and d_jump2["ally_dead_streak"] == 2, d_jump2

    d_recover = runner.evaluate_rule(
        ctx_r4_pass,
        sample=4,
        scene="battle",
        raw_lv=55,
        round_number=5,
        treant_alive=True,
        icegirl_alive=True,
        any_ally_dead=False,
        dead_ally_slots=[],
    )
    assert d_recover["action"] == "continue" and d_recover["ally_dead_streak"] == 0, d_recover

    for step in range(1, 4):
        d_dead = runner.evaluate_rule(
            ctx_r4_pass,
            sample=4 + step,
            scene="battle",
            raw_lv=56,
            round_number=6,
            treant_alive=True,
            icegirl_alive=True,
            any_ally_dead=True,
            dead_ally_slot="center",
            dead_ally_slots=["center"],
        )
        if step < 3:
            assert d_dead["action"] == "continue", f"Should wait until 3rd sample, got {d_dead}"
        else:
            assert d_dead["action"] == "restart" and "ally in center dead" in d_dead["reason"], d_dead

    # 4. Silent Handover at R7 LV >= 60: locks handover and ignores later ally deaths or pause menus
    ctx_ho = runner.make_rule_context(rules_path)
    d_ho = runner.evaluate_rule(
        ctx_ho,
        sample=1,
        scene="battle",
        raw_lv=60,
        round_number=7,
        treant_alive=True,
        icegirl_alive=True,
        any_ally_dead=False,
        dead_ally_slots=[],
    )
    assert d_ho["action"] == "handover" and ctx_ho.handover_triggered is True, f"Expected handover, got {d_ho}"

    for step in range(1, 5):
        d_post = runner.evaluate_rule(
            ctx_ho,
            sample=1 + step,
            scene="battle",
            raw_lv=63,
            round_number=10,
            treant_alive=False,
            icegirl_alive=False,
            any_ally_dead=True,
            dead_ally_slot="center",
            dead_ally_slots=["center", "bottom"],
        )
        assert d_post["action"] == "handover", f"Handover must not restart on post-R7 death, got {d_post}"

    m_ho_act, _ = runner.evaluate_menu(ctx_ho, 50)
    assert m_ho_act == "menu_wait_victory", f"Handover menu should not auto-restart, got {m_ho_act}"

    # 5. Vision probe Red Boss HP + Hex Glow check on 720x1280 frame
    formation = runner.load_formation(Path(__file__).resolve().parents[1] / "formation.json")
    synth = runner.np.zeros((1280, 720, 3), dtype=runner.np.uint8)
    for slot_name in ("left", "center", "right", "grid5", "bottom"):
        x, y, w, h = vision.RED_HP_ROIS[slot_name]
        # Draw a saturated red horizontal HP bar (BGR: 20, 20, 230)
        synth[y + 15 : y + 21, x + 20 : x + 65] = (20, 20, 230)

    chars_all_alive = vision.character_metrics(synth)
    any_dead, first_dead, dead_list, status_map = runner.check_formation_allies_status(
        chars_all_alive, formation
    )
    assert not any_dead and first_dead is None, f"Expected all 5 alive, got {dead_list} {status_map}"

    # Simulate bottom ally jumping (no HP bar in bottom, but active hex glow > 200)
    bx, by, bw, bh = vision.RED_HP_ROIS["bottom"]
    synth[by : by + bh, bx : bx + bw] = 0
    gx, gy, gw, gh = vision.HEX_GLOW_ROIS["bottom"]
    synth[gy + 5 : gy + 30, gx + 15 : gx + 85] = (230, 230, 230)
    chars_jump = vision.character_metrics(synth)
    any_dead_jump, _, dead_list_jump, _ = runner.check_formation_allies_status(chars_jump, formation)
    assert not any_dead_jump, f"Hex glow should keep jumping bottom ally alive, got {dead_list_jump}"

    # Simulate center ally dead (clear center HP bar and glow)
    cx, cy, cw, ch = vision.RED_HP_ROIS["center"]
    synth[cy : cy + ch, cx : cx + cw] = 0
    chars_center_dead = vision.character_metrics(synth)
    any_dead_c, first_dead_c, dead_list_c, _ = runner.check_formation_allies_status(
        chars_center_dead, formation
    )
    assert any_dead_c and first_dead_c == "center" and dead_list_c == ["center"], (
        f"Expected center dead, got {any_dead_c} {first_dead_c} {dead_list_c}"
    )

    print("PASS red boss v4 (R4>=51, R7>=60, 3x death confirm, silent handover, HP+glow vision)")


if __name__ == "__main__":
    main()
