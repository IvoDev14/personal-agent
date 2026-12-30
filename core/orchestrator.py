"""Agent orchestration: MCP module loading and the ReAct loop."""

import json
import logging
from pathlib import Path
from typing import Any

from google.genai import types
from mcp.types import CallToolResult, Tool

from config.prompts import SYSTEM_PROMPT
from config.settings import MAX_STEPS, MODEL_NAME, MODULES_DIR, TEMPERATURE
from core.client import get_client
from core.mcp_client import MCPClientManager

logger = logging.getLogger(__name__)


class Orchestrator:
    """Connects the LLM to MCP tools and drives the ReAct loop."""

    def __init__(self) -> None:
        self.client = get_client()
        self.mcp_manager = MCPClientManager()
        self.mcp_tools: list[Tool] = []
        self.system_instruction = ""
        self.chat_session = None

    async def start(self) -> None:
        """Initializes MCP connections and prepares the agent."""
        print("🚀 Starting Agent Orchestrator...")

        await self._load_modules()

        self.mcp_tools = await self.mcp_manager.list_tools()
        self.system_instruction = SYSTEM_PROMPT.format(
            tool_definitions=self._format_tools_for_prompt(self.mcp_tools)
        )
        self.chat_session = self._create_chat_session()
        print("✅ Agent ready!")

    async def process_query(self, user_query: str) -> str:
        """Executes the ReAct loop for a single query."""
        if not self.chat_session:
            return "❌ Error: Orchestrator not started. Call start() first."

        response = self.chat_session.send_message(user_query)

        for _ in range(MAX_STEPS):
            try:
                logger.debug("Raw LLM response:\n%s", response.text)

                try:
                    data = json.loads(self._clean_response(response.text))
                except json.JSONDecodeError:
                    print(f"❌ JSON Error. Raw: {response.text}")
                    response = self.chat_session.send_message(
                        "SYSTEM ERROR: Invalid JSON format. Please output strictly valid JSON."
                    )
                    continue

                function_call = data.get("FunctionCalling")
                if function_call and function_call.get("name"):
                    response = await self._execute_tool(function_call)
                elif data.get("text"):
                    return f"Agent says: {data['text']}"
                else:
                    response = self.chat_session.send_message(
                        "SYSTEM ERROR: Invalid JSON format. Missing 'FunctionCalling' or 'text'."
                    )
            except Exception as e:
                return f"Critical System Error during ReAct loop: {e}"

        return "Agent reached maximum steps without a final answer."

    async def stop(self) -> None:
        """Cleans up resources."""
        await self.mcp_manager.cleanup()
        print("🛑 Orchestrator stopped.")

    async def _load_modules(self) -> None:
        """Connects to every MCP server declared in the modules directory."""
        if not MODULES_DIR.exists():
            print("⚠️ 'modules' directory not found.")
            return

        for module_dir in MODULES_DIR.iterdir():
            config_path = module_dir / "mcp.json"
            if module_dir.is_dir() and config_path.exists():
                await self._load_module(module_dir.name, config_path)

    async def _load_module(self, name: str, config_path: Path) -> None:
        """Connects to the MCP server described by a single mcp.json file."""
        try:
            with open(config_path) as f:
                config = json.load(f)

            command = config.get("command")
            if not command:
                print(f"⚠️ Warning: 'command' missing in {config_path}")
                return

            await self.mcp_manager.connect_to_server(name, command, config.get("args", []))
        except json.JSONDecodeError:
            print(f"❌ Error: Invalid JSON in {config_path}")
        except Exception as e:
            print(f"❌ Error loading module {name}: {e}")

    def _create_chat_session(self):
        """Creates the chat, seeding the system prompt as the first exchange."""
        return self.client.chats.create(
            model=MODEL_NAME,
            config=types.GenerateContentConfig(temperature=TEMPERATURE),
            history=[
                types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=self.system_instruction)],
                ),
                types.Content(
                    role="model",
                    parts=[
                        types.Part.from_text(
                            text="I understand. I am ready to act as the "
                            "function-calling agent using JSON."
                        )
                    ],
                ),
            ],
        )

    async def _execute_tool(self, function_call: dict[str, Any]):
        """Runs a tool via MCP and returns the model's response to the observation."""
        name = function_call["name"]
        attributes = function_call.get("attributes", {})
        print(f"🔄 Agent requires action: {name} with args: {attributes}")

        try:
            result = await self.mcp_manager.call_tool(name, attributes)
            observation = self._extract_text(result)
            print(f"   -> Observation: {observation}")
            return self.chat_session.send_message(f"OBSERVATION: {observation}")
        except Exception as e:
            error_msg = f"Tool execution failed: {e}"
            print(f"❌ {error_msg}")
            return self.chat_session.send_message(f"SYSTEM ERROR: {error_msg}")

    @staticmethod
    def _extract_text(result: CallToolResult) -> str:
        """Concatenates the text blocks of an MCP tool result."""
        return "".join(block.text for block in result.content or [] if block.type == "text")

    @staticmethod
    def _format_tools_for_prompt(tools: list[Tool]) -> str:
        """Formats MCP tools into a JSON-like schema string for the prompt."""
        tool_list = [
            {
                "name": tool.name,
                "description": tool.description,
                "attributes": tool.inputSchema.get("properties", {}),
                "required_attributes": tool.inputSchema.get("required", []),
            }
            for tool in tools
        ]
        return json.dumps({"tools": tool_list}, indent=2)

    @staticmethod
    def _clean_response(text: str) -> str:
        """Strips markdown code fences from a JSON response."""
        text = text.strip()
        if text.startswith("```json"):
            text = text[7:]
        elif text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        return text.strip()
