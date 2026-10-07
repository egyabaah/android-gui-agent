"""The Anthropic transport through the real SDK against a mock HTTP transport (no network).

Skipped unless the optional SDK is installed: pip install -e '.[anthropic]'.
"""

import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from gui_agent.agent import Observation
from gui_agent.policy import action_schema, create_policy
from gui_agent.providers import ProviderResponseError

try:
    import anthropic
    import httpx2
except ImportError:
    anthropic = httpx2 = None

OBS = Observation(
    [{"text": "Create", "clickable": True, "enabled": True}], image_bytes=b"png", image_format="png"
)
ACTION = {key: None for key in action_schema()["properties"]} | {"action_type": "click", "index": 0}
# Credentials the SDK would discover on its own; none may reach the wire unless configured.
AMBIENT = {"ANTHROPIC_API_KEY": "configured-key", "ANTHROPIC_AUTH_TOKEN": "ambient-token"}


def message(content, stop_reason="end_turn"):
    return {
        "id": "msg_wire",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-5",
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 5, "output_tokens": 3},
    }


@unittest.skipIf(anthropic is None, "optional anthropic SDK is not installed")
class AnthropicWireTests(unittest.TestCase):
    def exchange(self, reply, provider="anthropic", **options):
        requests = []

        def handler(request):
            requests.append(request)
            return reply(request)

        sdk_client = anthropic.DefaultHttpxClient
        policy = create_policy(provider, options.pop("model", "claude-opus-5-5"), timeout=42, **options)
        with (
            # Drop real ANTHROPIC_* variables but keep the rest (Windows needs USERPROFILE for Path.home()).
            patch.dict(
                os.environ,
                {k: v for k, v in os.environ.items() if not k.startswith("ANTHROPIC_")} | AMBIENT,
                clear=True,
            ),
            patch.object(
                anthropic,
                "DefaultHttpxClient",
                lambda **kw: sdk_client(transport=httpx2.MockTransport(handler), **kw),
            ),
        ):
            try:
                outcome = policy.decide("Goal", OBS, [])
            except ProviderResponseError as exc:
                outcome = exc
        return outcome, requests

    def test_messages_request_on_the_wire(self):
        reply = message([{"type": "text", "text": json.dumps(ACTION)}])
        (decision, metadata), requests = self.exchange(
            lambda request: httpx2.Response(200, json=reply), reasoning_effort="low"
        )
        (request,) = requests
        sent = json.loads(request.content)
        self.assertEqual(decision, {"action_type": "click", "index": 0})
        self.assertEqual(str(request.url), "https://api.anthropic.com/v1/messages")
        self.assertEqual(request.headers["x-api-key"], "configured-key")
        self.assertNotIn("authorization", request.headers)
        self.assertEqual(request.extensions["timeout"]["read"], 42)
        self.assertEqual(
            sent["output_config"],
            {"format": {"type": "json_schema", "schema": action_schema()}, "effort": "low"},
        )
        self.assertNotIn("fallbacks", sent)
        self.assertEqual(
            (metadata["actual_model"], metadata["usage"]),
            ("claude-opus-5-5", {"input_tokens": 5, "output_tokens": 3}),
        )

    def test_keyless_endpoint_receives_no_ambient_credential(self):
        call = {"type": "tool_use", "id": "toolu_1", "name": "gui_action", "input": ACTION}
        reply = message([call], stop_reason="tool_use")
        (decision, _), (request,) = self.exchange(
            lambda request: httpx2.Response(200, json=reply),
            provider="anthropic-compatible",
            base_url="http://localhost:9",
        )
        self.assertEqual(decision, {"action_type": "click", "index": 0})
        self.assertEqual(str(request.url), "http://localhost:9/v1/messages")
        self.assertNotIn("x-api-key", request.headers)
        self.assertNotIn("authorization", request.headers)
        self.assertEqual(json.loads(request.content)["tool_choice"], {"type": "tool", "name": "gui_action"})

    def test_overload_and_redirect_are_one_request_each(self):
        overloaded = httpx2.Response(
            529,
            headers={"request-id": "req_wire"},
            json={"type": "error", "error": {"type": "overloaded_error", "message": "busy"}},
        )
        redirect = httpx2.Response(307, headers={"location": "https://elsewhere.example/v1/messages"})
        for reply, status in ((overloaded, 529), (redirect, 307)):
            with self.subTest(status=status):
                error, requests = self.exchange(lambda request, reply=reply: reply)
                self.assertIsInstance(error, ProviderResponseError)
                self.assertEqual((len(requests), error.metadata["http_status"]), (1, status))
                self.assertEqual(error.metadata["redirect_blocked"], status == 307)
                self.assertEqual(error.metadata.get("request_id"), "req_wire" if status == 529 else None)
                self.assertNotIn("configured-key", json.dumps(error.metadata))


if __name__ == "__main__":
    unittest.main()
