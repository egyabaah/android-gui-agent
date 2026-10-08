"""The transcript on the stdlib transports: turn order, the screenshot's place, and cached-token counts."""

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parent)
)  # so "python -m unittest tests.<module>" finds support
from support import ROOT, FakeResponse

sys.path.insert(0, str(ROOT / "src"))
from gui_agent.agent import Observation
from gui_agent.policy import action_schema, create_policy
from gui_agent.providers.http import cached_input_tokens, conversation

OBS = Observation(
    [{"text": "Create", "clickable": True, "enabled": True}],
    image_bytes=b"\x89PNG\r\nfixture",
    image_format="png",
)
ACTION = json.dumps({key: None for key in action_schema()["properties"]} | {"action_type": "wait"})
HISTORY = [
    {
        "step": 1,
        "observation_id": "a",
        "observation_text": "[0] text=Home",
        "answer": '{"n": 1}',
        "result": None,
    },
    {
        "step": 2,
        "observation_id": "b",
        "observation_text": "[0] text=Create",
        "answer": '{"n": 2}',
        "result": None,
    },
]


def send(provider, model, reply, **options):
    """One decide() with HISTORY on `provider`; returns the request body and the step metadata."""
    sent = []

    def respond(request, timeout):
        sent.append(json.loads(request.data))
        return FakeResponse(reply)

    policy = create_policy(provider, model, **options)
    with (
        patch.dict("os.environ", {"TEST_GUI_API_KEY": "secret"}),
        patch("gui_agent.providers.http._open_no_redirect", side_effect=respond),
    ):
        _, metadata = policy.decide("Goal", OBS, list(HISTORY))
    return sent[0], metadata


