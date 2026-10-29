"""Runner and CLI contracts using disposable files, fake Android classes and a faked git only."""

import contextlib
import copy
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parent)
)  # so "python -m unittest tests.<module>" finds support
from support import ROOT, TEST_TMP

sys.path.insert(0, str(ROOT / "src"))
from gui_agent import cli, device, runner
from gui_agent.agent import Observation
from gui_agent.tasks import TASKS, make_plan, resolve_tasks


def setUpModule():
    # cli.main loads ./.env, and the parser reads GUI_AGENT_* defaults from the environment.
    # Keep a developer's real .env (keys, provider) and shell settings out of these tests.
    clean = {key: value for key, value in os.environ.items() if not key.startswith("GUI_AGENT_")}
    for patcher in (
        patch.object(cli, "load_dotenv", return_value=[]),
        patch.dict(os.environ, clean, clear=True),
    ):
        patcher.start()
        unittest.addModuleCleanup(patcher.stop)


class RunnerTests(unittest.TestCase):
    def test_the_worker_silences_grpc_info_logs_unless_told_otherwise(self):
        # On macOS gRPC's poll engine prints fork notes to stderr, and AndroidEnv merges stderr into an adb
        # command's output: an empty Markor folder then looked non-empty and its setup failed (8 Oct 2026).
        with patch.dict("os.environ", {}, clear=False):
            os.environ.pop("GRPC_VERBOSITY", None)
            self.assertEqual(runner.worker_environment()["GRPC_VERBOSITY"], "ERROR")
            os.environ["GRPC_VERBOSITY"] = "DEBUG"
            self.assertEqual(runner.worker_environment()["GRPC_VERBOSITY"], "DEBUG")

    def temp(self):
        return tempfile.TemporaryDirectory(dir=TEST_TMP)

    def args(self, *argv):
        return cli.build_parser().parse_args(list(argv))

    def assert_in_order(self, events, *names):
        """Each named event happened, in the order given. A failure shows the whole event list."""
        order = " before ".join(names)
        for name in names:
            self.assertIn(name, events, msg=f"expected {order}")
        positions = [events.index(name) for name in names]
        self.assertEqual(positions, sorted(positions), msg=f"expected {order} in {events}")

    def test_development_may_use_fresh_seeds_while_frozen_phases_keep_three(self):
        # Seeds 121 and 158 were drawn at random to check fixes made on seeds 101-103.
        rows = make_plan(tasks="ContactsAddContact", trials="21,58", phase="development")
        self.assertEqual(sorted({r["seed"] for r in rows}), [121, 158])
        self.assertEqual({r["seed"] for r in make_plan(phase="development")}, {101, 102, 103})
        for phase in ("final", "confirmation"):
            with self.subTest(phase), self.assertRaisesRegex(ValueError, "Invalid trials"):
                make_plan(trials="4", phase=phase)
        with self.assertRaisesRegex(ValueError, "Invalid trials"):
            make_plan(trials="100", phase="development")

    def test_final_plan_is_18_pending_paired_trials(self):
        rows = make_plan()
        self.assertEqual(len(rows), 18)
        self.assertEqual({r["task"] for r in rows}, set(TASKS))
        self.assertEqual({r["variant"] for r in rows}, {"baseline", "evidence_state"})
        self.assertTrue(all(r["success"] is None and r["verifier_score"] is None for r in rows))
        for task in TASKS:
            base = [r["seed"] for r in rows if r["task"] == task and r["variant"] == "baseline"]
            improved = [r["seed"] for r in rows if r["task"] == task and r["variant"] == "evidence_state"]
            self.assertEqual(base, improved)

    def test_final_plan_balances_which_variant_runs_first(self):
        rows = make_plan()
        firsts = [r["variant"] for r in rows if r["pair_order"] == 1]
        self.assertEqual(len(firsts), 9)
        self.assertLessEqual(abs(firsts.count("baseline") - firsts.count("evidence_state")), 1)
        # A task's order does not depend on which other tasks were selected.
        subset = make_plan(tasks=TASKS[1])
        self.assertEqual(
            [(r["trial"], r["variant"]) for r in subset],
            [(r["trial"], r["variant"]) for r in rows if r["task"] == TASKS[1]],
        )

    def test_missing_video_is_not_complete_evidence(self):
        report = runner.collection_state([{"status": "evaluated", "recording": {"present": False}}])
        self.assertTrue(report["benchmark_evaluated"])
        self.assertFalse(report["recordings_collected"])
        self.assertFalse(report["deliverables_complete"])

    def test_source_hash_covers_every_runtime_module(self):
        before = runner.source_hash()
        original = Path.read_bytes

        def modified(path):
            contents = original(path)
            return contents + b"\n# simulated change" if path.name == "agent.py" else contents

        with patch.object(Path, "read_bytes", modified):
            self.assertNotEqual(runner.source_hash(), before)

    def test_exact_single_selection_and_seed_split(self):
        rows = make_plan(tasks="ContactsAddContact", trials="2", variants="baseline", phase="development")
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["seed"], rows[0]["trial"]), (102, 2))
        final = make_plan()
        self.assertEqual({r["seed"] for r in final}, {201, 202, 203})
        self.assertEqual({r["task"] for r in final}, set(TASKS))
        for trial in (1, 2, 3):
            pair = [r for r in final if r["task"] == TASKS[0] and r["trial"] == trial]
            self.assertEqual(pair[0]["variant"], "baseline" if trial % 2 else "evidence_state")

    def test_confirmation_phase_uses_unseen_seeds_301_to_303(self):
        rows = make_plan(tasks=["MarkorCreateNoteAndSms"], phase="confirmation")
        self.assertEqual(sorted({row["seed"] for row in rows}), [301, 302, 303])
        self.assertEqual(rows[0]["case_id"], f"confirmation-MarkorCreateNoteAndSms-{rows[0]['seed']}")
        self.assertEqual(len(rows), 6)

    def test_the_order_of_a_selection_does_not_change_the_plan(self):
        # Otherwise "--variants evidence_state,baseline" would flip every pair's counterbalance.
        for label, forward, backward in (
            ("variants", "baseline,evidence_state", "evidence_state,baseline"),
            ("tasks", f"{TASKS[0]},{TASKS[2]}", f"{TASKS[2]},{TASKS[0]}"),
            ("trials", "1,3", "3,1"),
        ):
            with self.subTest(label):
                self.assertEqual(make_plan(**{label: forward}), make_plan(**{label: backward}))

    def test_unknown_duplicate_empty_and_boolean_selectors_rejected(self):
        for kw in (
            {"tasks": "NotAProjectTask"},
            {"tasks": "ContactsAddContact,ContactsAddContact"},
            {"tasks": ""},
            {"trials": "0"},
            {"trials": [True]},
            {"trials": "1,1"},
            {"variants": "base"},
        ):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                make_plan(**kw)

    def test_plan_no_network_no_android_and_bad_selector_no_output(self):
        with (
            self.temp() as tmp,
            patch.object(runner, "execute", side_effect=AssertionError),
            patch.object(runner, "installed_tasks", side_effect=AssertionError),
            patch("gui_agent.providers.http._open_no_redirect", side_effect=AssertionError),
        ):
            target = Path(tmp) / "plan.json"
            self.assertEqual(
                cli.main(
                    [
                        "plan",
                        "--tasks",
                        TASKS[0],
                        "--trials",
                        "1",
                        "--variants",
                        "baseline",
                        "--plan-output",
                        str(target),
                    ]
                ),
                0,
            )
            self.assertEqual(len(json.loads(target.read_text())["rows"]), 1)
            absent = Path(tmp) / "absent.json"
            self.assertEqual(cli.main(["plan", "--tasks", "Unknown", "--plan-output", str(absent)]), 1)
            self.assertFalse(absent.exists())

    def test_registry_requires_expected_task_apps(self):
        correct = SimpleNamespace(app_names=("contacts",))
        self.assertEqual(resolve_tasks({TASKS[0]: correct}, [TASKS[0]])[TASKS[0]], correct)
        with self.assertRaises(ValueError):
            resolve_tasks({TASKS[0]: SimpleNamespace(app_names=("bank",))}, [TASKS[0]])

    def test_an_app_mapping_mismatch_names_the_fix(self):
        with self.assertRaisesRegex(ValueError, "setup_androidworld.sh"):
            resolve_tasks({TASKS[0]: SimpleNamespace(app_names=("bank",))}, [TASKS[0]])

    def test_materialize_generates_once_per_case_and_copies_between_variants(self):
        count = []
        task = SimpleNamespace(generate_random_params=lambda: count.append(1) or {"text": "same"})
        with patch.dict(
            sys.modules, {"numpy": SimpleNamespace(random=SimpleNamespace(seed=lambda seed: None))}
        ):
            rows = runner.materialize(make_plan(tasks=[TASKS[0]], trials=[1]), {TASKS[0]: task})
        self.assertEqual(len(count), 1)
        self.assertEqual(rows[0]["params_sha256"], rows[1]["params_sha256"])
        rows[0]["params"]["text"] = "changed"
        self.assertEqual(rows[1]["params"]["text"], "same")

    def test_frozen_manifest_rejects_drift_and_duplicate_cases(self):
        args = self.args("plan", "--phase", "final", "--androidworld-revision", "a" * 40)
        rows = make_plan(tasks=[TASKS[0]], trials=[1])
        for row in rows:
            row.update(
                params={"name": "Synthetic"}, params_sha256=runner.canonical_hash({"name": "Synthetic"})
            )
        document = runner.freeze_document(args, rows)
        with self.temp() as tmp:
            path = Path(tmp) / "frozen.json"
            runner.atomic_json(path, document)
            args.manifest_sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(len(runner.read_manifest(path, args, rows)), 2)
            for mutation in ("source", "params", "duplicate", "results"):
                altered = copy.deepcopy(document)
                if mutation == "source":
                    altered["source_sha256"] = "different"
                if mutation == "params":
                    altered["rows"][0]["params"]["name"] = "Changed"
                if mutation == "duplicate":
                    altered["rows"].append(copy.deepcopy(altered["rows"][0]))
                if mutation == "results":
                    altered["rows"][0]["verifier_score"] = 1
                runner.atomic_json(path, altered)
                args.manifest_sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
                with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                    runner.read_manifest(path, args, rows)

    def test_execution_guard_and_missing_credential_precede_android(self):
        rows = make_plan(tasks=[TASKS[0]], trials=[1], variants=["baseline"], phase="development")
        with (
            patch.object(runner, "installed_tasks", side_effect=AssertionError),
            patch.dict("os.environ", {}, clear=True),
        ):
            with self.assertRaises(RuntimeError):
                runner.execute(self.args("run"), rows)
            with self.assertRaises(ValueError):
                runner.execute(self.args("run", "--emulator-only", "--allow-task-data-reset"), rows)

    def test_confirmation_runs_need_a_frozen_manifest_like_final_runs(self):
        rows = make_plan(
            tasks=["MarkorCreateNoteAndSms"], trials=[1], variants=["baseline"], phase="confirmation"
        )
        with patch.object(runner, "installed_tasks", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "manifest"):
                runner.execute(
                    self.args("run", "--phase", "confirmation", "--emulator-only", "--allow-task-data-reset"),
                    rows,
                )

    def worker_fixture(
        self,
        tmp,
        recorder_starts=True,
        initialization_fails=False,
        cleanup_fails=False,
        recorder_stops=True,
        settings_reset=None,
        on_record_stop=None,
        connect_fails=False,
        reset_fails=False,
        api_key_env=None,
    ):
        events = []

        def reset(**kwargs):
            events.append("reset")
            if reset_fails:
                raise RuntimeError("fixture reset failure")

        env = SimpleNamespace(reset=reset, close=lambda: events.append("close"))

        def connect(**kwargs):
            events.append("connect")
            if connect_fails:
                # AndroidWorld's connect already changes the device (it freezes the date) before it can fail.
                raise RuntimeError("fixture connect failure")
            return env

        class Task:
            app_names = ("contacts",)
            initialized = False
            goal = "Synthetic contact goal"

            def __init__(self, params):
                pass

            def initialize_task(self, environment):
                events.append("initialize")
                if initialization_fails:
                    raise RuntimeError("fixture initialization failure")
                self.initialized = True

            def tear_down(self, environment):
                events.append("cleanup")
                if cleanup_fails:
                    raise RuntimeError("fixture cleanup failure")
                self.initialized = False

        class Adapter:
            def __init__(self, environment, task, **options):
                pass

            def observe(self):
                events.append("observe")
                return Observation([], image_bytes=b"fixture-only-not-a-real-image")

            def verify(self):
                events.append("verify")
                return 0.5

            def execute(self, action):
                events.append("action")
                return {}

        class Policy:
            def preflight(self):
                return {"api_key_configured": True, "inference_tested": False}

            def decide(self, *args):
                events.append("model")
                return {"action_type": "status", "goal_status": "complete"}, {"request_count": 1}

        class Recorder:
            def __init__(self, adb, serial, run_dir, avd_directory):
                self.started = False
                self.start_attempted, self.stop_acknowledged = False, False
                self.output_path = Path(run_dir) / "fixture.webm"
                self.file_name, self.avd_directory = "fixture.webm", avd_directory

            def start(self):
                events.append("record_start")
                self.start_attempted = True
                if not recorder_starts:
                    raise RuntimeError("fixture recording failure")
                self.started = True

            def stop(self):
                events.append("record_stop")
                if on_record_stop:
                    on_record_stop()
                self.stop_acknowledged = recorder_stops
                return {
                    "present": self.started and recorder_stops,
                    "visual_review": "pending",
                    "fixture": True,
                }

        args = self.args("plan")
        row = make_plan(tasks=[TASKS[0]], trials=[1], variants=["baseline"], phase="development")[0]
        row["params"] = {"synthetic": True}
        request = {
            "run_dir": tmp,
            "row": row,
            "configuration": runner.execution_config(args),
            "attempt_id": "test-attempt",
            "adb": "fake",
            "serial": "emulator-5554",
            "console_port": 5554,
            "avd_name": "DisposableFixture",
            "avd_directory": tmp,
            "androidworld_revision": "a" * 40,
        }
        if api_key_env:
            request["configuration"]["api_key_env"] = api_key_env
        request_path = Path(tmp) / "request.json"
        runner.atomic_json(request_path, request)
        modules = {
            "numpy": SimpleNamespace(random=SimpleNamespace(seed=lambda seed: None)),
            "android_world": SimpleNamespace(),
            "android_world.env": SimpleNamespace(env_launcher=SimpleNamespace(load_and_setup_env=connect)),
            "gui_agent.android_env": SimpleNamespace(AndroidWorldEnvironment=Adapter),
        }
        with (
            patch.dict(sys.modules, modules),
            patch.object(runner, "require_emulator"),
            patch.object(runner, "verify_worker_authority"),
            patch.object(runner, "installed_tasks", return_value={TASKS[0]: Task}),
            patch.object(runner, "policy_for", return_value=Policy()),
            patch.object(runner, "Recorder", Recorder),
            patch.object(
                runner,
                "reset_app_settings",
                side_effect=(lambda *args: settings_reset(events, *args))
                if settings_reset
                else lambda *args: None,
            ),
        ):
            code = runner.run_worker(request_path)
        return code, json.loads((Path(tmp) / "result.json").read_text()), events

    def test_worker_records_before_observation_and_retains_partial_score(self):
        with self.temp() as tmp:
            code, row, events = self.worker_fixture(tmp)
        self.assertEqual(code, 0)
        self.assert_in_order(events, "record_start", "observe")
        self.assert_in_order(events, "verify", "record_stop")
        self.assertEqual(row["verifier_score"], 0.5)
        self.assertFalse(row["verifier_success"])
        self.assertTrue(row["agent_claimed_complete"])
        self.assertEqual(row["cleanup_status"], "complete")

    def test_app_settings_are_reset_before_the_task_is_set_up_and_recorded(self):
        def settings_reset(events, adb, serial, task):
            events.append("settings_reset")
            return {"app": "net.gsantner.markor", "previous_value": "md", "reset": True}

        with self.temp() as tmp:
            code, row, events = self.worker_fixture(tmp, settings_reset=settings_reset)
        self.assertEqual(code, 0)
        self.assert_in_order(events, "settings_reset", "initialize")
        self.assertEqual(row["app_settings_reset"]["previous_value"], "md")

    def test_score_is_on_disk_before_the_recorder_is_stopped(self):
        # A hung recorder stop is killed by the parent watchdog; the score must already be saved.
        seen = []
        with self.temp() as tmp:
            result_path = Path(tmp) / "result.json"
            self.worker_fixture(tmp, on_record_stop=lambda: seen.append(json.loads(result_path.read_text())))
        self.assertEqual(seen[0]["verifier_score"], 0.5)
        self.assertEqual(seen[0]["status"], "evaluated")

    def test_a_settings_write_that_fails_midway_keeps_the_emulator_locked(self):
        def settings_reset(events, *args):
            raise subprocess.TimeoutExpired("adb shell su 0 tee", 15)

        with self.temp() as tmp:
            code, row, events = self.worker_fixture(tmp, settings_reset=settings_reset)
        self.assertEqual(code, 2)
        self.assertEqual(row["cleanup_status"], "unknown_after_initialization_failure")
        self.assertNotIn("initialize", events)

    def test_a_setup_failure_keeps_our_own_error_message(self):
        def settings_reset(events, *args):
            raise RuntimeError("Cannot read Markor's settings. Use a google_apis image.")

        with self.temp() as tmp:
            _, row, _ = self.worker_fixture(tmp, settings_reset=settings_reset)
        self.assertEqual(row["error_type"], "RuntimeError")
        self.assertIn("google_apis", row["error_message"])

    def test_a_foreign_exception_message_is_not_copied(self):
        # Third-party exceptions can carry request details; only the class name is kept.
        class ClientError(Exception):
            pass

        def settings_reset(events, *args):
            raise ClientError("https://host/?key=SECRET")

        with self.temp() as tmp:
            _, row, _ = self.worker_fixture(tmp, settings_reset=settings_reset)
        self.assertEqual(row["error_type"], "ClientError")
        self.assertNotIn("error_message", row)

    def test_a_kept_error_message_never_holds_a_credential(self):
        # A library can raise a plain RuntimeError too, so a key value in its text must be redacted.
        secret = "sk-test-credential-0123456789"

        def settings_reset(events, *args):
            raise RuntimeError(f"upstream refused key {secret} for this host")

        with patch.dict(os.environ, {"EXAMPLE_API_KEY": secret}), self.temp() as tmp:
            _, row, _ = self.worker_fixture(tmp, settings_reset=settings_reset)
        self.assertNotIn(secret, json.dumps(row))
        self.assertIn("upstream refused key [REDACTED]", row["error_message"])

    def test_a_short_configured_key_withholds_the_whole_message(self):
        # The configured key has no minimum length. Replacing a short value inside the text would garble
        # it, so a message that holds one is not kept at all; the error type still is.
        def settings_reset(events, *args):
            raise RuntimeError("upstream refused key k3y-9 for this host")

        with patch.dict(os.environ, {"EXAMPLE_GATEWAY_KEY": "k3y-9"}), self.temp() as tmp:
            _, row, _ = self.worker_fixture(
                tmp, settings_reset=settings_reset, api_key_env="EXAMPLE_GATEWAY_KEY"
            )
        self.assertNotIn("k3y-9", json.dumps(row))
        self.assertEqual(row["error_type"], "RuntimeError")
        self.assertNotIn("error_message", row)

    def test_a_short_flag_in_another_credential_like_variable_leaves_messages_intact(self):
        # Only the configured key is protected at any length; elsewhere short values are flags, not keys.
        message = "Cannot read Markor's settings 1 time. Use a google_apis image."

        def settings_reset(events, *args):
            raise RuntimeError(message)

        with patch.dict(os.environ, {"HF_HUB_DISABLE_IMPLICIT_TOKEN": "1"}), self.temp() as tmp:
            _, row, _ = self.worker_fixture(tmp, settings_reset=settings_reset)
        self.assertEqual(row["error_message"], message)

    def test_the_settings_reset_deadline_covers_every_adb_call_it_makes(self):
        # force-stop, cat, tee, cat and the rollback tee: five adb calls, each with its own timeout.
        self.assertGreater(runner.PHASE_SECONDS["reset_app_settings"], 5 * device.ADB_SHELL_TIMEOUT)

    def test_recording_failure_prevents_observation_and_model_but_cleans_up(self):
        with self.temp() as tmp:
            code, row, events = self.worker_fixture(tmp, recorder_starts=False)
        self.assertEqual(code, 0)
        self.assertNotIn("observe", events)
        self.assertNotIn("model", events)
        self.assertIn("cleanup", events)
        self.assertIsNone(row["verifier_score"])

    def test_a_failed_connect_or_environment_reset_keeps_the_emulator_locked(self):
        # Both can change device settings before they fail (connecting freezes the date), so the device
        # state is unknown: the worker must not report cleanup as unnecessary.
        for failure in ({"connect_fails": True}, {"reset_fails": True}):
            with self.subTest(failure=failure), self.temp() as tmp:
                code, row, events = self.worker_fixture(tmp, **failure)
            self.assertEqual(code, 2)
            self.assertEqual(row["cleanup_status"], "unknown_after_initialization_failure")
            self.assertNotIn("initialize", events)

    def test_partial_initialization_and_cleanup_failure_are_not_reusable(self):
        for failure in ({"initialization_fails": True}, {"cleanup_fails": True}):
            with self.subTest(failure=failure), self.temp() as tmp:
                code, row, events = self.worker_fixture(tmp, **failure)
            self.assertEqual(code, 2)
            self.assertNotIn(row["cleanup_status"], {"complete", "not_needed"})
            self.assertIn("close", events)

    def parent_fixture(
        self, tmp, *, interrupted=False, missing_video=False, scored=True, supervise_error=None
    ):
        args = self.args(
            "run",
            "--emulator-only",
            "--allow-task-data-reset",
            "--avd-name",
            "DisposableFixture",
            "--androidworld-revision",
            "a" * 40,
            "--output-dir",
            str(Path(tmp) / "results"),
            "--lock-dir",
            str(Path(tmp) / "locks"),
        )
        rows = make_plan(tasks=[TASKS[0]], trials=[1], phase="development")
        for row in rows:
            row.update(params={"synthetic": True}, params_sha256=runner.canonical_hash({"synthetic": True}))
        calls = []

        def fake_supervisor(command, run_dir, **kwargs):
            if supervise_error is not None:  # for example Ctrl-C while the parent waits for the worker
                raise supervise_error
            request = json.loads((run_dir / "request.json").read_text())
            calls.append(dict(request, _command=command, _env=kwargs.get("env")))
            if scored:
                result = dict(
                    request["row"],
                    status="evaluated",
                    verifier_score=0.5,
                    verifier_success=False,
                    agent_claimed_complete=True,
                    cleanup_status="complete",
                    recorder_stop_confirmed=True,
                    recording={"present": not missing_video},
                )
            else:  # Killed mid-episode: the worker never reached the verifier.
                result = dict(request["row"], status="running", recording={"present": not missing_video})
            runner.atomic_json(run_dir / "result.json", result)
            return {
                "exitcode": -1 if interrupted else 0,
                "timed_out": interrupted,
                "phase": "cleanup",
                "stop_reason": "phase_timeout" if interrupted else "completed",
            }

        policy = SimpleNamespace(preflight=lambda: {"api_key_configured": True})
        with (
            patch.object(runner, "policy_for", return_value=policy),
            patch.object(runner, "installed_tasks", return_value={}),
            patch.object(runner, "materialize", return_value=rows),
            patch.object(runner, "find_adb", return_value="fake"),
            patch.object(runner, "require_emulator", return_value="emulator-5554"),
            patch.object(runner, "find_avd_directory", return_value=Path(tmp)),
            patch.object(runner, "environment_metadata", return_value={"fixture": True}),
            patch.object(
                runner.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout="start stop")
            ),
            patch.object(runner, "supervise", side_effect=fake_supervisor),
            patch.object(
                runner, "recover_recording", side_effect=AssertionError("Do not replace intact video")
            ),
        ):
            result = runner.execute(args, rows)
        return result, calls

    def test_worker_is_launched_as_the_package_module_from_this_source(self):
        with self.temp() as tmp:
            _, calls = self.parent_fixture(tmp)
        command, env = calls[0]["_command"], calls[0]["_env"]
        self.assertEqual(command[:4], [sys.executable, "-B", "-m", "gui_agent"])
        self.assertEqual(env["PYTHONPATH"].split(os.pathsep)[0], str(ROOT / "src"))

    def test_parent_runs_selected_rows_once_and_preserves_pairs_and_ledger(self):
        with self.temp() as tmp:
            result, calls = self.parent_fixture(tmp)
            self.assertEqual(len(calls), 2)
            self.assertEqual(calls[0]["row"]["params"], calls[1]["row"]["params"])
            self.assertNotEqual(calls[0]["attempt_id"], calls[1]["attempt_id"])
            collection = next((Path(tmp) / "results").iterdir())
            events = [json.loads(line) for line in (collection / "attempts.jsonl").read_text().splitlines()]
            self.assertEqual(
                [event["event"] for event in events], ["started", "finished", "started", "finished"]
            )
            self.assertFalse(list((Path(tmp) / "locks").glob("*.lock")))
            self.assertTrue(result["metadata"]["benchmark_evaluated"])
            self.assertFalse(result["metadata"]["deliverables_complete"])

    def test_parent_quarantines_on_timeout_keeps_score_video_and_unstarted_rows(self):
        with self.temp() as tmp:
            result, calls = self.parent_fixture(tmp, interrupted=True)
            self.assertEqual(len(calls), 1)
            # The verifier already ran, so the attempt stays evaluated; the abort is recorded separately.
            self.assertEqual(result["rows"][0]["status"], "evaluated")
            self.assertTrue(result["rows"][0]["aborted"])
            self.assertEqual(result["rows"][0]["infrastructure_error"], "phase_timeout")
            self.assertEqual(result["rows"][0]["verifier_score"], 0.5)
            self.assertTrue(result["rows"][0]["recording"]["present"])
            self.assertEqual(result["rows"][1]["status"], "pending")
            lock = Path(result["metadata"]["quarantined_lock"])
            self.assertEqual(json.loads(lock.read_text())["state"], "quarantined")

    def test_parent_marks_unscored_interrupted_attempt_aborted(self):
        with self.temp() as tmp:
            result, calls = self.parent_fixture(tmp, interrupted=True, scored=False)
            self.assertEqual(len(calls), 1)
            self.assertEqual(result["rows"][0]["status"], "aborted")
            self.assertTrue(result["rows"][0]["aborted"])
            self.assertIsNone(result["rows"][0].get("verifier_score"))

    def test_an_exception_in_the_parent_quarantines_the_lock_and_propagates(self):
        # Ctrl-C is a BaseException, not an Exception. Ctrl-C or a crash while a worker runs leaves the
        # device in an unknown state: the lock must stay, quarantined, and the error must reach the caller.
        for error in (KeyboardInterrupt(), RuntimeError("fixture crash")):
            with self.subTest(error=type(error).__name__), self.temp() as tmp:
                with self.assertRaises(type(error)) as caught:
                    self.parent_fixture(tmp, supervise_error=error)
                self.assertIs(caught.exception, error)
                locks = list((Path(tmp) / "locks").glob("*.lock"))
                self.assertEqual(len(locks), 1, "the lock must stay, quarantined, not be released")
                lock = json.loads(locks[0].read_text())
                self.assertEqual((lock["state"], lock["reason"]), ("quarantined", type(error).__name__))
                # docs/setup.md sends the reader to the lock named in results.json and to the attempt record.
                (collection,) = (Path(tmp) / "results").iterdir()
                saved = json.loads((collection / "results.json").read_text())
                self.assertEqual(saved["metadata"]["quarantined_lock"], str(locks[0]))
                ledger = [
                    json.loads(line) for line in (collection / "attempts.jsonl").read_text().splitlines()
                ]
                self.assertEqual([event["event"] for event in ledger], ["started"])
                self.assertEqual(ledger[0]["attempt_id"], saved["rows"][0]["attempt_id"])

    def test_cli_rejects_policy_budget_shorter_than_one_worst_case_step(self):
        with self.temp() as tmp:
            target = Path(tmp) / "plan.json"
            code = cli.main(
                [
                    "plan",
                    "--tasks",
                    TASKS[0],
                    "--trials",
                    "1",
                    "--variants",
                    "baseline",
                    "--policy-seconds",
                    "100",
                    "--request-timeout",
                    "90",
                    "--plan-output",
                    str(target),
                ]
            )
            self.assertEqual(code, 1)
            self.assertFalse(target.exists())

    def test_phase_deadlines_are_frozen_configuration(self):
        config = runner.execution_config(self.args("plan"))
        self.assertEqual(
            (config["observe_seconds"], config["execute_seconds"], config["request_margin_seconds"]),
            (10.0, 15.0, 15.0),
        )
        calls = []

        class Monitor:
            def call(self, phase, timeout, function, *args):
                calls.append((phase, timeout))
                return function(*args)

        env = SimpleNamespace(observe=lambda: "observation", execute=lambda action: "done")
        monitored = runner.MonitoredEnvironment(env, Monitor(), observe_seconds=2.0, execute_seconds=3.0)
        monitored.observe()
        monitored.execute({"action_type": "wait"})
        self.assertEqual(calls, [("observe", 2.0), ("execute_action", 3.0)])

    def test_parent_stops_collection_when_recording_missing(self):
        with self.temp() as tmp:
            result, calls = self.parent_fixture(tmp, missing_video=True)
            self.assertEqual(len(calls), 1)
            self.assertEqual(result["metadata"]["stopped_reason"], "recording_unavailable")
            self.assertFalse(list((Path(tmp) / "locks").glob("*.lock")))

    def test_ambiguous_recorder_stop_requires_quarantine_even_after_cleanup(self):
        with self.temp() as tmp:
            code, row, events = self.worker_fixture(tmp, recorder_starts=False, recorder_stops=False)
        self.assertEqual(code, 2)
        self.assertEqual(row["cleanup_status"], "complete")
        self.assertFalse(row["recorder_stop_confirmed"])
        self.assertNotIn("model", events)

    def test_direct_worker_request_is_rejected_before_android_access(self):
        with self.temp() as tmp, patch.object(runner, "installed_tasks", side_effect=AssertionError):
            path = Path(tmp) / "request.json"
            runner.atomic_json(path, {"run_dir": tmp})
            self.assertEqual(cli.main(["_worker", str(path)]), 1)

    def test_manifest_changed_bytes_rejected_even_when_param_hash_updated(self):
        args = self.args("plan", "--phase", "final", "--androidworld-revision", "a" * 40)
        rows = make_plan(tasks=[TASKS[0]], trials=[1])
        for row in rows:
            row.update(params={"a": 1}, params_sha256=runner.canonical_hash({"a": 1}))
        with self.temp() as tmp:
            path = Path(tmp) / "freeze.json"
            runner.atomic_json(path, runner.freeze_document(args, rows))
            Path(str(path) + ".sha256").write_text(hashlib.sha256(path.read_bytes()).hexdigest())
            document = json.loads(path.read_text())
            for row in document["rows"]:
                row.update(params={"a": 2}, params_sha256=runner.canonical_hash({"a": 2}))
            runner.atomic_json(path, document)
            with self.assertRaisesRegex(ValueError, "byte hash"):
                runner.read_manifest(path, args, rows)

    def test_worker_authority_requires_live_parent_lock_and_matching_case(self):
        with self.temp() as tmp:
            root = Path(tmp)
            run_dir = root / "attempts" / "one"
            run_dir.mkdir(parents=True)
            args = self.args("plan", "--androidworld-revision", "a" * 40)
            rows = make_plan(tasks=[TASKS[0]], trials=[1], variants=["baseline"])
            rows[0].update(params={"fake": 1}, params_sha256=runner.canonical_hash({"fake": 1}))
            inputs = runner.freeze_document(args, rows)
            runner.atomic_json(root / "inputs.json", inputs)
            lock = {
                "state": "active",
                "owner_token": "fixture-token",
                "pid": os.getppid(),
                "serial": "emulator-5554",
            }
            lock_path = root / "fixture.lock"
            runner.atomic_json(lock_path, lock)
            request = {
                "run_dir": str(run_dir),
                "row": rows[0],
                "configuration": runner.execution_config(args),
                "inputs_sha256": runner.canonical_hash(inputs),
                "lock_path": str(lock_path),
                "lock_token": "fixture-token",
                "serial": "emulator-5554",
                "androidworld_revision": "a" * 40,
                "emulator_only": True,
                "allow_task_data_reset": True,
            }
            runner.verify_worker_authority(request)
            for field, value in (("state", "quarantined"), ("owner_token", "different"), ("pid", -1)):
                runner.atomic_json(lock_path, dict(lock, **{field: value}))
                with self.subTest(field=field), self.assertRaises(ValueError):
                    runner.verify_worker_authority(request)
            runner.atomic_json(lock_path, lock)
            request["row"] = dict(rows[0], params={"fake": 2})
            with self.assertRaisesRegex(ValueError, "case"):
                runner.verify_worker_authority(request)


