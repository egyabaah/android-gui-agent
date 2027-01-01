"""Offline request-contract tests. No provider, emulator, or credential is contacted."""

import importlib.util
import io
import json
import re
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(
    0, str(Path(__file__).resolve().parent)
)  # so "python -m unittest tests.<module>" finds support
from support import ROOT, TEST_TMP, FakeResponse

sys.path.insert(0, str(ROOT / "src"))
from gui_agent.agent import APP_NAMES, GuiAgent, Observation
from gui_agent.policy import (
    SYSTEM,
    action_schema,
    create_policy,
    model_identity,
    normalize_action,
    observation_id,
)
from gui_agent.providers import AnthropicMessages, OpenAIChat, OpenAIResponses, ProviderResponseError
from gui_agent.providers.http import DEFAULT_TIMEOUT, WITHHELD, _NoRedirect, _safe_raw


def action(**overrides):
    data = {key: None for key in action_schema()["properties"]}
    data.update(action_type="click", index=0)
    data.update(overrides)
    return json.dumps(data)


def evidence_for(observation=None, **overrides):
    observation = observation or OBS
    data = {
        "observation_id": observation_id(observation),
        "observed_element_indices": [0],
        "reason": "Create control is visible",
        "expected_postcondition": "Editor opens",
        "previous_postcondition": "not_applicable",
        "previous_postcondition_reason": "First step has no prior expectation",
        "resolved_issues": [],
        "completion_checklist": [],
    }
    data.update(overrides)
    return data


OBS = Observation(
    [{"text": "Create", "clickable": True, "enabled": True}],
    image_bytes=b"\x89PNG\r\nfixture",
    image_format="png",
)


