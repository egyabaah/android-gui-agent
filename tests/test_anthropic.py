"""Anthropic Messages transport with a fake SDK client (no network, no SDK needed)."""

import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from gui_agent.agent import Observation
from gui_agent.policy import action_schema, create_policy
from gui_agent.providers import ProviderResponseError

OBS = Observation(
    [{"text": "Create", "clickable": True, "enabled": True}],
    image_bytes=b"\x89PNG\r\nfixture",
    image_format="png",
)
ACTION = {key: None for key in action_schema()["properties"]} | {"action_type": "click", "index": 0}
KEYS = {"ANTHROPIC_API_KEY": "secret-key", "OPENCODE_API_KEY": "secret-key"}


class Dumpable(SimpleNamespace):
    def model_dump(self, mode="python", exclude_none=False):
        return {key: value for key, value in vars(self).items() if value is not None or not exclude_none}


def response(*blocks, stop_reason="end_turn", model="claude-opus-5-5", **extra):
    usage = Dumpable(input_tokens=11, output_tokens=7, cache_read_input_tokens=None)
    return SimpleNamespace(
        id="msg_1", model=model, stop_reason=stop_reason, content=list(blocks), usage=usage, **extra
    )


def text(value):
    return SimpleNamespace(type="text", text=value)


def system_text(sent):
    """The system prompt as text, whether sent as a string or as cache-marked blocks."""
    system = sent["system"]
    return system if isinstance(system, str) else "".join(block["text"] for block in system)


# Two earlier steps as GuiAgent passes them: the transcript replays each answer as an assistant turn.
HISTORY = [
    {
        "step": 1,
        "observation_id": "a",
        "observation_text": "[0] text=Home",
        "answer": '{"n": 1}',
        "result": {"r": 1},
    },
    {
        "step": 2,
        "observation_id": "b",
        "observation_text": "[0] text=Create",
        "answer": '{"n": 2}',
        "result": {"r": 2},
    },
]


class StatusError(Exception):
    status_code, request_id = 529, "req_1"
    body = {"error": {"type": "overloaded_error", "message": "echo secret-key"}}