class InstalledTasksTests(unittest.TestCase):
    """installed_tasks refuses any AndroidWorld that is not the reviewed, unmodified checkout.

    git and the android_world package are faked, so no emulator and no real checkout is touched.
    """

    SHA = "a" * 40
    LOCATION = TEST_TMP / "checkout" / "android_world"  # never created, only its path matters
    TASK = SimpleNamespace(app_names=("contacts",))

    def modules(self):
        """A fake android_world package with a registry that holds one task."""
        registry = ModuleType("android_world.registry")
        registry.TaskRegistry = lambda: SimpleNamespace(
            ANDROID_WORLD_FAMILY="android_world",
            get_registry=lambda family: {TASKS[0]: self.TASK} if family == "android_world" else {},
        )
        package = ModuleType("android_world")
        package.__file__ = str(self.LOCATION / "__init__.py")
        package.registry = registry
        return {"android_world": package, "android_world.registry": registry}

    def call(self, revision=SHA, *, head=SHA, head_code=0, status="", status_code=0, modules=None):
        """Run installed_tasks against the fakes; self.git keeps every git command it issued."""
        self.git = []

        def fake_git(command, **kwargs):
            self.git.append(command)
            if "rev-parse" in command:
                return SimpleNamespace(returncode=head_code, stdout=head + "\n")
            # Like real git, list untracked files unless told not to: only tracked changes count.
            untracked = "" if "--untracked-files=no" in command else "?? android_world.egg-info/\n"
            return SimpleNamespace(returncode=status_code, stdout=status + untracked)

        fakes = self.modules() if modules is None else modules
        with patch.dict(sys.modules, fakes), patch.object(runner.subprocess, "run", side_effect=fake_git):
            return runner.installed_tasks([TASKS[0]], revision)

    def test_a_clean_checkout_at_the_requested_commit_passes_even_with_untracked_files(self):
        self.assertEqual(self.call(), {TASKS[0]: self.TASK})
        # The checkout of the imported package is inspected, not the repository the command runs in.
        location = str(self.LOCATION.resolve())
        self.assertTrue(all(command[:3] == ["git", "-C", location] for command in self.git), self.git)
        self.assertGreaterEqual({command[3] for command in self.git}, {"rev-parse", "status"})

    def test_a_wrong_or_modified_checkout_is_refused(self):
        bad_sha = "exact --androidworld-revision SHA"
        cases = [
            # name, arguments of call(), expected exception, text its message must contain
            ("a branch name", {"revision": "main"}, ValueError, bad_sha),
            ("empty", {"revision": ""}, ValueError, bad_sha),
            ("missing", {"revision": None}, ValueError, bad_sha),
            ("39 digits", {"revision": "a" * 39}, ValueError, bad_sha),
            ("41 digits", {"revision": "a" * 41}, ValueError, bad_sha),
            ("upper case", {"revision": "A" * 40}, ValueError, bad_sha),
            ("not hexadecimal", {"revision": "g" * 40}, ValueError, bad_sha),
            ("trailing newline", {"revision": self.SHA + "\n"}, ValueError, bad_sha),
            ("another commit checked out", {"head": "b" * 40}, ValueError, "does not match"),
            ("git cannot read the checkout", {"head": "", "head_code": 128}, ValueError, "does not match"),
            (
                "tracked file modified",
                {"status": " M android_world/registry.py\n"},
                ValueError,
                "tracked changes",
            ),
            ("git status fails", {"status_code": 128}, ValueError, "tracked changes"),
            ("not installed", {"modules": {"android_world": None}}, RuntimeError, "prepared AndroidWorld"),
            (
                "installed without its registry",
                {"modules": {"android_world": ModuleType("android_world")}},
                RuntimeError,
                "prepared AndroidWorld",
            ),
        ]
        for name, kwargs, error, message in cases:
            with self.subTest(name), self.assertRaisesRegex(error, message):
                self.call(**kwargs)


