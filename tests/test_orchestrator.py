import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from config.settings import MAX_STEPS
from core.orchestrator import Orchestrator


def reply(payload) -> SimpleNamespace:
    """Builds a fake model response from a dict or raw string."""
    return SimpleNamespace(text=payload if isinstance(payload, str) else json.dumps(payload))


def tool_call(name: str, **attributes) -> SimpleNamespace:
    return reply({"FunctionCalling": {"name": name, "attributes": attributes}, "text": None})


class TestReActLoop(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        with patch("core.orchestrator.get_client"):
            self.agent = Orchestrator()
        self.agent.chat_session = MagicMock()
        self.agent.mcp_manager = AsyncMock()
        self.send = self.agent.chat_session.send_message

    async def test_requires_start(self):
        self.agent.chat_session = None
        self.assertIn("not started", await self.agent.process_query("hi"))

    async def test_returns_final_answer_inside_code_fence(self):
        self.send.side_effect = [reply('```json\n{"text": "done"}\n```')]
        self.assertEqual(await self.agent.process_query("hi"), "Agent says: done")

    async def test_feeds_tool_result_back_to_model(self):
        self.agent.mcp_manager.call_tool.return_value = SimpleNamespace(
            content=[SimpleNamespace(type="text", text="file.txt")]
        )
        self.send.side_effect = [tool_call("list", path="."), reply({"text": "one file"})]

        self.assertEqual(await self.agent.process_query("ls"), "Agent says: one file")
        self.agent.mcp_manager.call_tool.assert_awaited_once_with("list", {"path": "."})
        self.send.assert_called_with("OBSERVATION: file.txt")

    async def test_reports_tool_failure_to_model(self):
        self.agent.mcp_manager.call_tool.side_effect = RuntimeError("boom")
        self.send.side_effect = [tool_call("list"), reply({"text": "sorry"})]

        self.assertEqual(await self.agent.process_query("ls"), "Agent says: sorry")
        self.send.assert_called_with("SYSTEM ERROR: Tool execution failed: boom")

    async def test_asks_model_to_fix_invalid_json(self):
        self.send.side_effect = [reply("not json"), reply({"text": "fixed"})]

        self.assertEqual(await self.agent.process_query("hi"), "Agent says: fixed")
        self.assertIn("Invalid JSON format", self.send.call_args.args[0])

    async def test_stops_after_max_steps(self):
        self.send.return_value = reply({"thought": "hmm"})

        self.assertIn("maximum steps", await self.agent.process_query("hi"))
        self.assertEqual(self.send.call_count, MAX_STEPS + 1)


if __name__ == "__main__":
    unittest.main()
