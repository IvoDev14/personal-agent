"""Connection management for MCP servers."""

from contextlib import AsyncExitStack
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import CallToolResult, Tool


class MCPClientManager:
    """Manages connections to MCP servers."""

    def __init__(self) -> None:
        self.sessions: dict[str, ClientSession] = {}
        self.exit_stack = AsyncExitStack()

    async def connect_to_server(self, name: str, command: str, args: list[str]) -> None:
        """Connects to an MCP server via stdio."""
        server_params = StdioServerParameters(command=command, args=args, env=None)

        read, write = await self.exit_stack.enter_async_context(stdio_client(server_params))
        session = await self.exit_stack.enter_async_context(ClientSession(read, write))
        await session.initialize()

        self.sessions[name] = session
        print(f"✅ Connected to MCP server: {name}")

    async def list_tools(self) -> list[Tool]:
        """Aggregates tools from all connected servers."""
        all_tools: list[Tool] = []
        for session in self.sessions.values():
            result = await session.list_tools()
            all_tools.extend(result.tools)
        return all_tools

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> CallToolResult | None:
        """Calls a tool on the first server that exposes it, or returns None if none does."""
        for session in self.sessions.values():
            result = await session.list_tools()
            if any(tool.name == name for tool in result.tools):
                return await session.call_tool(name, arguments)
        return None

    async def cleanup(self) -> None:
        """Closes all connections."""
        await self.exit_stack.aclose()