class ProviderTests(unittest.TestCase):
    def test_keyed_http_requires_loopback_or_explicit_opt_in(self):
        with self.assertRaisesRegex(ValueError, "Keyed HTTP"):
            create_policy(
                "openai-compatible",
                "model",
                base_url="http://example.test/v1",
                api_key_env="TEST_GUI_API_KEY",
            )
        allowed = create_policy(
            "openai-compatible",
            "model",
            base_url="http://example.test/v1",
            api_key_env="TEST_GUI_API_KEY",
            allow_insecure_http=True,
        )
        self.assertEqual(allowed.backend.url, "http://example.test/v1/chat/completions")
        loopback = create_policy(
            "openai-compatible", "model", base_url="http://127.0.0.1:8000/v1", api_key_env="TEST_GUI_API_KEY"
        )
        self.assertTrue(loopback.backend.url.startswith("http://127.0.0.1"))
        with self.assertRaises(ValueError):
            create_policy("openai", "model", base_url="https://api.example/v1?token=secret")
        with self.assertRaises(ValueError):
            create_policy("openai", "model", base_url="https://user:pass@api.example/v1")

    def test_redirect_handler_denies_target_change(self):
        request = urllib.request.Request(
            "https://api.example/v1/responses", headers={"Authorization": "Bearer secret"}
        )
        self.assertIsNone(
            _NoRedirect().redirect_request(
                request,
                None,
                307,
                "Temporary Redirect",
                {"Location": "https://elsewhere.example"},
                "https://elsewhere.example",
            )
        )

    def test_http_error_body_and_request_id_are_bounded_and_redacted(self):
        error = urllib.error.HTTPError(
            "https://api.example/v1/responses",
            429,
            "limit",
            {"x-request-id": "req_42"},
            io.BytesIO(b"prefix do-not-log " + b"x" * 5000),
        )
        with (
            patch.dict("os.environ", {"TEST_GUI_API_KEY": "do-not-log"}),
            patch("gui_agent.providers.http._open_no_redirect", side_effect=error),
        ):
            with self.assertRaises(ProviderResponseError) as raised:
                create_policy("openai", "gpt-6.1-sol", api_key_env="TEST_GUI_API_KEY").decide("Goal", OBS, [])
        metadata = raised.exception.metadata
        self.assertEqual(metadata["http_status"], 429)
        self.assertEqual(metadata["request_id"], "req_42")
        self.assertTrue(metadata["raw_output_truncated"])
        self.assertLessEqual(len(metadata["raw_output"]), 4096)
        self.assertIn("[REDACTED]", metadata["raw_output"])
        self.assertNotIn("do-not-log", json.dumps(metadata))

    def test_returned_model_is_required_and_exact_unless_declared(self):
        for actual in (None, "other-model"):
            response = {
                "id": "x",
                "status": "completed",
                "output": [{"content": [{"type": "output_text", "text": action()}]}],
            }
            if actual is not None:
                response["model"] = actual
            with (
                self.subTest(actual=actual),
                patch.dict("os.environ", {"TEST_GUI_API_KEY": "secret"}),
                patch("gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(response)),
            ):
                with self.assertRaisesRegex(ProviderResponseError, "unexpected or missing") as raised:
                    create_policy("openai", "requested", api_key_env="TEST_GUI_API_KEY").decide(
                        "Goal", OBS, []
                    )
                self.assertEqual(raised.exception.metadata["actual_model"], actual)
        response["model"] = "snapshot-2026"
        with (
            patch.dict("os.environ", {"TEST_GUI_API_KEY": "secret"}),
            patch("gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(response)),
        ):
            decision, metadata = create_policy(
                "openai", "alias", api_key_env="TEST_GUI_API_KEY", expected_returned_model="snapshot-2026"
            ).decide("Goal", OBS, [])
        self.assertEqual(decision["action_type"], "click")
        self.assertEqual(metadata["expected_returned_model"], "snapshot-2026")
        self.assertEqual(metadata["identity_match"], "declared")
        response["model"] = "requested-2026-08-07"
        with (
            patch.dict("os.environ", {"TEST_GUI_API_KEY": "secret"}),
            patch("gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(response)),
        ):
            _, metadata = create_policy("openai", "requested", api_key_env="TEST_GUI_API_KEY").decide(
                "Goal", OBS, []
            )
        self.assertEqual(
            (metadata["model"], metadata["actual_model"], metadata["identity_match"]),
            ("requested", "requested-2026-08-07", "dated_snapshot"),
        )

    def test_identity_accepts_exact_dated_snapshot_or_declared_model_only(self):
        cases = (
            ("gpt-6.1-sol", None, "gpt-6.1-sol", "exact"),
            ("gpt-6.1-sol", None, "gpt-6.1-sol-2026-08-07", "dated_snapshot"),
            ("claude-opus-5-5", None, "claude-opus-5-5-20260801", "dated_snapshot"),
            ("alias", "snapshot-2026", "snapshot-2026", "declared"),
            ("gpt-6.1-sol", None, "gpt-6.1-sol-mini", None),
            ("gpt-6.1-sol", None, "gpt-6.1-sol-2026-08", None),
            ("gpt-6.1-sol", None, "gpt-6.1-sol-2026-08-07-preview", None),
            ("gpt-6.1-sol", None, None, None),
            ("alias", "snapshot-2026", "alias", None),
        )
        for requested, declared, returned, match in cases:
            with self.subTest(returned=returned, declared=declared):
                self.assertEqual(model_identity(requested, returned, declared), match)

    def test_evidence_carries_prior_expectation_and_cites_target(self):
        captures = []

        def respond(request, timeout):
            sent = json.loads(request.data)
            context = json.loads(sent["input"][-1]["content"][0]["text"])
            captures.append(context)
            first = len(captures) == 1
            evidence = evidence_for(
                previous_postcondition="not_applicable" if first else "met",
                previous_postcondition_reason="First step" if first else "Editor visible",
            )
            response = {
                "id": "x",
                "model": "model",
                "status": "completed",
                "output": [{"content": [{"type": "output_text", "text": action(evidence_state=evidence)}]}],
            }
            return FakeResponse(response)

        policy = create_policy(
            "openai", "model", variant="evidence_state", api_key_env="TEST_GUI_API_KEY", images=False
        )
        with (
            patch.dict("os.environ", {"TEST_GUI_API_KEY": "secret"}),
            patch("gui_agent.providers.http._open_no_redirect", side_effect=respond),
        ):
            policy.decide("Goal", OBS, [])
            _, metadata = policy.decide(
                "Goal",
                OBS,
                [
                    {
                        "step": 1,
                        "answer": action(evidence_state=evidence_for()),
                        "action": {"action_type": "click", "index": 0},
                        "result": {"submitted_to_environment": True},
                    }
                ],
            )
        self.assertIsNone(captures[0]["previous_evidence"])
        self.assertEqual(captures[1]["previous_evidence"]["expected_postcondition"], "Editor opens")
        self.assertEqual(
            metadata["model_postcondition_assessment"]["source"], "model_assessment_not_verifier"
        )
        invalid = evidence_for(observed_element_indices=[])
        response = {
            "id": "x",
            "model": "model",
            "status": "completed",
            "output": [{"content": [{"type": "output_text", "text": action(evidence_state=invalid)}]}],
        }
        with (
            patch.dict("os.environ", {"TEST_GUI_API_KEY": "secret"}),
            patch("gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(response)),
        ):
            with self.assertRaisesRegex(ProviderResponseError, "cite its own target"):
                create_policy(
                    "openai", "model", variant="evidence_state", api_key_env="TEST_GUI_API_KEY"
                ).decide("Goal", OBS, [])

    def test_a_coordinate_tap_may_cite_the_screenshot_instead_of_elements(self):
        # Issue #67: OsmAnd's speed-camera dialog is only in the screenshot, so its "Keep active" tap had no
        # element to cite and was refused, in 10 of 12 Evidence State episodes of the OsmAndTrack runs.
        empty = evidence_for(observed_element_indices=[], reason="The screenshot shows a dialog button")
        decided, _ = normalize_action(
            action(index=None, x=5, y=5, evidence_state=empty), OBS, evidence_state=True
        )
        self.assertEqual(decided, {"action_type": "click", "x": 5, "y": 5})
        # An indexed tap still cites its own target.
        with self.assertRaisesRegex(ValueError, "cite its own target"):
            normalize_action(action(evidence_state=empty), OBS, evidence_state=True)

    def test_preflight_is_configuration_only(self):
        policy = create_policy("openai", "gpt-6.1-sol", api_key_env="TEST_GUI_API_KEY")
        with (
            patch("gui_agent.providers.http._open_no_redirect") as urlopen,
            patch.dict("os.environ", {}, clear=True),
        ):
            preflight = policy.preflight()
        self.assertFalse(preflight["api_key_configured"])
        self.assertFalse(preflight["inference_tested"])
        urlopen.assert_not_called()
        with (
            patch("gui_agent.providers.http._open_no_redirect") as urlopen,
            patch.dict("os.environ", {}, clear=True),
        ):
            with self.assertRaises(ProviderResponseError) as raised:
                policy.decide("Goal", OBS, [])
        self.assertEqual(raised.exception.metadata["request_count"], 0)
        urlopen.assert_not_called()

    def test_openai_exact_model_image_schema_and_single_request(self):
        evidence = evidence_for()
        response = {
            "id": "resp_1",
            "model": "gpt-6.1-sol",
            "status": "completed",
            "usage": {"input_tokens": 9, "output_tokens": 4},
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": action(evidence_state=evidence)}],
                }
            ],
        }
        policy = create_policy(
            "openai", "gpt-6.1-sol", variant="evidence_state", api_key_env="TEST_GUI_API_KEY"
        )
        with (
            patch.dict("os.environ", {"TEST_GUI_API_KEY": "do-not-log"}),
            patch(
                "gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(response)
            ) as urlopen,
        ):
            decision, metadata = policy.decide("Create item", OBS, [])
        self.assertEqual(decision, {"action_type": "click", "index": 0})
        self.assertEqual(metadata["request_count"], 1)
        self.assertEqual(metadata["response_id"], "resp_1")
        self.assertEqual(metadata["actual_model"], "gpt-6.1-sol")
        self.assertEqual(metadata["evidence_state"], evidence)
        self.assertTrue(metadata["current_image_sent"])
        self.assertEqual(urlopen.call_count, 1)
        request = urlopen.call_args.args[0]
        sent = json.loads(request.data)
        self.assertEqual(request.full_url, "https://api.openai.com/v1/responses")
        self.assertEqual(sent["model"], "gpt-6.1-sol")
        self.assertIs(sent["store"], False)
        self.assertEqual(sent["tools"], [])
        self.assertTrue(sent["text"]["format"]["strict"])
        self.assertEqual(sent["text"]["format"]["schema"]["type"], "object")
        self.assertEqual(
            set(sent["text"]["format"]["schema"]["required"]),
            set(sent["text"]["format"]["schema"]["properties"]),
        )
        self.assertTrue(sent["input"][0]["content"][1]["image_url"].startswith("data:image/png;base64,"))
        self.assertIn("postcondition", sent["instructions"])
        self.assertNotIn("do-not-log", json.dumps(metadata))

    def test_variants_have_identical_observed_context(self):
        requests = []

        def capture(request, timeout):
            sent = json.loads(request.data)
            requests.append(sent)
            evidence = evidence_for()
            text = (
                action(evidence_state=evidence)
                if "evidence_state" in sent["text"]["format"]["schema"]["properties"]
                else action()
            )
            response = {
                "id": "x",
                "model": "gpt-6.1-sol",
                "status": "completed",
                "output": [{"content": [{"type": "output_text", "text": text}]}],
            }
            return FakeResponse(response)

        with (
            patch.dict("os.environ", {"TEST_GUI_API_KEY": "secret"}),
            patch("gui_agent.providers.http._open_no_redirect", side_effect=capture),
        ):
            for variant in ("baseline", "evidence_state"):
                create_policy(
                    "openai", "gpt-6.1-sol", variant=variant, api_key_env="TEST_GUI_API_KEY"
                ).decide("Goal", OBS, [])
        self.assertEqual(requests[0]["input"], requests[1]["input"])
        self.assertNotEqual(requests[0]["text"], requests[1]["text"])
        self.assertNotEqual(requests[0]["instructions"], requests[1]["instructions"])

    def test_first_step_may_leave_the_previous_postcondition_reason_empty(self):
        # Step 1 has nothing to assess, so an empty reason must not cost an error slot.
        raw = action(evidence_state=evidence_for(previous_postcondition_reason=""))
        chosen, _ = normalize_action(raw, OBS, evidence_state=True)
        self.assertEqual(chosen, {"action_type": "click", "index": 0})

    def test_the_first_step_reason_must_still_be_a_string(self):
        # The schema types it as a string; only its emptiness is relaxed on step 1.
        for reason in (None, ["not a string"], 3):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, "reason"):
                normalize_action(
                    action(evidence_state=evidence_for(previous_postcondition_reason=reason)),
                    OBS,
                    evidence_state=True,
                )

    def test_later_steps_still_need_a_previous_postcondition_reason(self):
        raw = action(
            evidence_state=evidence_for(previous_postcondition="met", previous_postcondition_reason="")
        )
        with self.assertRaisesRegex(ValueError, "reason"):
            normalize_action(raw, OBS, evidence_state=True, previous_evidence=evidence_for())

    def test_a_non_string_assessment_is_a_value_error(self):
        raw = action(evidence_state=evidence_for(previous_postcondition=["met"]))
        with self.assertRaisesRegex(ValueError, "Previous postcondition"):
            normalize_action(raw, OBS, evidence_state=True)

    def test_a_non_string_action_type_from_the_model_is_a_value_error(self):
        # A ValueError keeps the provider metadata (raw output, usage); a TypeError would lose it.
        for kind in (["click"], {"click": 1}):
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "Unknown action type"):
                normalize_action(action(action_type=kind), OBS)

    def test_a_fence_that_reaches_the_parser_is_named_in_the_error(self):
        # The prompt-mode transports strip fences first; this is the schema-mode or direct-caller path.
        with self.assertRaisesRegex(ValueError, "code fence"):
            normalize_action("```json\n" + action() + "\n```", OBS)

    def test_evidence_register_rejects_stale_and_out_of_range_sources(self):
        for evidence in (
            evidence_for(observation_id="old"),
            evidence_for(observed_element_indices=[3]),
        ):
            response = {
                "id": "x",
                "model": "gpt-6.1-sol",
                "status": "completed",
                "output": [{"content": [{"type": "output_text", "text": action(evidence_state=evidence)}]}],
            }
            with (
                self.subTest(evidence=evidence),
                patch.dict("os.environ", {"TEST_GUI_API_KEY": "secret"}),
                patch("gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(response)),
            ):
                with self.assertRaises(ProviderResponseError) as raised:
                    create_policy(
                        "openai", "gpt-6.1-sol", variant="evidence_state", api_key_env="TEST_GUI_API_KEY"
                    ).decide("Goal", OBS, [])
            self.assertIn("evidence_state", raised.exception.metadata["raw_output"])

    def test_malformed_refusal_and_incomplete_preserve_safe_evidence(self):
        cases = [
            (
                {
                    "id": "a",
                    "model": "gpt-6.1-sol",
                    "status": "completed",
                    "output": [{"content": [{"type": "output_text", "text": "not json"}]}],
                },
                "not json",
            ),
            (
                {
                    "id": "b",
                    "model": "gpt-6.1-sol",
                    "status": "completed",
                    "output": [{"content": [{"type": "refusal", "refusal": "no"}]}],
                },
                "no",
            ),
            (
                {
                    "id": "c",
                    "model": "gpt-6.1-sol",
                    "status": "incomplete",
                    "incomplete_details": {"reason": "max_output_tokens"},
                    "output": [{"content": [{"type": "output_text", "text": '{"action_type"'}]}],
                },
                "action_type",
            ),
        ]
        for response, fragment in cases:
            with (
                self.subTest(response=response["id"]),
                patch.dict("os.environ", {"TEST_GUI_API_KEY": "do-not-log"}),
                patch(
                    "gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(response)
                ) as urlopen,
            ):
                with self.assertRaises(ProviderResponseError) as raised:
                    create_policy("openai", "gpt-6.1-sol", api_key_env="TEST_GUI_API_KEY").decide(
                        "Goal", OBS, []
                    )
            self.assertIn(fragment, json.dumps(raised.exception.metadata))
            self.assertEqual(raised.exception.metadata["request_count"], 1)
            self.assertNotIn("do-not-log", str(raised.exception) + json.dumps(raised.exception.metadata))
            urlopen.assert_called_once()

    def test_http_auth_failure_and_timeout_are_sanitized_without_retry(self):
        errors = [
            urllib.error.HTTPError("https://example.test", 401, "secret bad", None, None),
            TimeoutError("do-not-log"),
        ]
        for error in errors:
            with (
                self.subTest(error=type(error).__name__),
                patch.dict("os.environ", {"TEST_GUI_API_KEY": "do-not-log"}),
                patch("gui_agent.providers.http._open_no_redirect", side_effect=error) as urlopen,
            ):
                with self.assertRaises(ProviderResponseError) as raised:
                    create_policy("openai", "gpt-6.1-sol", api_key_env="TEST_GUI_API_KEY").decide(
                        "Goal", OBS, []
                    )
            self.assertEqual(raised.exception.metadata["request_count"], 1)
            self.assertNotIn("do-not-log", str(raised.exception) + json.dumps(raised.exception.metadata))
            urlopen.assert_called_once()

    def test_echoed_key_is_redacted_from_malformed_model_evidence(self):
        response = {
            "id": "x",
            "model": "gpt-6.1-sol",
            "status": "completed",
            "output": [{"content": [{"type": "output_text", "text": "malformed do-not-log"}]}],
        }
        with (
            patch.dict("os.environ", {"TEST_GUI_API_KEY": "do-not-log"}),
            patch("gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(response)),
        ):
            with self.assertRaises(ProviderResponseError) as raised:
                create_policy("openai", "gpt-6.1-sol", api_key_env="TEST_GUI_API_KEY").decide("Goal", OBS, [])
        self.assertEqual(raised.exception.metadata["raw_output"], "malformed [REDACTED]")

    def test_compatible_chat_uses_exact_model_and_no_fallback(self):
        response = {
            "id": "chat_1",
            "model": "qwen3.8-27b",
            "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": action()}}],
        }
        policy = create_policy("vllm", "qwen3.8-27b")
        with patch(
            "gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(response)
        ) as urlopen:
            result, metadata = policy.decide("Goal", OBS, [])
        self.assertEqual(result["action_type"], "click")
        self.assertEqual(metadata["request_count"], 1)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "http://localhost:8000/v1/chat/completions")
        self.assertEqual(json.loads(request.data)["model"], "qwen3.8-27b")
        self.assertNotIn("Authorization", request.headers)
        with self.assertRaises(ValueError):
            create_policy("openai-compatible", "qwen3.8-27b")

    def test_fields_unused_by_the_action_type_are_dropped_and_recorded(self):
        # Shapes from the first live development run (Qwen3.8-27B): right intent, stray fields.
        observation = Observation([{"text": "Create contact", "clickable": True, "enabled": True}] * 3)
        cases = [
            (
                action(action_type="open_app", index=None, text="Contacts", app_name="Contacts"),
                {"action_type": "open_app", "app_name": "Contacts"},
                ["text"],
            ),
            (action(index=2, x=960, y=2050), {"action_type": "click", "index": 2}, ["x", "y"]),
            (action(index=None, x=960, y=2050), {"action_type": "click", "x": 960, "y": 2050}, []),
            (action(), {"action_type": "click", "index": 0}, []),
            # qwen3-vl:4b-instruct on Simple SMS Messenger's ✓: x copied into an index that names no element.
            (action(index=900, x=900, y=150), {"action_type": "click", "x": 900, "y": 150}, ["index"]),
            (action(index=150, x=900, y=150), {"action_type": "click", "x": 900, "y": 150}, ["index"]),
        ]
        for raw, expected, ignored in cases:
            response = {
                "id": "chat_1",
                "model": "qwen3.8-27b",
                "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": raw}}],
            }
            policy = create_policy("vllm", "qwen3.8-27b")
            with (
                self.subTest(expected=expected),
                patch("gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(response)),
            ):
                decision, metadata = policy.decide("Goal", observation, [])
                self.assertEqual(decision, expected)
                self.assertEqual(metadata["ignored_fields"], ignored)

    def test_an_invalid_index_is_refused_unless_it_copies_a_coordinate(self):
        # Only a copied coordinate turns into a coordinate click: an off-by-one index (3 of 3 elements)
        # with real coordinates, or a copied index without both coordinates, is still refused.
        observation = Observation([{"text": "Create contact", "clickable": True, "enabled": True}] * 3)
        for raw in (action(index=3, x=960, y=2050), action(index=900, x=900), action(index=True, x=1, y=1)):
            response = {
                "id": "chat_1",
                "model": "qwen3.8-27b",
                "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": raw}}],
            }
            policy = create_policy("vllm", "qwen3.8-27b")
            with (
                self.subTest(raw=raw),
                patch("gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(response)),
                self.assertRaisesRegex(ProviderResponseError, "index is not an element"),
            ):
                policy.decide("Goal", observation, [])

    def test_nullable_fields_use_any_of_which_every_provider_accepts(self):
        # The first Claude Haiku 5.5 probe got HTTP 400: "Enum value 'Contacts' does not match
        # declared type ['string', 'null']". anyOf [typed, null] is valid on every transport.
        def nodes(node):
            yield node
            for value in node.values():
                for child in value if isinstance(value, list) else [value]:
                    if isinstance(child, dict):
                        yield from nodes(child)

        for evidence in (False, True):
            schema = action_schema(evidence_state=evidence)
            with self.subTest(evidence_state=evidence):
                self.assertEqual([n for n in nodes(schema) if isinstance(n.get("type"), list)], [])
                self.assertEqual(
                    schema["properties"]["app_name"],
                    {"anyOf": [{"type": "string", "enum": ["Contacts", "Markor", "Simple SMS Messenger", "Pro Expense",
                                                           "OsmAnd"]},
                               {"type": "null"}]},
                )  # fmt: skip
                self.assertEqual(
                    schema["properties"]["index"], {"anyOf": [{"type": "integer"}, {"type": "null"}]}
                )

    def test_finishing_is_one_action_type_not_a_field_on_another_action(self):
        # A live development run sent wait + goal_status=complete three times: it knew it was done,
        # but the schema split "finish" across action_type=status and goal_status.
        schema = action_schema()
        self.assertNotIn("goal_status", schema["properties"])
        self.assertNotIn("status", schema["properties"]["action_type"]["enum"])
        for kind in ("complete", "infeasible"):
            response = {
                "id": "chat_1",
                "model": "qwen3.8-27b",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": action(action_type=kind, index=None)},
                    }
                ],
            }
            policy = create_policy("vllm", "qwen3.8-27b")
            with (
                self.subTest(kind=kind),
                patch("gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(response)),
            ):
                decision, _ = policy.decide("Goal", OBS, [])
                self.assertEqual(decision, {"action_type": "status", "goal_status": kind})

    def test_the_prompt_asks_for_exact_values_including_punctuation(self):
        # v1.0.0: "kind_tiger_arUR.txt" was split as name + "txt" and lost its dot.
        self.assertIn("exactly as the goal gives them", SYSTEM)
        self.assertIn("leading dot", SYSTEM)

    def test_the_prompt_names_exactly_the_apps_the_validator_accepts(self):
        # The prompt hard-codes the app names; the schema and the validator read APP_NAMES.
        line = next(line for line in SYSTEM.splitlines() if line.startswith("The only permitted apps are "))
        named = re.split(r", and |, | and ", line.removeprefix("The only permitted apps are ").rstrip("."))
        self.assertEqual(sorted(named), sorted(APP_NAMES))

    def test_the_prompt_explains_every_action_the_schema_offers(self):
        # Three Qwen3.8-27B Markor episodes tapped the file-name field until the no-progress
        # stop: nothing told the model that input_text focuses the field by itself.
        sent = []
        reply = {
            "id": "chat_1",
            "model": "qwen3.8-27b",
            "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": action()}}],
        }

        def capture(request, timeout):
            sent.append(json.loads(request.data))
            return FakeResponse(reply)

        with patch("gui_agent.providers.http._open_no_redirect", side_effect=capture):
            create_policy("vllm", "qwen3.8-27b").decide("Goal", OBS, [])
        system = sent[0]["messages"][0]["content"]
        guide = dict(re.findall(r"(?m)^- (\w+): (.+)$", system))
        self.assertEqual(sorted(guide), sorted(action_schema()["properties"]["action_type"]["enum"]))
        # What AndroidWorld's actuation does for input_text with an index.
        self.assertRegex(guide["input_text"], r"taps .*index.*replaces .*text.*presses Enter")
        self.assertIn("no need to click the field first", guide["input_text"])

    def test_missing_required_field_names_the_field(self):
        for raw, message in (
            (action(action_type="open_app", index=None, text="Contacts"), "open_app requires app_name"),
            (action(index=None), "click requires index or both x and y"),
        ):
            response = {
                "id": "chat_1",
                "model": "qwen3.8-27b",
                "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": raw}}],
            }
            policy = create_policy("vllm", "qwen3.8-27b")
            with (
                self.subTest(message=message),
                patch("gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(response)),
            ):
                with self.assertRaisesRegex(ProviderResponseError, message):
                    policy.decide("Goal", OBS, [])

    def test_ollama_native_single_call_and_normalized_action(self):
        response = {
            "model": "local-model",
            "done_reason": "stop",
            "message": {"role": "assistant", "content": action()},
            "prompt_eval_count": 9,
            "eval_count": 3,
        }
        policy = create_policy("ollama", "local-model")
        with patch(
            "gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(response)
        ) as urlopen:
            decision, metadata = policy.decide("Goal", OBS, [])
        self.assertEqual(decision, {"action_type": "click", "index": 0})
        self.assertEqual(metadata["request_count"], 1)
        sent = json.loads(urlopen.call_args.args[0].data)
        self.assertEqual(sent["messages"][1]["images"], ["iVBORw0KZml4dHVyZQ=="])
        self.assertEqual(sent["model"], "local-model")

    def chat_response(self, content):
        return {
            "id": "chat_1",
            "model": "m",
            "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
        }

    def test_chat_structured_modes_shape_the_request(self):
        for mode, response_format in (
            ("json_schema", "json_schema"),
            ("json_object", "json_object"),
            ("prompt", None),
        ):
            policy = create_policy("vllm", "m", structured_mode=mode, max_output_tokens=900, temperature=0.0)
            with (
                self.subTest(mode=mode),
                patch(
                    "gui_agent.providers.http._open_no_redirect",
                    return_value=FakeResponse(self.chat_response(action())),
                ) as urlopen,
            ):
                policy.decide("Goal", OBS, [])
                sent = json.loads(urlopen.call_args.args[0].data)
                self.assertEqual((sent.get("response_format") or {}).get("type"), response_format)
                self.assertEqual((sent["max_tokens"], sent["temperature"]), (900, 0.0))
                schema_in_prompt = '"action_type"' in sent["messages"][0]["content"]
                self.assertEqual(schema_in_prompt, mode != "json_schema")

    def test_chat_omits_temperature_unless_configured(self):
        policy = create_policy("vllm", "m")
        with patch(
            "gui_agent.providers.http._open_no_redirect",
            return_value=FakeResponse(self.chat_response(action())),
        ) as urlopen:
            policy.decide("Goal", OBS, [])
        self.assertNotIn("temperature", json.loads(urlopen.call_args.args[0].data))

    def test_prompt_mode_accepts_fenced_json_with_omitted_nulls_and_extra_keys(self):
        reply = 'Sure.\n```json\n{"action_type": "click", "index": 0, "reason": "visible"}\n```'
        policy = create_policy("vllm", "m", structured_mode="prompt")
        with patch(
            "gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(self.chat_response(reply))
        ):
            decision, metadata = policy.decide("Goal", OBS, [])
        self.assertEqual(decision, {"action_type": "click", "index": 0})
        self.assertEqual(metadata["ignored_fields"], ["reason"])

    def test_openai_reasoning_effort_and_output_cap_are_sent_only_when_set(self):
        response = {
            "id": "r",
            "model": "m",
            "status": "completed",
            "output": [{"content": [{"type": "output_text", "text": action()}]}],
        }
        for effort in (None, "low"):
            policy = create_policy(
                "openai", "m", api_key_env="TEST_GUI_API_KEY", reasoning_effort=effort, max_output_tokens=2048
            )
            with (
                self.subTest(effort=effort),
                patch.dict("os.environ", {"TEST_GUI_API_KEY": "secret"}),
                patch(
                    "gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(response)
                ) as urlopen,
            ):
                policy.decide("Goal", OBS, [])
                sent = json.loads(urlopen.call_args.args[0].data)
                self.assertEqual(sent["max_output_tokens"], 2048)
                self.assertEqual(sent.get("reasoning"), None if effort is None else {"effort": "low"})

    def test_ollama_caps_output_and_keeps_greedy_default(self):
        response = {
            "model": "local-model",
            "done_reason": "stop",
            "message": {"role": "assistant", "content": action()},
        }
        policy = create_policy("ollama", "local-model", max_output_tokens=777)
        with patch(
            "gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(response)
        ) as urlopen:
            policy.decide("Goal", OBS, [])
        self.assertEqual(
            json.loads(urlopen.call_args.args[0].data)["options"],
            {"num_predict": 777, "num_ctx": 32768, "temperature": 0},
        )


MESSAGES = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]
SECRET = "do-not-log"
# Synthetic keys either side of the old 8-character threshold; neither is a real credential.
SHORT_KEYS = ("k3y-7ch", "k3y-8chr")


