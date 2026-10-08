"""Every provider key variable in PRESETS must be listed in .env.example."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from gui_agent.providers.presets import PRESETS


class EnvExampleTest(unittest.TestCase):
    def test_every_key_variable_is_in_the_template(self):
        lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
        for name, preset in PRESETS.items():
            if preset.key_env is None:
                continue
            with self.subTest(provider=name):
                self.assertIn(f"{preset.key_env}=", [line.strip() for line in lines])


if __name__ == "__main__":
    unittest.main()