class CliTests(unittest.TestCase):
    """The command line around the runner: option limits, freeze and the module entry point."""

    SHA = "a" * 40
    OPTIONS = ["--phase", "final", "--tasks", TASKS[0], "--trials", "1", "--androidworld-revision", SHA]

    def temp(self):
        return tempfile.TemporaryDirectory(dir=TEST_TMP)

    def options(self, **overrides):
        """The parsed defaults of `gui-agent plan`, with some values replaced afterwards."""
        args = cli.build_parser().parse_args(["plan"])
        vars(args).update(overrides)
        return args

    def test_validate_options_rejects_values_outside_their_range(self):
        nan, inf = float("nan"), float("inf")
        counts = ("max_steps", "max_model_requests", "max_ui_actions")
        seconds = (
            "policy_seconds",
            "attempt_seconds",
            "request_timeout",
            "request_margin_seconds",
            "observe_seconds",
            "execute_seconds",
        )
        cases = [
            *[({name: bad}, f"{name} must be 1..200") for name in counts for bad in (0, -1, 201)],
            *[
                ({name: bad}, f"{name} must be finite, positive and at most 3600")
                for name in seconds
                for bad in (0, -1, 3601, nan, inf, -inf)
            ],
            *[({"max_output_tokens": bad}, "max_output_tokens must be 1..65536") for bad in (0, -1, 65537)],
            *[({"temperature": bad}, "temperature must be between 0 and 2") for bad in (-0.1, 2.1, nan, inf)],
            # The attempt needs time for setup and teardown beyond the policy loop.
            ({"policy_seconds": 900, "attempt_seconds": 900}, "Attempt deadline"),
            ({"policy_seconds": 900, "attempt_seconds": 899}, "Attempt deadline"),
            # observe 10 + request 60 + margin 15 + execute 15 = 100 s: no budget left for the agent.
            ({"policy_seconds": 100, "attempt_seconds": 200, "request_timeout": 60}, "worst-case step"),
        ]
        for overrides, message in cases:
            with self.subTest(overrides=overrides), self.assertRaisesRegex(ValueError, message):
                cli.validate_options(self.options(**overrides))

    def test_validate_options_accepts_the_edges_of_every_range(self):
        for overrides in (
            {},
            {"max_steps": 1, "max_model_requests": 1, "max_ui_actions": 1},
            {"max_steps": 200, "max_model_requests": 200, "max_ui_actions": 200},
            {"max_output_tokens": 1},
            {"max_output_tokens": 65536},
            {"temperature": 0.0},  # greedy decoding must stay possible
            {"temperature": 2.0},
            {"attempt_seconds": 3600.0},
            {"policy_seconds": 101, "attempt_seconds": 200, "request_timeout": 60},
        ):
            with self.subTest(overrides=overrides):
                cli.validate_options(self.options(**overrides))

    def test_freeze_writes_a_manifest_and_sidecar_that_a_later_run_accepts(self):
        task = SimpleNamespace(generate_random_params=lambda: {"name": "Ada"})
        numpy = SimpleNamespace(random=SimpleNamespace(seed=lambda seed: None))
        with self.temp() as tmp:
            target = Path(tmp) / "frozen.json"
            printed = io.StringIO()
            with (
                patch.object(runner, "installed_tasks", return_value={TASKS[0]: task}) as installed,
                patch.dict(sys.modules, {"numpy": numpy}),
                contextlib.redirect_stdout(printed),
            ):
                code = cli.main(["freeze", str(target), *self.OPTIONS])
            self.assertEqual(code, 0)
            installed.assert_called_once_with([TASKS[0]], self.SHA)
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            self.assertEqual(Path(str(target) + ".sha256").read_text(encoding="utf-8"), digest + "\n")
            self.assertIn(digest, printed.getvalue())
            # `run --manifest` accepts the pair: sidecar digest, frozen code and settings, materialized rows.
            args = cli.build_parser().parse_args(["plan", *self.OPTIONS])
            runner.resolve_provider(args)
            selected = make_plan(
                args.model,
                tasks=args.tasks,
                trials=args.trials,
                variants=args.variants,
                phase=args.phase,
                provider=args.provider,
            )
            accepted = runner.read_manifest(target, args, selected)
            self.assertEqual([row["params"] for row in accepted], [{"name": "Ada"}] * 2)

    def test_freeze_refuses_to_overwrite_a_frozen_manifest_or_its_sidecar(self):
        for suffix in ("", ".sha256"):
            with self.subTest(existing=suffix or "manifest"), self.temp() as tmp:
                target = Path(tmp) / "frozen.json"
                kept = Path(str(target) + suffix)
                kept.write_text("keep\n", encoding="utf-8")
                errors = io.StringIO()
                with (
                    patch.object(runner, "installed_tasks", side_effect=AssertionError("refuse first")),
                    contextlib.redirect_stderr(errors),
                ):
                    code = cli.main(["freeze", str(target), *self.OPTIONS])
                self.assertEqual(code, 1)
                self.assertIn("overwrite", errors.getvalue())
                self.assertEqual(kept.read_text(encoding="utf-8"), "keep\n")
                self.assertEqual([path.name for path in Path(tmp).iterdir()], [kept.name])

    def test_the_module_entry_point_prints_the_command_overview(self):
        # `run` starts every worker as `python -m gui_agent`, yet no other test launches that entry point.
        # Python 3.14 colours argparse help under FORCE_COLOR even into a pipe, so colour is switched off.
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHON_COLORS="0", NO_COLOR="1")
        with self.temp() as tmp:
            done = subprocess.run(
                [sys.executable, "-B", "-m", "gui_agent", "--help"],
                capture_output=True,
                text=True,
                timeout=60,
                cwd=tmp,  # a developer's ./.env is not there to be read
                env=env,
            )
        self.assertEqual(done.returncode, 0, msg=done.stderr)
        self.assertIn("usage: gui-agent", done.stdout)
        for command in ("plan", "freeze", "run", "report", "doctor"):
            self.assertIn(command, done.stdout)
        self.assertNotIn("_worker", done.stdout)  # the internal command is not advertised