def chat_reply(content="{}", finish_reason="stop", **message):
    return {"choices": [{"message": {"content": content, **message}, "finish_reason": finish_reason}]}


class ProviderErrorPathTests(unittest.TestCase):
    """Failure shapes: each must be a ProviderResponseError that says what happened and the fix."""

    def complete(self, transport, *, reply=None, error=None):
        metadata = {}
        with (
            patch.dict("os.environ", {"TEST_GUI_API_KEY": SECRET}),
            patch("gui_agent.providers.http._open_no_redirect", return_value=reply, side_effect=error),
        ):
            with self.assertRaises(ProviderResponseError) as raised:
                transport.complete(MESSAGES, {}, None, metadata)
        self.assertNotIn(SECRET, str(raised.exception) + json.dumps(raised.exception.metadata))
        return raised.exception

    def chat(self):
        return OpenAIChat("m", base_url="https://api.example/v1", api_key_env="TEST_GUI_API_KEY")

    def test_chat_missing_key_refusal_incomplete_and_empty_content(self):
        cases = [
            ("refusal", chat_reply(None, refusal="no"), "refused"),
            ("length", chat_reply("{", finish_reason="length"), "incomplete"),
            ("empty", chat_reply(""), "no action text"),
            ("null", chat_reply(None), "no action text"),
            ("no choices", {"choices": []}, "incomplete"),
        ]
        for name, payload, fragment in cases:
            with self.subTest(name):
                error = self.complete(self.chat(), reply=FakeResponse(payload))
                self.assertIn(fragment, str(error))
                self.assertEqual(error.metadata["request_count"], 1)
        with (
            patch.dict("os.environ", {}, clear=True),
            self.assertRaisesRegex(ProviderResponseError, "TEST_GUI_API_KEY"),
        ):
            self.chat().complete(MESSAGES, {}, None, {})

    def test_http_failures_say_what_happened_and_the_fix(self):
        def http(code):
            return urllib.error.HTTPError(
                "https://api.example/v1/chat/completions", code, "x", None, io.BytesIO(b"{}")
            )

        cases = [
            (http(401), ["HTTP 401", "api.example", "TEST_GUI_API_KEY"]),
            (http(400), ["HTTP 400", "rejected the request", "metadata.raw_output"]),
            (http(429), ["HTTP 429", "rate"]),
            (http(500), ["HTTP 500", "request failed"]),
            (TimeoutError(SECRET), ["timed out after", "--request-timeout"]),
            (urllib.error.URLError(TimeoutError(SECRET)), ["timed out after", "--request-timeout"]),
            (ConnectionRefusedError(SECRET), ["transport error ConnectionRefusedError"]),
        ]
        for failure, fragments in cases:
            with self.subTest(type(failure).__name__, fragments=fragments):
                message = str(self.complete(self.chat(), error=failure))
                for fragment in fragments:
                    self.assertIn(fragment, message)

    def test_default_timeout_is_one_constant(self):
        transports = [
            OpenAIChat("m", base_url="https://api.example/v1"),
            OpenAIResponses("m"),
            AnthropicMessages("m", base_url="https://api.example"),
        ]
        self.assertEqual({transport.timeout for transport in transports}, {DEFAULT_TIMEOUT})

    def test_unreadable_non_json_and_non_object_http_bodies(self):
        class Unreadable(io.BytesIO):
            def read(self, *_):
                raise OSError("reset")

        failing = urllib.error.HTTPError("https://api.example/v1", 500, "x", None, Unreadable())
        error = self.complete(self.chat(), error=failing)
        self.assertIsNone(error.metadata["raw_output"])
        cases = [
            ("non-JSON", FakeResponse(b"<html>" + SECRET.encode() + b"</html>"), "[REDACTED]"),
            ("not an object", FakeResponse(["a", SECRET]), "[REDACTED]"),
        ]
        for name, reply, redacted in cases:
            with self.subTest(name):
                error = self.complete(self.chat(), reply=reply)
                self.assertIn(redacted, json.dumps(error.metadata["raw_output"]))

    def test_a_large_non_json_or_non_object_body_is_capped_like_an_error_body(self):
        for name, reply in [
            ("non-JSON", FakeResponse(b"x" * 10_000)),
            ("not an object", FakeResponse(["y" * 10_000])),
        ]:
            with self.subTest(name):
                error = self.complete(self.chat(), reply=reply)
                self.assertLessEqual(len(error.metadata["raw_output"]), 4096)
                self.assertTrue(error.metadata["raw_output_truncated"])

    def test_a_missing_anthropic_sdk_records_that_no_request_was_sent(self):
        # Without the step's metadata the agent would count one model request that never went out.
        metadata = {"request_count": 0}
        messages = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]
        transport = AnthropicMessages("m", base_url="https://api.example", api_key_env="TEST_GUI_API_KEY")
        with (
            patch.dict(sys.modules, {"anthropic": None}),
            patch.dict("os.environ", {"TEST_GUI_API_KEY": "k"}),
            self.assertRaisesRegex(ProviderResponseError, "needs its SDK") as raised,
        ):
            transport.complete(messages, action_schema(), None, metadata)
        self.assertIs(raised.exception.metadata, metadata)
        self.assertEqual(metadata["request_count"], 0)

    def test_safe_raw_redacts_a_key_nested_in_dicts_and_lists(self):
        value = {"a": [SECRET, {"b": f"x {SECRET} y"}], "n": 3, "none": None}
        self.assertEqual(
            _safe_raw(value, SECRET), {"a": ["[REDACTED]", {"b": "x [REDACTED] y"}], "n": 3, "none": None}
        )
        self.assertEqual(_safe_raw(value, None), value)
        # Property names are evidence too; an escaped key is withheld there as well.
        named = {SECRET: 1, f"a{_unicode_escaped(SECRET)}": 2, "n": {f"x {SECRET}": 3}}
        self.assertEqual(_safe_raw(named, SECRET), {"[REDACTED]": 1, WITHHELD: 2, "n": {"x [REDACTED]": 3}})

    def test_responses_tolerates_null_output_and_content(self):
        base = {"id": "r", "model": "m", "status": "completed"}
        cases = [
            ("null output", {**base, "output": None}),
            ("null content", {**base, "output": [{"content": None}]}),
            ("output not a list", {**base, "output": "text"}),
            ("content not a list", {**base, "output": [{"content": "text"}]}),
        ]
        transport = OpenAIResponses("m", api_key_env="TEST_GUI_API_KEY")
        for name, payload in cases:
            with self.subTest(name):
                error = self.complete(transport, reply=FakeResponse(payload))
                self.assertIn("no action text", str(error))
                self.assertEqual(error.metadata["request_count"], 1)

    def test_response_fields_copied_into_metadata_are_redacted_too(self):
        echo = f"id-{SECRET}"
        base = {"id": echo, "model": echo, "usage": {"note": echo}}
        responses = {
            **base,
            "status": echo,
            "incomplete_details": {"reason": echo},
            "output": [{"content": [{"type": "output_text", "text": "x"}]}],
        }
        chat = {**base, **chat_reply("x", finish_reason=echo)}
        reply = SimpleNamespace(
            content=[],
            stop_reason=echo,
            id=echo,
            model=echo,
            usage=SimpleNamespace(model_dump=lambda **_: {"n": echo}),
        )
        client = SimpleNamespace(messages=SimpleNamespace(create=lambda **_: reply))
        for name, transport, payload in [
            ("responses", OpenAIResponses("m", api_key_env="TEST_GUI_API_KEY"), responses),
            ("chat", self.chat(), chat),
        ]:
            with self.subTest(name):
                error = self.complete(transport, reply=FakeResponse(payload))
                self.assertIn("[REDACTED]", json.dumps(error.metadata))
        with (
            self.subTest("anthropic"),
            patch("gui_agent.providers.anthropic_messages._make_client", return_value=client),
        ):
            transport = AnthropicMessages("m", base_url="https://api.example", api_key_env="TEST_GUI_API_KEY")
            error = self.complete(transport)
            self.assertIn("[REDACTED]", json.dumps(error.metadata))

    def test_anthropic_missing_key_and_empty_text_and_key_reuse(self):
        def client(*blocks):
            reply = SimpleNamespace(
                content=list(blocks), stop_reason="end_turn", id="i", model="m", usage=None
            )
            return SimpleNamespace(messages=SimpleNamespace(create=lambda **_: reply))

        transport = AnthropicMessages("m", base_url="https://api.example", api_key_env="TEST_GUI_API_KEY")
        with (
            patch.dict("os.environ", {}, clear=True),
            self.assertRaisesRegex(ProviderResponseError, "TEST_GUI_API_KEY"),
        ):
            transport.complete(MESSAGES, {}, None, {})
        empty = SimpleNamespace(type="text", text="")
        with (
            patch.dict("os.environ", {"TEST_GUI_API_KEY": SECRET}),
            patch("gui_agent.providers.anthropic_messages._make_client", return_value=client(empty)) as make,
        ):
            for _ in range(2):
                with self.assertRaisesRegex(ProviderResponseError, "no action text"):
                    transport.complete(MESSAGES, {}, None, {})
            # Built once with the first key; a later change of the variable does not rebuild it.
            with (
                patch.dict("os.environ", {"TEST_GUI_API_KEY": "rotated"}),
                self.assertRaises(ProviderResponseError),
            ):
                transport.complete(MESSAGES, {}, None, {})
        make.assert_called_once()
        self.assertEqual(make.call_args.args[0], SECRET)