class FakeClient:
    def __init__(self, result):
        self.result, self.calls = result, []
        self.messages = SimpleNamespace(create=self.create)

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class AnthropicTests(unittest.TestCase):
    def decide(self, client, provider="anthropic", history=(), **options):
        policy = create_policy(provider, options.pop("model", "claude-opus-5-5"), **options)
        with (
            patch.dict("os.environ", KEYS),
            patch("gui_agent.providers.anthropic_messages._make_client", return_value=client) as make,
        ):
            result = policy.decide("Goal", OBS, list(history))
        return result, make

    def test_structured_output_request_carries_image_effort_and_no_fallback(self):
        thinking = SimpleNamespace(type="thinking", thinking="...")
        client = FakeClient(response(thinking, text(json.dumps(ACTION))))
        (decision, metadata), make = self.decide(client, reasoning_effort="low", max_output_tokens=3000)
        sent = client.calls[0]
        self.assertEqual(decision, {"action_type": "click", "index": 0})
        self.assertEqual((sent["model"], sent["max_tokens"]), ("claude-opus-5-5", 3000))
        self.assertIn("one validated JSON action", system_text(sent))
        self.assertNotIn("JSON Schema", system_text(sent))
        image, prompt = sent["messages"][0]["content"]  # image first, as Anthropic recommends
        self.assertEqual(
            image["source"], {"type": "base64", "media_type": "image/png", "data": "iVBORw0KZml4dHVyZQ=="}
        )
        self.assertEqual(json.loads(prompt["text"])["goal"], "Goal")
        self.assertEqual(
            sent["output_config"],
            {"format": {"type": "json_schema", "schema": action_schema()}, "effort": "low"},
        )
        for absent in ("fallbacks", "tool_choice", "tools", "thinking", "temperature"):
            self.assertNotIn(absent, sent)
        self.assertEqual(make.call_args.args, ("secret-key", "https://api.anthropic.com", 60))
        self.assertEqual(
            (
                metadata["actual_model"],
                metadata["response_id"],
                metadata["request_count"],
                metadata["stop_reason"],
            ),
            ("claude-opus-5-5", "msg_1", 1, "end_turn"),
        )
        self.assertEqual(metadata["usage"], {"input_tokens": 11, "output_tokens": 7})

    def test_the_transcript_is_replayed_and_its_stable_prefix_is_cache_marked(self):
        usage = Dumpable(input_tokens=5, output_tokens=7, cache_read_input_tokens=900)
        reply = SimpleNamespace(
            id="msg_1",
            model="claude-opus-5-5",
            stop_reason="end_turn",
            content=[text(json.dumps(ACTION))],
            usage=usage,
        )
        client = FakeClient(reply)
        (_, metadata), _ = self.decide(client, history=HISTORY)
        sent = client.calls[0]
        self.assertEqual(sent["system"][-1]["cache_control"], {"type": "ephemeral"})
        roles = [turn["role"] for turn in sent["messages"]]
        self.assertEqual(roles, ["user", "assistant", "user", "assistant", "user"])
        first = json.loads(sent["messages"][0]["content"][0]["text"])
        self.assertEqual(
            (first["goal"], first["step"], first["observation_text"]), ("Goal", 1, "[0] text=Home")
        )
        second = json.loads(sent["messages"][2]["content"][0]["text"])
        self.assertEqual(second["previous_action_result"], {"r": 1})
        self.assertNotIn("goal", second)
        self.assertEqual(sent["messages"][1]["content"], [{"type": "text", "text": '{"n": 1}'}])
        # Only the last answer carries the mark: it ends the prefix every later request repeats.
        self.assertEqual(sent["messages"][3]["content"][-1]["cache_control"], {"type": "ephemeral"})
        self.assertNotIn("cache_control", sent["messages"][1]["content"][-1])
        image, current = sent["messages"][4]["content"]  # the screenshot only on the current turn
        self.assertEqual(image["type"], "image")
        self.assertEqual(json.loads(current["text"])["previous_action_result"], {"r": 2})
        self.assertEqual(metadata["cached_input_tokens"], 900)

    def test_compatible_endpoints_get_no_cache_marks(self):
        call = SimpleNamespace(type="tool_use", name="gui_action", input=ACTION)
        client = FakeClient(response(call, stop_reason="tool_use", model="kimi-k3"))
        self.decide(client, provider="opencode", model="kimi-k3", history=HISTORY)
        sent = client.calls[0]
        self.assertIsInstance(sent["system"], str)
        self.assertNotIn("cache_control", json.dumps(sent["messages"]))

    def test_compatible_endpoint_uses_one_forced_tool_call(self):
        call = SimpleNamespace(type="tool_use", name="gui_action", input=ACTION)
        client = FakeClient(response(call, stop_reason="tool_use", model="kimi-k3"))
        (decision, _), make = self.decide(client, provider="opencode", model="kimi-k3")
        sent = client.calls[0]
        self.assertEqual(decision, {"action_type": "click", "index": 0})
        self.assertEqual(sent["tool_choice"], {"type": "tool", "name": "gui_action"})
        self.assertEqual(
            [(tool["name"], tool["input_schema"]) for tool in sent["tools"]],
            [("gui_action", action_schema())],
        )
        self.assertNotIn("output_config", sent)
        self.assertEqual(make.call_args.args[1], "https://opencode.ai/zen/go")

    def test_tool_mode_needs_exactly_one_call_of_the_action_tool(self):
        call = SimpleNamespace(type="tool_use", name="gui_action", input=ACTION)
        other = SimpleNamespace(type="tool_use", name="other_tool", input=ACTION)
        for name, blocks in (
            ("other tool", [other]),
            ("two calls", [call, call]),
            ("other first", [other, call]),
        ):
            reply = response(*blocks, stop_reason="tool_use", model="kimi-k3")
            with self.subTest(name):
                with self.assertRaisesRegex(ProviderResponseError, "action tool") as caught:
                    self.decide(FakeClient(reply), provider="opencode", model="kimi-k3")
                metadata = caught.exception.metadata
                self.assertEqual(metadata["request_count"], 1)
                self.assertEqual(metadata["tool_call_names"], [block.name for block in blocks])

    def test_prompt_mode_carries_the_schema_in_the_system_prompt(self):
        client = FakeClient(response(text("Sure:\n```json\n" + json.dumps(ACTION) + "\n```")))
        (decision, _), _ = self.decide(client, structured_mode="prompt")
        self.assertEqual(decision, {"action_type": "click", "index": 0})
        self.assertIn("JSON Schema", system_text(client.calls[0]))
        self.assertNotIn("output_config", client.calls[0])

    def test_refusal_is_an_error_that_keeps_the_stop_details(self):
        details = Dumpable(type="refusal", category="cyber", explanation=None)
        with self.assertRaisesRegex(ProviderResponseError, "refused") as caught:
            self.decide(FakeClient(response(text("{}"), stop_reason="refusal", stop_details=details)))
        metadata = caught.exception.metadata
        self.assertEqual((metadata["request_count"], metadata["stop_reason"]), (1, "refusal"))
        self.assertEqual(metadata["stop_details"], {"type": "refusal", "category": "cyber"})

    def test_truncated_output_is_incomplete_and_kept_as_evidence(self):
        with self.assertRaisesRegex(ProviderResponseError, "incomplete") as caught:
            self.decide(FakeClient(response(text('{"action'), stop_reason="max_tokens")))
        self.assertEqual(
            (caught.exception.metadata["stop_reason"], caught.exception.metadata["raw_output"]),
            ("max_tokens", '{"action'),
        )

    def test_cache_counters_survive_a_rejected_reply(self):
        # A reply the harness refuses was still billed: its usage stays in the error metadata, and
        # cached_input_tokens counts cache reads only, never the tokens written to the cache.
        usage = Dumpable(
            input_tokens=5, output_tokens=7, cache_creation_input_tokens=300, cache_read_input_tokens=900
        )
        for reply in (text('{"action'), text('{"action_type": "fly"}')):
            stop = "max_tokens" if reply.text == '{"action' else "end_turn"
            client = FakeClient(
                SimpleNamespace(
                    id="msg_1", model="claude-opus-5-5", stop_reason=stop, content=[reply], usage=usage
                )
            )
            with self.subTest(stop=stop), self.assertRaises(ProviderResponseError) as caught:
                self.decide(client, history=HISTORY)
            metadata = caught.exception.metadata
            self.assertEqual(metadata["usage"]["cache_creation_input_tokens"], 300)
            self.assertEqual(metadata["cached_input_tokens"], 900)
            self.assertNotIn("secret-key", json.dumps(metadata))
        # A reply that names no cache counter leaves the count unknown, not 0.
        with self.assertRaises(ProviderResponseError) as caught:
            self.decide(FakeClient(response(text('{"action'), stop_reason="max_tokens")))
        self.assertIsNone(caught.exception.metadata["cached_input_tokens"])

    def test_the_anthropic_preset_marks_the_cache_also_at_a_custom_base_url(self):
        # The contract: provider anthropic means the Anthropic API, wherever --base-url points it; an
        # endpoint that may reject cache_control uses the anthropic-compatible preset (no marks).
        client = FakeClient(response(text(json.dumps(ACTION))))
        _, make = self.decide(client, base_url="https://gateway.example", history=HISTORY)
        self.assertEqual(make.call_args.args[1], "https://gateway.example")
        self.assertEqual(client.calls[0]["system"][-1]["cache_control"], {"type": "ephemeral"})

    def test_sdk_errors_are_sanitized_and_never_retried(self):
        client = FakeClient(StatusError("overloaded for secret-key"))
        with self.assertRaisesRegex(ProviderResponseError, "request failed") as caught:
            self.decide(client)
        metadata = caught.exception.metadata
        self.assertEqual(
            (
                metadata["http_status"],
                metadata["request_id"],
                metadata["request_count"],
                metadata["error_type"],
            ),
            (529, "req_1", 1, "StatusError"),
        )
        self.assertIn("overloaded_error", metadata["raw_output"])
        self.assertNotIn("secret-key", json.dumps(metadata))
        self.assertEqual(len(client.calls), 1)

    def test_sdk_client_sends_one_request_with_only_the_configured_key(self):
        built = []
        sdk = SimpleNamespace(
            omit=object(),
            DefaultHttpxClient=lambda **kwargs: ("http_client", kwargs),
            Anthropic=lambda **kwargs: built.append(kwargs) or FakeClient(response(text(json.dumps(ACTION)))),
        )
        keyed = create_policy("anthropic", "claude-opus-5-5", timeout=42)
        keyless = create_policy(
            "anthropic-compatible",
            "claude-opus-5-5",
            base_url="http://localhost:9",
            structured_mode="json_schema",
        )
        with patch.dict("os.environ", KEYS), patch.dict(sys.modules, {"anthropic": sdk}):
            keyed.decide("Goal", OBS, [])
            keyless.decide("Goal", OBS, [])
        common = {"max_retries": 0, "http_client": ("http_client", {"follow_redirects": False})}
        self.assertEqual(
            built[0],
            {
                "api_key": "secret-key",
                "base_url": "https://api.anthropic.com",
                "timeout": 42,
                "default_headers": {},
                **common,
            },
        )
        # Keyless endpoints get an explicit empty key, so the SDK never discovers ANTHROPIC_* credentials.
        self.assertEqual(
            built[1],
            {
                "api_key": "",
                "base_url": "http://localhost:9",
                "timeout": 60,
                "default_headers": {"X-Api-Key": sdk.omit},
                **common,
            },
        )

    def test_missing_sdk_names_the_install_extra(self):
        policy = create_policy("anthropic", "claude-opus-5-5")
        with patch.dict("os.environ", KEYS), patch.dict(sys.modules, {"anthropic": None}):
            with self.assertRaisesRegex(ProviderResponseError, r"gui-agent\[anthropic\]"):
                policy.decide("Goal", OBS, [])


if __name__ == "__main__":
    unittest.main()