class TranscriptTransportTests(unittest.TestCase):
    def test_chat_replays_the_answers_and_puts_the_screenshot_on_the_current_turn(self):
        reply = {
            "id": "x",
            "model": "qwen",
            "choices": [{"message": {"role": "assistant", "content": ACTION}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 900, "prompt_tokens_details": {"cached_tokens": 640}},
        }
        body, metadata = send("vllm", "qwen", reply)
        roles = [message["role"] for message in body["messages"]]
        self.assertEqual(roles, ["system", "user", "assistant", "user", "assistant", "user"])
        self.assertEqual(body["messages"][2]["content"], '{"n": 1}')
        self.assertIsInstance(body["messages"][1]["content"], str)  # earlier turns: plain text
        text, image = body["messages"][-1]["content"]
        self.assertEqual(image["type"], "image_url")
        self.assertEqual(json.loads(text["text"])["step"], None)  # no status given: no current step
        self.assertEqual(metadata["cached_input_tokens"], 640)

    def test_responses_sends_answers_as_assistant_items(self):
        reply = {
            "id": "x",
            "model": "gpt-6.1-sol",
            "status": "completed",
            "output": [{"content": [{"type": "output_text", "text": ACTION}]}],
            "usage": {"input_tokens": 900, "input_tokens_details": {"cached_tokens": 512}},
        }
        body, metadata = send("openai", "gpt-6.1-sol", reply, api_key_env="TEST_GUI_API_KEY")
        roles = [item["role"] for item in body["input"]]
        self.assertEqual(roles, ["user", "assistant", "user", "assistant", "user"])
        self.assertEqual(body["input"][1], {"role": "assistant", "content": '{"n": 1}'})
        self.assertEqual(
            [part["type"] for part in body["input"][-1]["content"]], ["input_text", "input_image"]
        )
        self.assertEqual(metadata["cached_input_tokens"], 512)

    def test_ollama_attaches_the_screenshot_to_the_current_turn_only(self):
        reply = {
            "model": "qwen3-vl:4b-instruct",
            "message": {"role": "assistant", "content": ACTION},
            "done_reason": "stop",
            "prompt_eval_count": 50,
            "eval_count": 9,
        }
        body, metadata = send("ollama", "qwen3-vl:4b-instruct", reply)
        self.assertEqual(
            [m["role"] for m in body["messages"]],
            ["system", "user", "assistant", "user", "assistant", "user"],
        )
        self.assertEqual([("images" in m) for m in body["messages"]], [False] * 5 + [True])
        self.assertIsNone(metadata["cached_input_tokens"])
        # Ollama's default 4096-token window is smaller than one step's prompt; every request asks for more.
        self.assertEqual(body["options"]["num_ctx"], 32768)

    def test_an_answer_that_echoes_the_key_is_refused_and_never_kept_for_replay(self):
        from gui_agent.providers import ProviderResponseError

        echoed = ACTION[:-1] + ', "note": "secret"}'
        reply = {
            "id": "x",
            "model": "gpt-6.1-sol",
            "status": "completed",
            "output": [{"content": [{"type": "output_text", "text": echoed}]}],
        }
        with self.assertRaises(ProviderResponseError) as raised:
            send("openai", "gpt-6.1-sol", reply, api_key_env="TEST_GUI_API_KEY")
        self.assertNotIn("answer_text", raised.exception.metadata)
        self.assertNotIn("secret", json.dumps(raised.exception.metadata))


class ReplayTests(unittest.TestCase):
    def test_a_blank_answer_is_never_replayed(self):
        from gui_agent.policy import transcript_messages

        history = [
            {"step": 1, "observation_id": "a", "observation_text": "t", "answer": " \n", "result": None}
        ]
        roles = [m["role"] for m in transcript_messages("system", "Goal", history, "{}")]
        self.assertEqual(roles, ["system", "user"])

    def test_a_rejected_answer_is_replayed_and_a_failed_request_is_not(self):
        import tempfile

        from support import TEST_TMP

        from gui_agent.agent import GuiAgent
        from gui_agent.policy import ModelPolicy
        from gui_agent.providers import ProviderResponseError

        class Screen:
            def observe(self):
                return Observation([{"text": "x", "enabled": True}], 100, 100)

            def execute(self, action):
                return {"submitted_to_environment": True}

        class Backend:
            name, model = "fixture", "fixture-model"

            def __init__(self):
                self.requests = []

            def complete(self, messages, schema, image, metadata):
                self.requests.append(messages)
                metadata.update(request_count=1, actual_model=self.model)
                if len(self.requests) == 1:
                    raise ProviderResponseError("HTTP 529", metadata | {"raw_output": "overloaded body"})
                if len(self.requests) == 2:
                    return '{"action_type": "teleport"}'  # comes back, then fails validation
                return ACTION

        backend = Backend()
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            agent = GuiAgent(Screen(), ModelPolicy(backend, images=False), tmp, max_errors=5)
            for _ in range(3):
                agent.step("Goal")
        third = backend.requests[2]
        answers = [m["content"] for m in third if m["role"] == "assistant"]
        self.assertEqual(answers, ['{"action_type": "teleport"}'])
        self.assertNotIn("overloaded body", json.dumps(third))


class HelperTests(unittest.TestCase):
    def test_cached_tokens_are_read_under_each_providers_name(self):
        cases = [
            ({"cache_read_input_tokens": 7}, 7),
            ({"input_tokens_details": {"cached_tokens": 0}}, 0),
            ({"prompt_tokens_details": {"cached_tokens": 3}}, 3),
            ({"prompt_cache_hit_tokens": 4}, 4),
            ({"prompt_tokens": 9}, None),
            (None, None),
        ]
        for usage, expected in cases:
            with self.subTest(usage=usage):
                self.assertEqual(cached_input_tokens(usage), expected)

    def test_conversation_needs_system_first_and_a_user_turn_last(self):
        self.assertEqual(
            conversation([{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]),
            ("s", [("user", "u")]),
        )
        for messages in (
            [{"role": "user", "content": "u"}],
            [{"role": "system", "content": "s"}],
            [
                {"role": "system", "content": "s"},
                {"role": "user", "content": "u"},
                {"role": "assistant", "content": "a"},
            ],
        ):
            with self.subTest(messages=messages), self.assertRaises(ValueError):
                conversation(messages)


if __name__ == "__main__":
    unittest.main()
