import sys
import unittest
from pathlib import Path

from core.mcp_client import MCPClientManager

ECHO_SERVER = Path(__file__).parent / "fixtures" / "echo_server.py"


class TestMCPClientManager(unittest.IsolatedAsyncioTestCase):
    async def test_connect_list_and_call_tool(self):
        """Connects to a real stdio server, lists its tools and calls one."""
        manager = MCPClientManager()
        try:
            await manager.connect_to_server("echo", sys.executable, [str(ECHO_SERVER)])

            tools = await manager.list_tools()
            self.assertEqual([tool.name for tool in tools], ["echo"])

            result = await manager.call_tool("echo", {"message": "hello"})
            self.assertEqual(result.content[0].text, "hello")

            self.assertIsNone(await manager.call_tool("unknown", {}))
        finally:
            await manager.cleanup()


if __name__ == "__main__":
    unittest.main()
