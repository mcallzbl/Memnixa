from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from voidbot.agent import AgentRuntime
from voidbot.config import AppConfig
from voidbot.context import ContextBuilder
from voidbot.gateway.messages import InboundMessageContext
from voidbot.models import LLMResponse, ToolCall
from voidbot.session import SessionStore
from voidbot.tools import build_default_tool_registry


class FakeProvider:
    def __init__(self) -> None:
        self.calls = 0
        self.model_name = "fake-model"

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
        return LLMResponse(content="I checked the workspace and finished.")


class AgentRuntimeTests(unittest.TestCase):
    def test_run_turn_executes_tool_loop(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            workspace = Path(temp_dir)
            (workspace / "hello.txt").write_text("hello", encoding="utf-8")
            config = AppConfig(
                api_key="test-key",
                workspace=workspace,
                session_file=workspace / ".voidbot/session.jsonl",
                max_iterations=4,
            )
            runtime = AgentRuntime(
                config=config,
                provider=FakeProvider(),
                session=SessionStore(config.session_file),
                tools=build_default_tool_registry(workspace),
                context_builder=ContextBuilder(config),
            )

            inbound = InboundMessageContext(
                session_id="main",
                raw_body="Inspect the repo",
                body_for_agent="Inspect the repo",
            )
            result = runtime.run_turn(inbound)

            self.assertEqual(result.reply, "I checked the workspace and finished.")
            self.assertEqual(len(result.tool_events), 1)
            self.assertEqual(result.tool_events[0]["tool_name"], "list_dir")
            history = runtime.session.load_history(limit=10, session_id="main")
            self.assertEqual(history[0]["role"], "user")
            self.assertEqual(history[-1]["role"], "assistant")

    def test_session_history_is_isolated_by_session_id(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            workspace = Path(temp_dir)
            config = AppConfig(
                api_key="test-key",
                workspace=workspace,
                session_file=workspace / ".voidbot/session.jsonl",
            )
            runtime = AgentRuntime(
                config=config,
                provider=FakeProvider(),
                session=SessionStore(config.session_file),
                tools=build_default_tool_registry(workspace),
                context_builder=ContextBuilder(config),
            )

            runtime.session.append(
                {"role": "user", "content": "from main"}, session_id="main"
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


if __name__ == "__main__":
    unittest.main()
