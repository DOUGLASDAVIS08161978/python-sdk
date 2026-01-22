"""Tests for the MCP Inspector CLI tool."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from mcp.cli.inspector import InspectorSession
from mcp.server.fastmcp import FastMCP
from mcp.types import (
    CallToolResult,
    ListResourcesResult,
    ListToolsResult,
    ReadResourceResult,
    Resource,
    TextContent,
    TextResourceContents,
    Tool,
)

pytestmark = pytest.mark.anyio


@pytest.fixture
def test_server() -> FastMCP:
    """Create a test FastMCP server."""
    server = FastMCP("test-inspector-server")

    @server.tool()
    def add(a: int, b: int) -> int:
        """Add two numbers."""
        return a + b

    @server.tool()
    def greet(name: str) -> str:
        """Greet someone by name."""
        return f"Hello, {name}!"

    @server.resource("test://greeting")
    def greeting() -> str:
        """A greeting resource."""
        return "Welcome to the test server!"

    @server.resource("test://info")
    def info() -> str:
        """Info resource."""
        return "Test Server v1.0"

    return server


async def test_inspector_session_initialization():
    """Test that InspectorSession initializes correctly."""
    session = InspectorSession(server_script_path="/path/to/server.py", server_object="mcp", trace=True)

    assert session.server_script_path == "/path/to/server.py"
    assert session.server_object == "mcp"
    assert session.trace is True
    assert session.session is None
    assert session.tools == []
    assert session.resources == []


async def test_inspector_refresh_tools():
    """Test that tools are refreshed correctly."""
    session = InspectorSession("test.py")

    # Mock the session
    mock_session = AsyncMock()
    mock_tools = [
        Tool(name="test_tool", description="A test tool", input_schema={"type": "object", "properties": {}}),
        Tool(name="another_tool", description="Another test tool", input_schema={"type": "object", "properties": {}}),
    ]
    mock_session.list_tools = AsyncMock(return_value=ListToolsResult(tools=mock_tools))
    session.session = mock_session

    await session._refresh_tools()

    assert len(session.tools) == 2
    assert session.tools[0].name == "test_tool"
    assert session.tools[1].name == "another_tool"
    mock_session.list_tools.assert_called_once()


async def test_inspector_refresh_resources():
    """Test that resources are refreshed correctly."""
    session = InspectorSession("test.py")

    # Mock the session
    mock_session = AsyncMock()
    mock_resources = [
        Resource(uri="test://resource1", name="Resource 1", description="First resource"),
        Resource(uri="test://resource2", name="Resource 2", description="Second resource"),
    ]
    mock_session.list_resources = AsyncMock(return_value=ListResourcesResult(resources=mock_resources))
    session.session = mock_session

    await session._refresh_resources()

    assert len(session.resources) == 2
    assert session.resources[0].uri == "test://resource1"
    assert session.resources[1].uri == "test://resource2"
    mock_session.list_resources.assert_called_once()


async def test_inspector_call_tool():
    """Test calling a tool through the inspector."""
    session = InspectorSession("test.py")

    # Mock the session
    mock_session = AsyncMock()
    expected_result = CallToolResult(content=[TextContent(type="text", text="Result: 42")])
    mock_session.call_tool = AsyncMock(return_value=expected_result)
    session.session = mock_session
    session.console = None  # Disable rich output for testing

    # Mock the _format_content method to capture what would be displayed
    with patch.object(session, "_format_content") as mock_format:
        await session._cmd_call_tool('test_tool {"arg": "value"}')

        mock_session.call_tool.assert_called_once_with("test_tool", {"arg": "value"})
        mock_format.assert_called_once_with(expected_result.content)


async def test_inspector_read_resource():
    """Test reading a resource through the inspector."""
    session = InspectorSession("test.py")

    # Mock the session
    mock_session = AsyncMock()
    expected_result = ReadResourceResult(
        contents=[TextResourceContents(uri="test://resource", mime_type="text/plain", text="Resource content")]
    )
    mock_session.read_resource = AsyncMock(return_value=expected_result)
    session.session = mock_session
    session.console = None  # Disable rich output for testing

    # Mock the _format_content method
    with patch.object(session, "_format_content") as mock_format:
        await session._cmd_read_resource("test://resource")

        mock_session.read_resource.assert_called_once_with("test://resource")
        mock_format.assert_called_once_with(expected_result.contents)


async def test_inspector_toggle_trace():
    """Test toggling trace mode."""
    session = InspectorSession("test.py", trace=False)
    session.console = None  # Disable rich output for testing

    assert session.trace is False

    await session._cmd_toggle_trace()
    assert session.trace is True

    await session._cmd_toggle_trace()
    assert session.trace is False


async def test_inspector_info_tool():
    """Test getting info about a tool."""
    session = InspectorSession("test.py")
    session.console = None  # Disable rich output for testing

    # Add a test tool
    session.tools = [
        Tool(
            name="test_tool",
            description="A test tool",
            input_schema={"type": "object", "properties": {"arg1": {"type": "string"}, "arg2": {"type": "integer"}}},
        )
    ]

    # Mock the print methods
    with (
        patch.object(session, "_print_header"),
        patch.object(session, "_print"),
        patch.object(session, "_print_json") as mock_print_json,
    ):
        await session._cmd_info("test_tool")

        # Verify that the schema was printed
        mock_print_json.assert_called_once()


async def test_inspector_info_resource():
    """Test getting info about a resource."""
    session = InspectorSession("test.py")
    session.console = None  # Disable rich output for testing

    # Add a test resource
    session.resources = [
        Resource(uri="test://resource", name="Test Resource", description="A test resource", mime_type="text/plain")
    ]

    # Mock the print methods
    with patch.object(session, "_print_header"), patch.object(session, "_print") as mock_print:
        await session._cmd_info("test://resource")

        # Verify prints were called
        assert mock_print.call_count >= 3  # Name, description, MIME type


async def test_inspector_invalid_json_arguments():
    """Test handling of invalid JSON arguments when calling a tool."""
    session = InspectorSession("test.py")
    session.console = None  # Disable rich output for testing

    mock_session = AsyncMock()
    session.session = mock_session

    # Mock the _print method to capture error messages
    with patch.object(session, "_print") as mock_print:
        await session._cmd_call_tool("test_tool {invalid json}")

        # Verify error was printed
        mock_print.assert_called()
        # Verify tool was not called due to invalid JSON
        mock_session.call_tool.assert_not_called()


async def test_inspector_list_tools():
    """Test listing tools."""
    session = InspectorSession("test.py")
    session.console = None  # Disable rich output for testing

    session.tools = [
        Tool(name="tool1", description="First tool", input_schema={}),
        Tool(
            name="tool2",
            description="Second tool with a very long description that should be truncated",
            input_schema={},
        ),
    ]

    # Mock the print table method
    with patch.object(session, "_print_table") as mock_table:
        await session._cmd_list_tools()

        mock_table.assert_called_once()
        call_args = mock_table.call_args
        assert call_args[0][0] == "Available Tools"  # Title
        assert call_args[0][1] == ["Name", "Description"]  # Columns
        assert len(call_args[0][2]) == 2  # Two rows


async def test_inspector_list_resources():
    """Test listing resources."""
    session = InspectorSession("test.py")
    session.console = None  # Disable rich output for testing

    session.resources = [
        Resource(uri="test://res1", name="Resource 1", description="First resource"),
        Resource(uri="test://res2", name="Resource 2", description="Second resource"),
    ]

    # Mock the print table method
    with patch.object(session, "_print_table") as mock_table:
        await session._cmd_list_resources()

        mock_table.assert_called_once()
        call_args = mock_table.call_args
        assert call_args[0][0] == "Available Resources"  # Title
        assert call_args[0][1] == ["URI", "Description"]  # Columns
        assert len(call_args[0][2]) == 2  # Two rows


async def test_inspector_format_text_content():
    """Test formatting text content."""
    session = InspectorSession("test.py")
    session.console = None  # Disable rich output for testing

    contents = [
        TextContent(type="text", text="Simple text"),
        TextContent(type="text", text="More text"),
    ]

    # Mock print to capture output
    with patch("builtins.print") as mock_print:
        session._format_content(contents)

        # Should print each content item
        assert mock_print.call_count >= 2


async def test_inspector_help_command():
    """Test the help command."""
    session = InspectorSession("test.py")
    session.console = None  # Disable rich output for testing

    with patch.object(session, "_print") as mock_print:
        await session._cmd_help()

        # Verify help text was printed
        mock_print.assert_called()
        # Get the first call's first argument
        help_text = str(mock_print.call_args_list[0][0][0])
        assert "Available Commands" in help_text or "help" in help_text.lower()


async def test_inspector_refresh_command():
    """Test the refresh command."""
    session = InspectorSession("test.py")
    session.console = None  # Disable rich output for testing

    # Mock the session
    mock_session = AsyncMock()
    mock_session.list_tools = AsyncMock(return_value=ListToolsResult(tools=[]))
    mock_session.list_resources = AsyncMock(return_value=ListResourcesResult(resources=[]))
    session.session = mock_session

    with patch.object(session, "_print"):
        await session._cmd_refresh()

        mock_session.list_tools.assert_called_once()
        mock_session.list_resources.assert_called_once()
