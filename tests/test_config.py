"""Provider presets, .env loading and CLI provider resolution (no network)."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parent)
)  # so "python -m unittest tests.<module>" finds support
from support import ROOT, TEST_TMP

sys.path.insert(0, str(ROOT / "src"))
from gui_agent import cli, runner
from gui_agent.dotenv import load_dotenv
from gui_agent.providers.presets import PRESETS, PROTOCOLS, STRUCTURED_MODES
from gui_agent.tasks import make_plan


class PresetTests(unittest.TestCase):
    def test_every_preset_names_a_transport_and_a_documented_key(self):
        example = (ROOT / ".env.example").read_text(encoding="utf-8")
        for name, preset in PRESETS.items():
            with self.subTest(preset=name):
                self.assertIn(preset.protocol, PROTOCOLS)
                self.assertIn(preset.structured_mode, STRUCTURED_MODES)
                if preset.key_env:
                    self.assertIn(preset.key_env + "=", example)
        self.assertLessEqual(
            {
                "openai",
                "anthropic",
                "gemini",
                "openrouter",
                "deepseek",
                "opencode",
                "vllm",
                "lmstudio",
                "ollama",
            },
            set(PRESETS),
        )


class DotenvTests(unittest.TestCase):
    def test_loads_values_without_overriding_the_real_environment(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            path = Path(tmp) / ".env"
            path.write_text(
                "# comment\n\nexport A_KEY=one\nB_KEY=\"two words\"\nC_KEY='three'\n"
                "D_KEY=four # note\nnot a pair\nREAL=from-file\n",
                encoding="utf-8",
            )
            environ = {"REAL": "from-shell"}
            loaded = load_dotenv(path, environ)
        self.assertEqual(
            environ,
            {"A_KEY": "one", "B_KEY": "two words", "C_KEY": "three", "D_KEY": "four", "REAL": "from-shell"},
        )
        self.assertEqual(sorted(loaded), ["A_KEY", "B_KEY", "C_KEY", "D_KEY"])

    def test_bom_and_quoted_value_with_comment(self):
        # Windows Notepad writes a UTF-8 BOM; it must not hide the first key.
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            path = Path(tmp) / ".env"
            path.write_bytes(b"\xef\xbb\xbfFIRST=1\nQ=\"a b\" # c\nS='x y'  # d\n")
            environ = {}
            loaded = load_dotenv(path, environ)
        self.assertEqual(loaded, ["FIRST", "Q", "S"])
        self.assertEqual(environ, {"FIRST": "1", "Q": "a b", "S": "x y"})

    def test_missing_file_is_not_an_error(self):
        environ = {}
        self.assertEqual(load_dotenv(TEST_TMP / "absent.env", environ), [])
        self.assertEqual(environ, {})


class ProviderResolutionTests(unittest.TestCase):
    def parse(self, *argv):
        args = cli.build_parser().parse_args(["plan", *argv])
        runner.resolve_provider(args)
        return args

    def test_preset_values_are_resolved_into_the_frozen_configuration(self):
        args = self.parse("--provider", "deepseek", "--model", "deepseek-chat")
        config = runner.execution_config(args)
        self.assertEqual(config["base_url"], "https://api.deepseek.com")
        self.assertEqual(config["api_key_env"], "DEEPSEEK_API_KEY")
        self.assertEqual(config["structured_mode"], "json_object")
        self.assertTrue(config["text_only"])
        for field in ("reasoning_effort", "max_output_tokens", "temperature"):
            self.assertIn(field, config)

    def test_explicit_flags_win_over_the_preset(self):
        args = self.parse(
            "--provider",
            "openrouter",
            "--model",
            "x/y",
            "--base-url",
            "http://localhost:9/v1",
            "--api-key-env",
            "MY_KEY",
            "--structured-mode",
            "prompt",
        )
        self.assertEqual(
            (args.base_url, args.api_key_env, args.structured_mode),
            ("http://localhost:9/v1", "MY_KEY", "prompt"),
        )

    def test_structured_mode_must_be_one_the_transport_enforces(self):
        for provider, mode in (
            ("openai", "prompt"),
            ("ollama", "json_object"),
            ("anthropic", "json_object"),
            ("deepseek", "tool"),
        ):
            with (
                self.subTest(provider=provider, mode=mode),
                self.assertRaisesRegex(ValueError, "structured mode"),
            ):
                self.parse("--provider", provider, "--structured-mode", mode)
        self.assertEqual(
            self.parse("--provider", "anthropic", "--structured-mode", "tool").structured_mode, "tool"
        )

    def test_options_a_transport_would_silently_ignore_are_rejected(self):
        for provider, option in (
            ("openai", ("--temperature", "0.2")),
            ("vllm", ("--reasoning-effort", "low")),
            ("ollama", ("--reasoning-effort", "low")),
            # Ollama's native API takes no key: a configured one would be frozen but never sent.
            ("ollama", ("--api-key-env", "OLLAMA_API_KEY")),
        ):
            with (
                self.subTest(provider=provider, option=option),
                self.assertRaisesRegex(ValueError, option[0][2:]),
            ):
                runner.policy_for(
                    runner.execution_config(self.parse("--provider", provider, *option)), "baseline"
                )
        args = self.parse("--provider", "anthropic", "--reasoning-effort", "low", "--temperature", "1")
        self.assertEqual(
            runner.policy_for(runner.execution_config(args), "baseline").backend.reasoning_effort, "low"
        )

    def test_generic_endpoint_requires_a_base_url(self):
        with self.assertRaisesRegex(ValueError, "--base-url"):
            self.parse("--provider", "openai-compatible", "--model", "m")

    def test_the_project_model_is_the_default(self):
        # Felix chose Claude Haiku 5.5 through the Anthropic API on 7 Oct 2026.
        clean = {key: value for key, value in os.environ.items() if not key.startswith("GUI_AGENT_")}
        with patch.dict(os.environ, clean, clear=True):
            args = self.parse()
        self.assertEqual((args.provider, args.model), ("anthropic", "claude-haiku-5-5"))
        self.assertEqual(runner.execution_config(args)["base_url"], "https://api.anthropic.com")
        # Plans built in code (not through the CLI) name the same model.
        row = make_plan()[0]
        self.assertEqual((row["provider"], row["requested_model"]), ("anthropic", "claude-haiku-5-5"))

    def test_provider_model_and_url_defaults_come_from_the_environment(self):
        env = {
            "GUI_AGENT_PROVIDER": "vllm",
            "GUI_AGENT_MODEL": "qwen3.8-27b",
            "GUI_AGENT_BASE_URL": "http://192.0.2.1:8000/v1",
        }
        with patch.dict(os.environ, env):
            args = self.parse()
        self.assertEqual(
            (args.provider, args.model, args.base_url), ("vllm", "qwen3.8-27b", "http://192.0.2.1:8000/v1")
        )


if __name__ == "__main__":
    unittest.main()
