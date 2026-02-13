"""
Pytest fixture that provides an MCPAgent for natural language testing.

Connects to any MCP server (local stdio or remote SSE), discovers available
tools, and provides an agent that accepts plain English instructions and uses
Claude to decide which MCP tools to call.

Configuration via environment variables:
    ANTHROPIC_API_KEY  - required for the LLM agent
    MCP_TRANSPORT      - "stdio" (default) or "sse"

  For stdio (local server):
    MCP_SERVER_DIR     - root directory of the MCP server project
    MCP_SERVER_SCRIPT  - script path relative to MCP_SERVER_DIR (default: server.py)
    MCP_SERVER_PYTHON  - python binary relative to MCP_SERVER_DIR
                         (default: .venv/bin/python)

  For sse (remote server):
    MCP_SERVER_URL     - full URL of the SSE endpoint
                         (e.g. http://localhost:8000/sse)
"""

import os
import pytest
from contextlib import AsyncExitStack
from pathlib import Path

import anthropic
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.sse import sse_client


MODEL = os.environ.get("MCP_AGENT_MODEL", "claude-sonnet-4-5-20250929")
MAX_AGENT_TURNS = int(os.environ.get("MCP_AGENT_MAX_TURNS", "15"))


class MCPAgent:
    """
    Agentic test driver: takes natural language instructions, uses Claude
    to plan and execute MCP tool calls, and returns results.
    """

    def __init__(self, session: ClientSession, llm: anthropic.AsyncAnthropic):
        self.session = session
        self.llm = llm
        self._tools: list[dict] | None = None

    async def _get_tools(self) -> list[dict]:
        """Discover MCP tools and convert to Anthropic tool format."""
        if self._tools is None:
            result = await self.session.list_tools()
            self._tools = []
            for tool in result.tools:
                self._tools.append({
                    "name": tool.name,
                    "description": tool.description or "",
                    "input_schema": tool.inputSchema,
                })
        return self._tools

    async def _call_mcp_tool(self, name: str, arguments: dict) -> str:
        """Execute a single MCP tool call and return the text result."""
        result = await self.session.call_tool(name, arguments)
        parts = []
        for block in result.content:
            if hasattr(block, "text"):
                parts.append(block.text)
        return "\n".join(parts) if parts else ""

    async def execute(self, instruction: str) -> str:
        """
        Send a natural language instruction to Claude. Claude will use
        the available MCP tools to carry it out. Returns Claude's final
        text response summarising what it did.
        """
        tools = await self._get_tools()
        messages = [{"role": "user", "content": instruction}]

        for _ in range(MAX_AGENT_TURNS):
            response = await self.llm.messages.create(
                model=MODEL,
                max_tokens=1024,
                system=(
                    "You are a mobile test automation agent. "
                    "Use the provided tools to carry out the user's instruction on the device. "
                    "Call tools as needed, then reply with a short summary of what you did."
                ),
                tools=tools,
                messages=messages,
            )

            # Collect all tool calls from the response
            tool_calls = [b for b in response.content if b.type == "tool_use"]

            if not tool_calls:
                # No more tool calls — return Claude's final text
                text_parts = [b.text for b in response.content if b.type == "text"]
                return "\n".join(text_parts)

            # Add assistant response to conversation
            messages.append({"role": "assistant", "content": response.content})

            # Execute each tool call and collect results
            tool_results = []
            for tool_call in tool_calls:
                result_text = await self._call_mcp_tool(
                    tool_call.name, tool_call.input
                )
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_call.id,
                    "content": result_text,
                })

            messages.append({"role": "user", "content": tool_results})

        return "Agent reached maximum turns without completing."

    async def verify(self, assertion: str) -> None:
        """
        Ask Claude to verify a condition on the current screen.
        Raises AssertionError if the condition is not met.
        """
        tools = await self._get_tools()
        messages = [{"role": "user", "content": assertion}]

        for _ in range(MAX_AGENT_TURNS):
            response = await self.llm.messages.create(
                model=MODEL,
                max_tokens=1024,
                system=(
                    "You are a mobile test verification agent. "
                    "Use the provided tools to check the current state of the device screen. "
                    "Then respond with EXACTLY one of:\n"
                    '  PASS: <reason>\n'
                    '  FAIL: <reason>\n'
                    "Do NOT include anything else."
                ),
                tools=tools,
                messages=messages,
            )

            tool_calls = [b for b in response.content if b.type == "tool_use"]

            if not tool_calls:
                text_parts = [b.text for b in response.content if b.type == "text"]
                verdict = "\n".join(text_parts).strip()
                if verdict.startswith("FAIL"):
                    raise AssertionError(verdict)
                return

            messages.append({"role": "assistant", "content": response.content})

            tool_results = []
            for tool_call in tool_calls:
                result_text = await self._call_mcp_tool(
                    tool_call.name, tool_call.input
                )
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_call.id,
                    "content": result_text,
                })

            messages.append({"role": "user", "content": tool_results})

        raise AssertionError("Verification agent reached maximum turns without a verdict.")


# ---------------------------------------------------------------------------
# Transport builders
# ---------------------------------------------------------------------------

def _build_stdio_context():
    """Build a stdio transport context manager from env vars."""
    server_dir = os.environ.get("MCP_SERVER_DIR")
    if not server_dir:
        raise RuntimeError(
            "MCP_TRANSPORT=stdio requires the MCP_SERVER_DIR environment variable. "
            "Set it to the root directory of your MCP server project."
        )
    server_dir = Path(server_dir)
    script = server_dir / os.environ.get("MCP_SERVER_SCRIPT", "server.py")
    python = server_dir / os.environ.get("MCP_SERVER_PYTHON", ".venv/bin/python")

    params = StdioServerParameters(
        command=str(python),
        args=[str(script)],
        cwd=str(server_dir),
    )
    return stdio_client(params)


def _build_sse_context():
    """Build an SSE transport context manager from env vars."""
    url = os.environ.get("MCP_SERVER_URL")
    if not url:
        raise RuntimeError(
            "MCP_TRANSPORT=sse requires the MCP_SERVER_URL environment variable. "
            "Set it to the SSE endpoint URL (e.g. http://localhost:8000/sse)."
        )
    return sse_client(url)


_TRANSPORTS = {
    "stdio": _build_stdio_context,
    "sse": _build_sse_context,
}


# ---------------------------------------------------------------------------
# Pytest fixture
# ---------------------------------------------------------------------------

@pytest.fixture(scope="function")
async def mcp():
    """
    Fixture that connects to an MCP server, starts a device session,
    and yields an MCPAgent that accepts natural language instructions.
    """
    transport = os.environ.get("MCP_TRANSPORT", "stdio").lower()
    builder = _TRANSPORTS.get(transport)
    if not builder:
        raise RuntimeError(
            f"Unknown MCP_TRANSPORT={transport!r}. "
            f"Supported: {', '.join(_TRANSPORTS)}"
        )

    stack = AsyncExitStack()
    read_stream, write_stream = await stack.enter_async_context(builder())
    session = await stack.enter_async_context(
        ClientSession(read_stream, write_stream)
    )
    await session.initialize()

    llm = anthropic.AsyncAnthropic()  # uses ANTHROPIC_API_KEY env var
    agent = MCPAgent(session, llm)

    # Start device session via the agent
    await agent.execute("Start the Appium session on the device")

    yield agent

    # Teardown: close Appium session, then tear down MCP connection
    try:
        await agent.execute("Close the Appium session")
    except Exception:
        pass

    try:
        await stack.aclose()
    except (RuntimeError, BaseExceptionGroup):
        pass