def _decoded(value):
    """Every string in `value`, JSON escapes decoded, as a reader of the stored evidence could."""
    if isinstance(value, dict):
        return " ".join(_decoded(item) for pair in value.items() for item in pair)
    if isinstance(value, list):
        return " ".join(_decoded(item) for item in value)
    text = re.sub(r"\\u([0-9a-fA-F]{4})", lambda match: chr(int(match.group(1), 16)), str(value))
    return re.sub(r'\\(["\\/])', r"\1", text)


def _unicode_escaped(text):
    """`text` with every character as a JSON \\uXXXX escape: json.loads reads it back as `text`."""
    return "".join(f"\\u{ord(char):04x}" for char in text)


class EchoedCredentialTests(unittest.TestCase):
    """A reply that holds the configured key is refused before any action, register or message is built."""

    def refused(self, transport, payload, *, client=None, key=SECRET):
        metadata = {}
        with (
            patch.dict("os.environ", {"TEST_GUI_API_KEY": key}),
            patch("gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(payload)),
            patch("gui_agent.providers.anthropic_messages._make_client", return_value=client),
        ):
            with self.assertRaisesRegex(ProviderResponseError, "credential") as raised:
                transport.complete(MESSAGES, action_schema(), None, metadata)
        self.assertNotIn(key, _decoded([str(raised.exception), raised.exception.metadata]))
        self.assertEqual(raised.exception.metadata["request_count"], 1)

    def test_an_accepted_or_rejected_action_that_echoes_the_key_is_refused(self):
        chat = OpenAIChat("m", base_url="https://api.example/v1", api_key_env="TEST_GUI_API_KEY")
        typed = action(action_type="input_text", index=0, text=f"key {SECRET}")  # valid: would be typed
        unknown = action(action_type=SECRET)  # invalid: its error message would quote it
        escaped = typed.replace(SECRET, _unicode_escaped(SECRET))  # the same key, JSON-escaped
        mixed = typed.replace(SECRET, SECRET[:3] + _unicode_escaped(SECRET[3:]))  # partly escaped
        for name, content in (("valid", typed), ("invalid", unknown), ("escaped", escaped), ("mixed", mixed)):
            with self.subTest(name):
                self.refused(chat, chat_reply(content))
        responses = OpenAIResponses("gpt-6.1-sol", api_key_env="TEST_GUI_API_KEY")
        reply = {
            "id": "r",
            "model": "gpt-6.1-sol",
            "status": "completed",
            "output": [{"content": [{"type": "output_text", "text": typed}]}],
        }
        self.refused(responses, reply)

    def test_a_key_with_a_quote_is_not_kept_in_its_escaped_form(self):
        # The raw reply holds it as q\"uote-key: not the key as written, but the key once decoded.
        chat = OpenAIChat("m", base_url="https://api.example/v1", api_key_env="TEST_GUI_API_KEY")
        quoted = 'q"uote-key'
        self.refused(chat, chat_reply(action(action_type="input_text", index=0, text=quoted)), key=quoted)

    def test_normalized_credentials_are_refused_by_every_keyed_transport(self):
        for key in (SECRET, *SHORT_KEYS):
            encoded = "".join(chr(ord(char) + 0xFEE0) for char in key)
            for text in (encoded, _unicode_escaped(encoded)):
                raw = action(action_type="input_text", text="PAYLOAD").replace("PAYLOAD", text)
                chat = OpenAIChat("m", base_url="https://api.example/v1", api_key_env="TEST_GUI_API_KEY")
                responses = OpenAIResponses("m", api_key_env="TEST_GUI_API_KEY")
                content = [{"content": [{"type": "output_text", "text": raw}]}]
                reply = {"id": "r", "model": "m", "status": "completed", "output": content}
                message = SimpleNamespace(type="text", text=raw)
                tool = SimpleNamespace(type="tool_use", name="gui_action", input=json.loads(raw))
                for transport, payload, blocks, reason in (
                    (chat, chat_reply(raw), [], "end_turn"),
                    (responses, reply, [], "end_turn"),
                    (
                        AnthropicMessages(
                            "m", base_url="https://api.example", api_key_env="TEST_GUI_API_KEY"
                        ),
                        None,
                        [message],
                        "end_turn",
                    ),
                    (
                        AnthropicMessages(
                            "m",
                            base_url="https://api.example",
                            api_key_env="TEST_GUI_API_KEY",
                            structured_mode="tool",
                        ),
                        None,
                        [tool],
                        "tool_use",
                    ),
                ):
                    sdk_reply = SimpleNamespace(
                        content=blocks, stop_reason=reason, id="r", model="m", usage=None
                    )
                    client = SimpleNamespace(messages=SimpleNamespace(create=Mock(return_value=sdk_reply)))
                    with self.subTest(
                        key_length=len(key), transport=type(transport).__name__, escaped=text != encoded
                    ):
                        self.refused(transport, payload, client=client, key=key)

    def test_normalized_credentials_are_withheld_from_nested_metadata(self):
        encoded = "".join(chr(ord(char) + 0xFEE0) for char in SECRET)
        for text in (encoded, _unicode_escaped(encoded)):
            with self.subTest(escaped=text != encoded):
                self.assertEqual(_safe_raw({text: [text]}, SECRET), {WITHHELD: [WITHHELD]})
        ordinary = {"text": "Schönberg café", "n": 2}
        self.assertEqual(_safe_raw(ordinary, SECRET), ordinary)

    @unittest.skipUnless(
        importlib.util.find_spec("numpy") and importlib.util.find_spec("PIL"), "needs numpy and Pillow"
    )
    def test_normalized_key_is_refused_before_adapter_and_safe_to_persist_and_replay(self):
        import numpy as np

        from gui_agent.android_env import AndroidWorldEnvironment

        field = SimpleNamespace(
            bbox_pixels=SimpleNamespace(x_min=0, y_min=0, x_max=100, y_max=100),
            text="Name",
            content_description="",
            hint_text="",
            class_name="EditText",
            is_editable=True,
            is_clickable=True,
            is_enabled=True,
            is_focused=True,
            resource_id=None,
        )
        encoded = "".join(chr(ord(char) + 0xFEE0) for char in SECRET)
        for text in (encoded, _unicode_escaped(encoded)):
            raw = action(action_type="input_text", text="PAYLOAD").replace("PAYLOAD", text)
            native = SimpleNamespace(
                get_state=lambda **_: SimpleNamespace(
                    ui_elements=[field], pixels=np.zeros((100, 100, 3), np.uint8)
                ),
                execute_action=Mock(),
            )
            adapter = AndroidWorldEnvironment(native, None)
            adapter._foreground_package = lambda: None
            module = ModuleType("android_world.env.json_action")
            module.JSONAction = lambda **kwargs: kwargs
            policy = create_policy(
                "openai-compatible",
                "m",
                base_url="https://api.example/v1",
                api_key_env="TEST_GUI_API_KEY",
                images=False,
            )
            replies = [
                FakeResponse({"model": "m", **chat_reply(raw)}),
                FakeResponse(
                    {"model": "m", **chat_reply(action(action_type="input_text", text="Schönberg café"))}
                ),
            ]
            with (
                self.subTest(escaped=text != encoded),
                tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp,
                patch.dict(sys.modules, {"android_world.env.json_action": module}),
                patch.dict("os.environ", {"TEST_GUI_API_KEY": SECRET}),
                patch("gui_agent.providers.http._open_no_redirect", side_effect=replies) as send,
            ):
                agent = GuiAgent(adapter, policy, tmp)
                result = agent.step("Enter the text.")
                native.execute_action.assert_not_called()
                self.assertIn("credential", agent.trace[0]["result"]["error"])
                agent.step("Enter the text.")
                native.execute_action.assert_called_once()  # only the subsequent non-secret typing
                self.assertEqual(agent.trace[-1]["result"]["typed_as"], "Schonberg cafe")
                persisted = "".join(p.read_text() for p in Path(tmp).glob("*.json*"))
                replay = send.call_args.args[0].data.decode()
                kept = persisted + replay + json.dumps(result.data)
                for forbidden in (SECRET, encoded, _unicode_escaped(encoded)):
                    self.assertNotIn(forbidden, _decoded(kept))

    def test_non_secret_accented_typing_keeps_normalized_feedback(self):
        from gui_agent.android_env import device_typed

        raw = action(action_type="input_text", text="Schönberg café")
        policy = create_policy(
            "openai-compatible",
            "m",
            base_url="https://api.example/v1",
            api_key_env="TEST_GUI_API_KEY",
            images=False,
        )
        with (
            patch.dict("os.environ", {"TEST_GUI_API_KEY": SECRET}),
            patch(
                "gui_agent.providers.http._open_no_redirect",
                return_value=FakeResponse({"model": "m", **chat_reply(raw)}),
            ),
        ):
            chosen, _ = policy.decide("Enter text", Observation([{"editable": True, "enabled": True}]), [])
        self.assertEqual(chosen["text"], "Schönberg café")
        self.assertEqual(device_typed(chosen["text"]), "Schonberg cafe")

    def test_a_request_id_cut_inside_the_key_keeps_no_part_of_it(self):
        request_id = "r" * 194 + SECRET  # the 200-character cap falls inside the key
        error = urllib.error.HTTPError("u", 500, "x", {"x-request-id": request_id}, io.BytesIO(b"{}"))

        class ServerError(Exception):
            status_code, body = 500, None

        def fail(**_):
            exc = ServerError()
            exc.request_id = request_id
            raise exc

        client = SimpleNamespace(messages=SimpleNamespace(create=fail))
        for transport in (
            OpenAIChat("m", base_url="https://api.example/v1", api_key_env="TEST_GUI_API_KEY"),
            AnthropicMessages("m", base_url="https://api.example", api_key_env="TEST_GUI_API_KEY"),
        ):
            metadata = {}
            with (
                self.subTest(type(transport).__name__),
                patch.dict("os.environ", {"TEST_GUI_API_KEY": SECRET}),
                patch("gui_agent.providers.http._open_no_redirect", side_effect=error),
                patch("gui_agent.providers.anthropic_messages._make_client", return_value=client),
            ):
                with self.assertRaises(ProviderResponseError):
                    transport.complete(MESSAGES, {}, None, metadata)
                kept = metadata["request_id"]
                self.assertLessEqual(len(kept), 200)
                self.assertFalse([k for k in range(2, len(SECRET)) if SECRET[:k] in kept], kept[-12:])

    def test_a_key_with_a_line_break_is_refused_before_any_request(self):
        # urllib and the SDK reject such a header with a message that quotes it, key included, and the
        # agent stores exception messages in the trace. A trailing newline is common in key files.
        key = SECRET + "\n"

        def reject(request, timeout):
            raise ValueError(f"Invalid header value {request.get_header('Authorization')!r}")

        sent = Mock(side_effect=reject)
        client = SimpleNamespace(messages=SimpleNamespace(create=sent))
        for transport in (
            OpenAIChat("m", base_url="https://api.example/v1", api_key_env="TEST_GUI_API_KEY"),
            OpenAIResponses("m", api_key_env="TEST_GUI_API_KEY"),
            AnthropicMessages("m", base_url="https://api.example", api_key_env="TEST_GUI_API_KEY"),
        ):
            metadata = {"request_count": 0}
            with (
                self.subTest(type(transport).__name__),
                patch.dict("os.environ", {"TEST_GUI_API_KEY": key}),
                patch("gui_agent.providers.http._open_no_redirect", sent),
                patch("gui_agent.providers.anthropic_messages._make_client", return_value=client),
            ):
                with self.assertRaisesRegex(ProviderResponseError, "TEST_GUI_API_KEY.*line break") as raised:
                    transport.complete(MESSAGES, {}, None, metadata)
                self.assertNotIn(SECRET, _decoded([str(raised.exception), raised.exception.metadata]))
                self.assertEqual(metadata["request_count"], 0)
        sent.assert_not_called()

    def test_a_short_configured_key_is_refused_like_a_long_one(self):
        # Length says nothing about whether a key is secret: 7 and 8 characters are treated alike.
        chat = OpenAIChat("m", base_url="https://api.example/v1", api_key_env="TEST_GUI_API_KEY")
        for key in SHORT_KEYS:
            with self.subTest(length=len(key)):
                typed = action(action_type="input_text", index=0, text=f"key {key}")
                self.refused(chat, chat_reply(typed), key=key)

    def test_only_a_documented_placeholder_value_is_exempt_from_the_refusal(self):
        # Local servers that need some key take a conventional dummy value; it is not a secret.
        chat = OpenAIChat("m", base_url="https://api.example/v1", api_key_env="TEST_GUI_API_KEY")
        for key in ("EMPTY", "lm-studio", "ollama", "sk-no-key-required"):
            typed = action(action_type="input_text", index=0, text=f"Served by {key}")
            with (
                self.subTest(key),
                patch.dict("os.environ", {"TEST_GUI_API_KEY": key}),
                patch(
                    "gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(chat_reply(typed))
                ),
            ):
                self.assertEqual(chat.complete(MESSAGES, action_schema(), None, {}), typed)
        # Matched exactly: another spelling is a credential like any other.
        self.refused(chat, chat_reply(action(action_type="input_text", index=0, text="empty")), key="empty")

    def test_a_key_returned_as_a_property_name_is_not_stored(self):
        # Redaction must cover dictionary keys as well as values (here an echo inside usage).
        reply = chat_reply(action()) | {
            "usage": {"prompt_tokens": 2, SECRET: 3, f"x-{SECRET}-y": {SECRET: 1}}
        }
        metadata = {}
        with (
            patch.dict("os.environ", {"TEST_GUI_API_KEY": SECRET}),
            patch("gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(reply)),
        ):
            OpenAIChat("m", base_url="https://api.example/v1", api_key_env="TEST_GUI_API_KEY").complete(
                MESSAGES, action_schema(), None, metadata
            )
        self.assertNotIn(SECRET, _decoded(metadata))
        self.assertEqual(metadata["usage"]["prompt_tokens"], 2)

    def test_an_anthropic_tool_call_that_echoes_the_key_is_refused(self):
        call = SimpleNamespace(type="tool_use", name="gui_action", input=json.loads(action(text=SECRET)))
        reply = SimpleNamespace(content=[call], stop_reason="tool_use", id="i", model="m", usage=None)
        client = SimpleNamespace(messages=SimpleNamespace(create=lambda **_: reply))
        transport = AnthropicMessages(
            "m", base_url="https://api.example", api_key_env="TEST_GUI_API_KEY", structured_mode="tool"
        )
        self.refused(transport, None, client=client)

    def test_an_echoed_key_never_reaches_the_device_or_the_trace(self):
        class Device:
            def __init__(self):
                self.actions = []

            def observe(self):
                # An editable field, so the echoed key would be a valid input_text action.
                return Observation([{"text": "Name", "editable": True, "enabled": True}])

            def execute(self, chosen):
                self.actions.append(chosen)
                return {"submitted_to_environment": True}

        for key in (SECRET, *SHORT_KEYS):
            reply = {
                "id": "r",
                "model": "gpt-6.1-sol",
                "status": "completed",
                "output": [
                    {"content": [{"type": "output_text", "text": action(action_type="input_text", text=key)}]}
                ],
            }
            device = Device()
            policy = create_policy("openai", "gpt-6.1-sol", api_key_env="TEST_GUI_API_KEY", images=False)
            with (
                self.subTest(length=len(key)),
                tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp,
                patch.dict("os.environ", {"TEST_GUI_API_KEY": key}),
                patch("gui_agent.providers.http._open_no_redirect", return_value=FakeResponse(reply)),
            ):
                result = GuiAgent(device, policy, tmp, max_errors=1).step("Goal")
                files = {path.name: path.read_text(encoding="utf-8") for path in Path(tmp).glob("*.json*")}
                self.assertLessEqual({"trace.jsonl", "step_in_progress.json"}, set(files))
                written = "".join(files.values())
                self.assertEqual(device.actions, [])
                self.assertEqual(result.data["stop_reason"], "error_budget")
                self.assertIn("credential", written)
                self.assertNotIn(key, written)

        # A key that ends in a newline: the HTTP library's error quotes the header, and the agent
        # stores error messages in the trace.
        def reject(request, timeout):
            raise ValueError(f"Invalid header value {request.get_header('Authorization')!r}")

        policy = create_policy("openai", "gpt-6.1-sol", api_key_env="TEST_GUI_API_KEY", images=False)
        with (
            tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp,
            patch.dict("os.environ", {"TEST_GUI_API_KEY": SECRET + "\n"}),
            patch("gui_agent.providers.http._open_no_redirect", side_effect=reject),
        ):
            GuiAgent(Device(), policy, tmp, max_errors=1).step("Goal")
            written = "".join(path.read_text(encoding="utf-8") for path in Path(tmp).glob("*.json*"))
        self.assertNotIn(SECRET, written)
        self.assertIn("line break", written)

    def test_an_error_body_that_holds_the_key_in_escapes_is_not_kept(self):
        for name, key_text, size in (
            ("whole, escaped", _unicode_escaped(SECRET), 10),
            ("cut inside the escapes", _unicode_escaped(SECRET), 4096 - 16),
        ):
            body = ('{"error": "bad key ' + "x" * (size - 19) + key_text + '"}').encode()
            error = urllib.error.HTTPError(
                "https://api.example/v1/chat/completions", 401, "x", None, io.BytesIO(body)
            )
            metadata = {}
            with (
                self.subTest(name),
                patch.dict("os.environ", {"TEST_GUI_API_KEY": SECRET}),
                patch("gui_agent.providers.http._open_no_redirect", side_effect=error),
                self.assertRaises(ProviderResponseError),
            ):
                OpenAIChat("m", base_url="https://api.example/v1", api_key_env="TEST_GUI_API_KEY").complete(
                    MESSAGES, {}, None, metadata
                )
            kept = _decoded(metadata["raw_output"])
            self.assertNotIn(SECRET, kept)
            # Nothing after the padding may start the key, not even before a cut escape.
            self.assertNotIn(SECRET[:2], kept[kept.rfind("x") + 1 :])

    def test_an_error_body_cut_inside_the_key_keeps_no_part_of_it(self):
        # The body is read up to 4096 bytes; here the key starts 6 bytes before that cut.
        body = ("x" * 4090 + SECRET + "y" * 100).encode()
        error = urllib.error.HTTPError(
            "https://api.example/v1/chat/completions", 500, "x", None, io.BytesIO(body)
        )
        metadata = {}
        with (
            patch.dict("os.environ", {"TEST_GUI_API_KEY": SECRET}),
            patch("gui_agent.providers.http._open_no_redirect", side_effect=error),
            self.assertRaises(ProviderResponseError),
        ):
            OpenAIChat("m", base_url="https://api.example/v1", api_key_env="TEST_GUI_API_KEY").complete(
                MESSAGES, {}, None, metadata
            )
        kept = metadata["raw_output"]
        self.assertTrue(metadata["raw_output_truncated"])
        self.assertFalse([k for k in range(1, len(SECRET)) if kept.endswith(SECRET[:k])], kept[-12:])

    def test_an_sdk_error_body_cut_inside_the_key_keeps_no_part_of_it(self):
        class ServerError(Exception):
            status_code, request_id, body = 500, None, "x" * 4090 + SECRET + "y" * 100

        def fail(**_):
            raise ServerError()

        client = SimpleNamespace(messages=SimpleNamespace(create=fail))
        transport = AnthropicMessages("m", base_url="https://api.example", api_key_env="TEST_GUI_API_KEY")
        metadata = {}
        with (
            patch.dict("os.environ", {"TEST_GUI_API_KEY": SECRET}),
            patch("gui_agent.providers.anthropic_messages._make_client", return_value=client),
            self.assertRaises(ProviderResponseError),
        ):
            transport.complete(MESSAGES, {}, None, metadata)
        kept = metadata["raw_output"]
        self.assertTrue(metadata["raw_output_truncated"])
        self.assertFalse([k for k in range(1, len(SECRET)) if kept.endswith(SECRET[:k])], kept[-12:])


if __name__ == "__main__":
    unittest.main()
