from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from voidbot.agent import AgentRuntime
from voidbot.config import AppConfig, ProviderConfig
from voidbot.context import ContextBuilder
from voidbot.gateway.messages import InboundMessageContext
from voidbot.models import LLMResponse, ToolCall
from voidbot.session import SessionStore
from voidbot.tools import build_default_tool_registry


class FakeProvider:
    def __init__(self, model_name: str) -> None:
        self.calls = 0
        self.model_name = model_name

    def chat(
        self, messages: list[dict], tools: list[dict] | None = None
    ) -> LLMResponse:
        self.calls += 1
        if self.calls == 1:
            return LLMResponse(
                content="I should inspect the workspace first.",
                tool_calls=[
                    ToolCall(id="tool-1", name="list_dir", arguments={"path": "."})
                ],
            )
        return LLMResponse(content=f"I checked the workspace with {self.model_name}.")


class FakeProviderManager:
    def __init__(self) -> None:
        self.profiles = {
            "1": ProviderConfig(
                id="1",
                preset="openai_chatgpt",
                api_key="key-1",
                model="model-one",
                label="Model One",
            ),
            "2": ProviderConfig(
                id="2",
                preset="zhipu_coding_plan",
                api_key="key-2",
                model="model-two",
                label="Model Two",
            ),
        }

    def list_profiles(self) -> list[ProviderConfig]:
        return [self.profiles["1"], self.profiles["2"]]

    def get_profile(self, provider_id: str | None = None) -> ProviderConfig:
        key = provider_id or "1"
        if key not in self.profiles:
            raise ValueError(f"unknown provider id '{key}', expected one of: 1, 2")
        return self.profiles[key]

    def describe(self, provider_id: str | None = None) -> dict[str, str]:
        profile = self.get_profile(provider_id)
        return {
            "id": profile.id,
            "preset": profile.preset,
            "label": profile.label or profile.preset,
            "model": profile.model or "(default)",
        }

    def build(self, provider_id: str | None = None) -> FakeProvider:
        profile = self.get_profile(provider_id)
        return FakeProvider(profile.model or "(default)")


class AgentRuntimeTests(unittest.TestCase):
    def _make_runtime(self, workspace: Path) -> AgentRuntime:
        config = AppConfig(
            api_key="test-key",
            workspace=workspace,
            database_path=workspace / ".voidbot/voidbot.db",
            default_provider="1",
            max_iterations=4,
        )
        return AgentRuntime(
            config=config,
            providers=FakeProviderManager(),
            session=SessionStore(config.storage_path),
            tools=build_default_tool_registry(workspace),
            context_builder=ContextBuilder(config),
        )

    def test_run_turn_executes_tool_loop(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            workspace = Path(temp_dir)
            (workspace / "hello.txt").write_text("hello", encoding="utf-8")
            runtime = self._make_runtime(workspace)

            inbound = InboundMessageContext(
                session_id="main",
                raw_body="Inspect the repo",
                body_for_agent="Inspect the repo",
            )
            result = runtime.run_turn(inbound)

            self.assertEqual(result.reply, "I checked the workspace with model-one.")
            self.assertEqual(result.provider_id, "1")
            self.assertEqual(result.model_name, "model-one")
            self.assertEqual(len(result.tool_events), 1)
            self.assertEqual(result.tool_events[0]["tool_name"], "list_dir")
            history = runtime.session.load_history(limit=10, session_id="main")
            self.assertEqual(history[0]["role"], "user")
            self.assertEqual(history[-1]["role"], "assistant")

    def test_session_history_is_isolated_by_session_id(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            workspace = Path(temp_dir)
            runtime = self._make_runtime(workspace)

            runtime.session.append(
                {"role": "user", "content": "from main"},
                session_id="main",
            )
            runtime.session.append(
                {"role": "user", "content": "from feishu"},
                session_id="feishu:oc_demo",
            )

            main_history = runtime.session.load_history(limit=10, session_id="main")
            feishu_history = runtime.session.load_history(
                limit=10,
                session_id="feishu:oc_demo",
            )

        self.assertEqual(main_history[0]["content"], "from main")
        self.assertEqual(feishu_history[0]["content"], "from feishu")

    def test_models_command_lists_available_providers(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            runtime = self._make_runtime(Path(temp_dir))
            inbound = InboundMessageContext(
                session_id="main",
                raw_body="/models",
                body_for_agent="/models",
            )

            result = runtime.run_turn(inbound)

        self.assertIn("Available models", result.reply)
        self.assertIn("1. Model One", result.reply)
        self.assertIn("2. Model Two", result.reply)
        self.assertEqual(result.provider_id, "1")

    def test_models_command_uses_chinese_when_locale_is_zh(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            runtime = self._make_runtime(Path(temp_dir))
            inbound = InboundMessageContext(
                session_id="main",
                raw_body="/models",
                body_for_agent="/models",
            )

            with patch.dict("os.environ", {"VOIDBOT_LANG": "zh-CN"}, clear=False):
                result = runtime.run_turn(inbound)

        self.assertIn("可用模型列表", result.reply)

    def test_use_command_switches_provider_for_session(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            runtime = self._make_runtime(Path(temp_dir))
            switch = InboundMessageContext(
                session_id="main",
                raw_body="/use 2",
                body_for_agent="/use 2",
            )
            switch_result = runtime.run_turn(switch)

            followup = InboundMessageContext(
                session_id="main",
                raw_body="continue",
                body_for_agent="continue",
            )
            result = runtime.run_turn(followup)
            state = runtime.session.get_session_state("main")

        self.assertIsNotNone(state)
        self.assertEqual(state.provider_id, "2")
        self.assertEqual(result.provider_id, "2")
        self.assertEqual(result.model_name, "model-two")
        self.assertIn("Switched to model 2", switch_result.reply)
        self.assertIn("model-two", result.reply)


if __name__ == "__main__":
    unittest.main()
