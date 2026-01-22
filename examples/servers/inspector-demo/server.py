"""Demo MCP server for testing the Inspector tool.

This server provides example tools and resources to demonstrate the Inspector's capabilities.
"""

from mcp.server import FastMCP

# Create the FastMCP server
mcp = FastMCP("Inspector Demo Server")


@mcp.tool()
def add_numbers(a: int, b: int) -> int:
    """Add two numbers together.

    Args:
        a: First number
        b: Second number

    Returns:
        The sum of a and b
    """
    return a + b


@mcp.tool()
def get_weather(city: str, units: str = "celsius") -> dict[str, str | int]:
    """Get the current weather for a city.

    Args:
        city: Name of the city
        units: Temperature units ('celsius' or 'fahrenheit')

    Returns:
        Weather information including temperature and conditions
    """
    # Mock weather data
    temperatures = {
        "celsius": {"San Francisco": 18, "New York": 22, "London": 15, "Tokyo": 25},
        "fahrenheit": {"San Francisco": 64, "New York": 72, "London": 59, "Tokyo": 77},
    }

    temp = temperatures.get(units, temperatures["celsius"]).get(city, 20)
    return {
        "city": city,
        "temperature": temp,
        "units": units,
        "condition": "Partly Cloudy",
        "humidity": 65,
    }


@mcp.tool()
def calculate_fibonacci(n: int) -> list[int]:
    """Calculate the Fibonacci sequence up to n terms.

    Args:
        n: Number of terms to calculate

    Returns:
        List of Fibonacci numbers
    """
    if n <= 0:
        return []
    if n == 1:
        return [0]

    fib = [0, 1]
    for i in range(2, n):
        fib.append(fib[i - 1] + fib[i - 2])
    return fib


@mcp.resource("text://greeting")
def get_greeting() -> str:
    """A friendly greeting message."""
    return "Hello from the MCP Inspector Demo Server! 👋"


@mcp.resource("text://info")
def get_info() -> str:
    """Information about this demo server."""
    return """# Inspector Demo Server

This is a demonstration server for the MCP Inspector tool.

## Features

- Simple math operations
- Weather information
- Fibonacci calculations
- Text resources

## Usage

Use the MCP Inspector to:
- List all tools with the `tools` command
- List all resources with the `resources` command
- Call tools with `call <tool_name> <json_args>`
- Read resources with `read <uri>`
- Get detailed info with `info <tool_name|uri>`

Have fun exploring!
"""


if __name__ == "__main__":
    mcp.run()