class WatchdogIntegrationTests(unittest.TestCase):
    """Real run_worker in a child process under the real supervise() watchdog."""

    CHILD = ROOT / "tests" / "worker_child_fixture.py"

    def run_child(self, overrides, behavior, step_seconds, attempt_seconds):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            run_dir = Path(tmp)
            config = runner.execution_config(cli.build_parser().parse_args(["plan"]))
            config.update(overrides)
            row = make_plan(tasks=[TASKS[0]], trials=[1], variants=["baseline"], phase="development")[0]
            row["params"] = {"synthetic": True}
            request = {
                "run_dir": str(run_dir),
                "row": row,
                "configuration": config,
                "attempt_id": "watchdog-test",
                "adb": "fake",
                "serial": "emulator-5554",
                "console_port": 5554,
                "avd_name": "DisposableFixture",
                "avd_directory": str(run_dir),
                "androidworld_revision": "a" * 40,
            }
            request_path = run_dir / "request.json"
            runner.atomic_json(request_path, request)
            watchdog = runner.supervise(
                [
                    sys.executable,
                    "-B",
                    str(self.CHILD),
                    str(ROOT / "src"),
                    str(request_path),
                    behavior,
                    str(step_seconds),
                ],
                run_dir,
                attempt_seconds=attempt_seconds,
                policy_seconds=config["policy_seconds"],
            )
            result = json.loads((run_dir / "result.json").read_text(encoding="utf-8"))
        return watchdog, result

    def test_slow_episode_stops_gracefully_before_watchdog_and_is_scored(self):
        # Each phase keeps >= 1 s of slack for slow CI disks (checkpoints are fsynced);
        # the agent's soft budget is 6 - (1 + 1 + 1 + 1) = 2 s, far inside the 6 s watchdog.
        watchdog, result = self.run_child(
            {
                "policy_seconds": 6.0,
                "request_timeout": 1.0,
                "observe_seconds": 1.0,
                "execute_seconds": 1.0,
                "request_margin_seconds": 1.0,
            },
            "slow_ok",
            0.25,
            attempt_seconds=15.0,
        )
        self.assertEqual(watchdog["stop_reason"], "completed", watchdog)
        self.assertEqual(result["stop_reason"], "episode_time_budget")
        self.assertEqual(result["status"], "evaluated")
        self.assertEqual(result["verifier_score"], 0.0)

    def test_provider_timeout_is_an_agent_error_not_an_abort(self):
        # The provider "times out" after 0.6 s (> 0.5 s request timeout), well inside the
        # 2.0 s request phase deadline, so it must surface as an agent error, not an abort.
        watchdog, result = self.run_child(
            {
                "policy_seconds": 8.0,
                "request_timeout": 0.5,
                "observe_seconds": 1.0,
                "execute_seconds": 1.0,
                "request_margin_seconds": 1.5,
            },
            "timeout_error",
            0.6,
            attempt_seconds=15.0,
        )
        self.assertEqual(watchdog["stop_reason"], "completed", watchdog)
        self.assertEqual(result["stop_reason"], "error_budget")
        self.assertEqual(result["errors"], 3)
        self.assertEqual(result["status"], "evaluated")


if __name__ == "__main__":
    unittest.main()
