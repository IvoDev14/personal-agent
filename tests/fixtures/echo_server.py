"""Minimal MCP server used by the tests."""

from mcp.server.fastmcp import FastMCP

server = FastMCP("echo")


@server.tool()
def echo(message: str) -> str:
    """Returns the message it receives."""
    return message


if __name__ == "__main__":
    server.run()
