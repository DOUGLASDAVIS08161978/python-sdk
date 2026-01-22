"""MCP Server Inspector - Interactive REPL for exploring and debugging MCP servers."""

# pyright: reportOptionalCall=false, reportOperatorIssue=false, reportUnknownArgumentType=false, reportUnknownVariableType=false

import json
import sys
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import (
    CallToolResult,
    ImageContent,
    ListResourcesResult,
    ListToolsResult,
    ReadResourceResult,
    TextContent,
    Tool,
)

try:
    from rich.console import Console
    from rich.json import JSON
    from rich.markdown import Markdown
    from rich.panel import Panel
    from rich.syntax import Syntax
    from rich.table import Table

    _rich_available = True
except ImportError:
    _rich_available = False
    Console = None  # type: ignore
    JSON = None  # type: ignore
    Markdown = None  # type: ignore
    Panel = None  # type: ignore
    Syntax = None  # type: ignore
    Table = None  # type: ignore


class InspectorSession:
    """Interactive inspector session for exploring MCP servers."""

    def __init__(self, server_script_path: str, server_object: str | None = None, trace: bool = False):
        """Initialize the inspector session.

        Args:
            server_script_path: Path to the server script
            server_object: Optional object name in the script
            trace: Enable request/response tracing
        """
        self.server_script_path = server_script_path
        self.server_object = server_object
        self.trace = trace
        self.session: ClientSession | None = None
        self.console = Console() if _rich_available else None
        self.tools: list[Tool] = []
        self.resources: list[Any] = []

    def _print(self, *args: Any, **kwargs: Any) -> None:
        """Print with rich if available, otherwise regular print."""
        if self.console:
            self.console.print(*args, **kwargs)
        else:
            print(*args, **kwargs)  # noqa: T201

    def _print_header(self, text: str) -> None:
        """Print a section header."""
        if self.console:
            self.console.print(f"\n[bold cyan]{text}[/bold cyan]")
        else:
            print(f"\n=== {text} ===")  # noqa: T201

    def _print_json(self, data: Any) -> None:
        """Print JSON data with syntax highlighting."""
        if self.console:
            json_str = json.dumps(data, indent=2)
            self._print(JSON(json_str))
        else:
            print(json.dumps(data, indent=2))  # noqa: T201

    def _print_table(self, title: str, columns: list[str], rows: list[list[str]]) -> None:
        """Print a table."""
        if self.console:
            table = Table(title=title, show_header=True, header_style="bold magenta")
            for col in columns:
                table.add_column(col)
            for row in rows:
                table.add_row(*row)
            self._print(table)
        else:
            print(f"\n{title}")  # noqa: T201
            print(" | ".join(columns))  # noqa: T201
            print("-" * 80)  # noqa: T201
            for row in rows:
                print(" | ".join(row))  # noqa: T201

    def _trace_request(self, method: str, params: dict[str, Any]) -> None:
        """Trace an outgoing request."""
        if not self.trace:
            return
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        if self.console:
            self._print(
                Panel(
                    f"[dim]{timestamp}[/dim] → [bold yellow]{method}[/bold yellow]\n"
                    + JSON(json.dumps(params, indent=2)),
                    title="[yellow]→ REQUEST[/yellow]",
                    border_style="yellow",
                )
            )
        else:
            print(f"\n[{timestamp}] → {method}")  # noqa: T201
            print(json.dumps(params, indent=2))  # noqa: T201

    def _trace_response(self, method: str, response: Any) -> None:
        """Trace an incoming response."""
        if not self.trace:
            return
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        if self.console:
            response_data: dict[str, Any] = response if isinstance(response, dict) else {"result": str(response)}
            self._print(
                Panel(
                    f"[dim]{timestamp}[/dim] ← [bold green]{method}[/bold green]\n"
                    + JSON(json.dumps(response_data, indent=2, default=str)),
                    title="[green]← RESPONSE[/green]",
                    border_style="green",
                )
            )
        else:
            print(f"\n[{timestamp}] ← {method}")  # noqa: T201
            print(json.dumps(response, indent=2, default=str))  # noqa: T201

    async def connect(self) -> None:
        """Connect to the MCP server."""
        self._print("[bold green]Connecting to MCP server...[/bold green]")

        # Build the server params
        args = ["run", self.server_script_path]
        if self.server_object:
            args[-1] += f":{self.server_object}"

        server_params = StdioServerParameters(
            command="uv",
            args=args,
        )

        # Create client and connect
        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                self.session = session

                # Initialize the connection
                self._trace_request("initialize", {})
                await session.initialize()
                self._trace_response("initialize", {})

                self._print("[bold green]✓[/bold green] Connected successfully!")

                # Load initial data
                await self._refresh_tools()
                await self._refresh_resources()

                # Show welcome screen
                await self._show_welcome()

                # Start interactive loop
                await self._interactive_loop()

    async def _refresh_tools(self) -> None:
        """Refresh the list of tools from the server."""
        if not self.session:
            return
        self._trace_request("tools/list", {})
        result: ListToolsResult = await self.session.list_tools()
        self._trace_response("tools/list", {"tools": [t.model_dump() for t in result.tools]})
        self.tools = list(result.tools)

    async def _refresh_resources(self) -> None:
        """Refresh the list of resources from the server."""
        if not self.session:
            return
        self._trace_request("resources/list", {})
        result: ListResourcesResult = await self.session.list_resources()
        self._trace_response("resources/list", {"resources": [r.model_dump() for r in result.resources]})
        self.resources = list(result.resources)

    async def _show_welcome(self) -> None:
        """Show welcome screen with server information."""
        self._print_header("MCP Server Inspector")
        self._print(f"Server: [bold]{self.server_script_path}[/bold]")
        self._print(f"Tools: [bold]{len(self.tools)}[/bold] | Resources: [bold]{len(self.resources)}[/bold]")
        self._print("\nType [bold]help[/bold] for available commands")

    async def _interactive_loop(self) -> None:
        """Run the interactive command loop."""
        while True:
            try:
                # Get user input
                if self.console:
                    self._print("\n[bold cyan]mcp>[/bold cyan] ", end="")
                else:
                    print("\nmcp> ", end="")  # noqa: T201

                command = input().strip()

                if not command:
                    continue

                # Parse command
                parts = command.split(None, 1)
                cmd = parts[0].lower()
                args = parts[1] if len(parts) > 1 else ""

                # Execute command
                if cmd in ("exit", "quit", "q"):
                    self._print("[yellow]Goodbye![/yellow]")
                    break
                elif cmd == "help":
                    await self._cmd_help()
                elif cmd == "tools":
                    await self._cmd_list_tools()
                elif cmd == "resources":
                    await self._cmd_list_resources()
                elif cmd == "call":
                    await self._cmd_call_tool(args)
                elif cmd == "read":
                    await self._cmd_read_resource(args)
                elif cmd == "trace":
                    await self._cmd_toggle_trace()
                elif cmd == "refresh":
                    await self._cmd_refresh()
                elif cmd == "info":
                    await self._cmd_info(args)
                else:
                    self._print(f"[red]Unknown command: {cmd}[/red]")
                    self._print("Type [bold]help[/bold] for available commands")

            except KeyboardInterrupt:
                self._print("\n[yellow]Use 'exit' to quit[/yellow]")
            except EOFError:
                self._print("\n[yellow]Goodbye![/yellow]")
                break
            except Exception as e:
                self._print(f"[red]Error: {e}[/red]")

    async def _cmd_help(self) -> None:
        """Show help information."""
        help_text = """
[bold]Available Commands:[/bold]

  [cyan]help[/cyan]                  Show this help message
  [cyan]tools[/cyan]                 List all available tools
  [cyan]resources[/cyan]             List all available resources
  [cyan]call <tool> [args][/cyan]    Call a tool with JSON arguments
  [cyan]read <uri>[/cyan]            Read a resource by URI
  [cyan]info <tool|uri>[/cyan]       Show detailed info about a tool or resource
  [cyan]trace[/cyan]                 Toggle request/response tracing
  [cyan]refresh[/cyan]               Refresh tools and resources list
  [cyan]exit[/cyan]                  Exit the inspector

[bold]Examples:[/bold]

  call get_weather {"city": "San Francisco"}
  read file:///path/to/file.txt
  info get_weather
"""
        self._print(help_text)

    async def _cmd_list_tools(self) -> None:
        """List all available tools."""
        if not self.tools:
            self._print("[yellow]No tools available[/yellow]")
            return

        rows: list[list[str]] = []
        for tool in self.tools:
            desc = (tool.description or "")[:60]
            if len(tool.description or "") > 60:
                desc += "..."
            rows.append([tool.name, desc])

        self._print_table("Available Tools", ["Name", "Description"], rows)

    async def _cmd_list_resources(self) -> None:
        """List all available resources."""
        if not self.resources:
            self._print("[yellow]No resources available[/yellow]")
            return

        rows: list[list[str]] = []
        for resource in self.resources:
            desc = (resource.description or "")[:60] if hasattr(resource, "description") else ""
            if len(desc) > 60:
                desc += "..."
            uri = resource.uri if hasattr(resource, "uri") else ""
            rows.append([uri, desc])

        self._print_table("Available Resources", ["URI", "Description"], rows)

    async def _cmd_call_tool(self, args: str) -> None:
        """Call a tool with arguments."""
        if not args:
            self._print("[red]Usage: call <tool_name> [json_args][/red]")
            return

        # Parse tool name and arguments
        parts = args.split(None, 1)
        tool_name = parts[0]
        json_args = parts[1] if len(parts) > 1 else "{}"

        try:
            arguments = json.loads(json_args)
        except json.JSONDecodeError as e:
            self._print(f"[red]Invalid JSON arguments: {e}[/red]")
            return

        if not self.session:
            self._print("[red]Not connected to server[/red]")
            return

        try:
            self._trace_request("tools/call", {"name": tool_name, "arguments": arguments})
            result: CallToolResult = await self.session.call_tool(tool_name, arguments)
            self._trace_response("tools/call", {"content": [c.model_dump() for c in result.content]})

            self._print_header(f"Tool Result: {tool_name}")
            self._format_content(result.content)

        except Exception as e:
            self._print(f"[red]Error calling tool: {e}[/red]")

    async def _cmd_read_resource(self, uri: str) -> None:
        """Read a resource by URI."""
        if not uri:
            self._print("[red]Usage: read <uri>[/red]")
            return

        if not self.session:
            self._print("[red]Not connected to server[/red]")
            return

        try:
            self._trace_request("resources/read", {"uri": uri})
            result: ReadResourceResult = await self.session.read_resource(uri)
            self._trace_response("resources/read", {"contents": [c.model_dump() for c in result.contents]})

            self._print_header(f"Resource: {uri}")
            self._format_content(result.contents)

        except Exception as e:
            self._print(f"[red]Error reading resource: {e}[/red]")

    async def _cmd_toggle_trace(self) -> None:
        """Toggle request/response tracing."""
        self.trace = not self.trace
        status = "enabled" if self.trace else "disabled"
        self._print(f"[green]Tracing {status}[/green]")

    async def _cmd_refresh(self) -> None:
        """Refresh tools and resources."""
        self._print("[yellow]Refreshing...[/yellow]")
        await self._refresh_tools()
        await self._refresh_resources()
        self._print(f"[green]✓[/green] Refreshed: {len(self.tools)} tools, {len(self.resources)} resources")

    async def _cmd_info(self, target: str) -> None:
        """Show detailed information about a tool or resource."""
        if not target:
            self._print("[red]Usage: info <tool_name|uri>[/red]")
            return

        # Check if it's a tool
        tool = next((t for t in self.tools if t.name == target), None)
        if tool:
            self._print_header(f"Tool: {tool.name}")
            self._print(f"[bold]Description:[/bold] {tool.description or 'No description'}")
            self._print("\n[bold]Input Schema:[/bold]")
            self._print_json(tool.input_schema)
            return

        # Check if it's a resource
        resource = next((r for r in self.resources if getattr(r, "uri", None) == target), None)
        if resource:
            self._print_header(f"Resource: {target}")
            self._print(f"[bold]Name:[/bold] {getattr(resource, 'name', 'N/A')}")
            self._print(f"[bold]Description:[/bold] {getattr(resource, 'description', 'No description')}")
            self._print(f"[bold]MIME Type:[/bold] {getattr(resource, 'mimeType', 'N/A')}")
            return

        self._print(f"[red]Not found: {target}[/red]")

    def _format_content(self, contents: Sequence[TextContent | ImageContent | Any]) -> None:
        """Format and display content."""
        for i, content in enumerate(contents):
            if i > 0:
                self._print("\n---\n")

            if isinstance(content, TextContent):
                if self.console:
                    # Try to detect if it's code or markdown
                    text = content.text
                    if text.startswith("```") or text.startswith("    "):
                        self._print(Syntax(text, "markdown", theme="monokai"))
                    elif any(text.startswith(prefix) for prefix in ["# ", "## ", "- ", "* ", "1. "]):
                        self._print(Markdown(text))
                    else:
                        self._print(text)
                else:
                    print(content.text)  # noqa: T201
            elif isinstance(content, ImageContent):
                self._print(f"[blue]🖼  Image:[/blue] {content.data[:100]}...")
            else:
                # Generic content
                self._print_json(content.model_dump() if hasattr(content, "model_dump") else str(content))


async def run_inspector(server_script_path: str, server_object: str | None = None, trace: bool = False) -> None:
    """Run the MCP inspector.

    Args:
        server_script_path: Path to the server script
        server_object: Optional object name in the script
        trace: Enable request/response tracing
    """
    if not _rich_available:
        print("Warning: 'rich' library not installed. Output will be plain text.")  # noqa: T201
        print("Install with: uv add --optional rich")  # noqa: T201

    inspector = InspectorSession(server_script_path, server_object, trace)
    try:
        await inspector.connect()
    except KeyboardInterrupt:
        print("\nInterrupted")  # noqa: T201
    except Exception as e:
        print(f"Error: {e}")  # noqa: T201
        sys.exit(1)
