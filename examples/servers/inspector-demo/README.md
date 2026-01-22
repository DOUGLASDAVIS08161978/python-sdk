# Inspector Demo Server

A demonstration MCP server showcasing the capabilities of the MCP Inspector tool.

## Features

This server provides:

- **Tools**: Math operations, weather data, Fibonacci calculations
- **Resources**: Greeting messages and server information
- **Examples**: Perfect for learning and testing the Inspector

## Quick Start

### Using the Inspector

```bash
# Launch the interactive inspector
uv run mcp inspect examples/servers/inspector-demo/server.py

# With request/response tracing enabled
uv run mcp inspect examples/servers/inspector-demo/server.py --trace
```

### Inspector Commands

Once in the inspector REPL:

```
# List all tools
mcp> tools

# List all resources
mcp> resources

# Get detailed info about a tool
mcp> info add_numbers

# Call a tool
mcp> call add_numbers {"a": 5, "b": 3}

# Get weather for a city
mcp> call get_weather {"city": "San Francisco"}

# Calculate Fibonacci sequence
mcp> call calculate_fibonacci {"n": 10}

# Read a resource
mcp> read text://greeting

# Toggle tracing on/off
mcp> trace

# Refresh tools and resources
mcp> refresh

# Exit
mcp> exit
```

## Tools Available

### add_numbers

Add two numbers together.

```json
{
  "a": 5,
  "b": 3
}
```

### get_weather

Get weather information for a city.

```json
{
  "city": "San Francisco",
  "units": "celsius"
}
```

### calculate_fibonacci

Calculate Fibonacci sequence.

```json
{
  "n": 10
}
```

## Resources Available

- `text://greeting` - A friendly greeting message
- `text://info` - Information about this demo server

## Running the Server Standalone

```bash
# Run with stdio transport (default)
uv run examples/servers/inspector-demo/server.py

# Run with SSE transport
uv run mcp run examples/servers/inspector-demo/server.py --transport sse
```

## Development

This server is designed to be simple and educational. Feel free to modify it
to test your own MCP server implementations!
