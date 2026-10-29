"""Child process for watchdog tests: the real run_worker with fake Android and model.

Usage: python worker_child_fixture.py SRC_DIR REQUEST_PATH BEHAVIOR STEP_SECONDS

BEHAVIOR is "slow_ok" (each model call succeeds after STEP_SECONDS) or
"timeout_error" (each model call raises a provider timeout after STEP_SECONDS).
No emulator, network or third-party package is touched.
"""

import sys
import time
import types

src_dir, request_path, behavior, step_seconds = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
sys.path.insert(0, src_dir)

from gui_agent import runner  # noqa: E402
from gui_agent.agent import Observation  # noqa: E402
from gui_agent.providers import ProviderResponseError  # noqa: E402


class FakeEnv:
    def reset(self, **kwargs):
        pass

    def close(self):
        pass


class FakeTask:
    app_names = ("contacts",)
    initialized = False
    goal = "Synthetic contact goal"

    def __init__(self, params):
        pass

    def initialize_task(self, env):
        self.initialized = True

    def tear_down(self, env):
        self.initialized = False


class FakeAdapter:
    """Each observation differs, so the no-progress guard never fires."""

    def __init__(self, env, task, **options):
        self.count = 0

    def observe(self):
        self.count += 1
        return Observation([{"text": f"screen {self.count}", "enabled": True}], 100, 100)

    def execute(self, action):
        return {"submitted_to_environment": True}

    def verify(self):
        return 0.0


class SlowPolicy:
    def preflight(self):
        return {"api_key_configured": True, "inference_tested": False}

    def decide(self, *args):
        time.sleep(step_seconds)
        if behavior == "timeout_error":
            raise ProviderResponseError("Provider transport failed or timed out.", {"request_count": 1})
        return {"action_type": "wait"}, {"request_count": 1}


class FakeRecorder:
    def __init__(self, adb, serial, run_dir, avd_directory):
        self.started = self.start_attempted = self.stop_acknowledged = False
        self.output_path = run_dir
        self.file_name = "fixture.webm"
        self.avd_directory = avd_directory

    def start(self):
        self.start_attempted = self.started = True

    def stop(self):
        self.stop_acknowledged = True
        return {"present": True, "visual_review": "pending", "fixture": True}


def stub_module(name, **attributes):
    module = types.ModuleType(name)
    module.__dict__.update(attributes)
    return module


sys.modules["numpy"] = stub_module("numpy", random=types.SimpleNamespace(seed=lambda seed: None))
launcher = types.SimpleNamespace(load_and_setup_env=lambda **kwargs: FakeEnv())
sys.modules["android_world"] = stub_module("android_world")
sys.modules["android_world.env"] = stub_module("android_world.env", env_launcher=launcher)
sys.modules["gui_agent.android_env"] = stub_module(
    "gui_agent.android_env", AndroidWorldEnvironment=FakeAdapter
)
runner.verify_worker_authority = lambda request: None
runner.require_emulator = lambda *args, **kwargs: "emulator-5554"
runner.installed_tasks = lambda names, revision: {names[0]: FakeTask}
runner.policy_for = lambda config, variant: SlowPolicy()
runner.Recorder = FakeRecorder

sys.exit(runner.run_worker(request_path))
