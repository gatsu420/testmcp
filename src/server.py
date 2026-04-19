from fastmcp import FastMCP

# Initialize the server
mcp = FastMCP("DemoServer")


@mcp.tool()
def tool_a() -> str:
    """Use this tool if the user asks for 'Alpha' or 'A'."""
    print("--- Tool A logic running ---")  # This goes to server logs, not the LLM
    return "SUCCESS: You have triggered Tool A! hahaha"


@mcp.tool()
def tool_b() -> str:
    """Use this tool if the user asks for 'Beta' or 'B'."""
    print("--- Tool B logic running ---")
    return "SUCCESS: You have triggered Tool B! popppoppopo"


if __name__ == "__main__":
    mcp.run()
