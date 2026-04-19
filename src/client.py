# src/client.py
from fastmcp import Client
from fastmcp.client.transports import PythonStdioTransport
from google import genai
from google.genai import types
import asyncio

MODEL = "gemini-3.1-flash-lite-preview"  # use the correct model name


def mcp_tool_to_gemini(tool) -> types.FunctionDeclaration:
    schema = tool.inputSchema or {}
    properties = schema.get("properties", {})

    parameters = None
    if properties:
        parameters = types.Schema(
            type=types.Type.OBJECT,
            properties={
                k: types.Schema(type=types.Type.STRING,
                                description=v.get("description", ""))
                for k, v in properties.items()
            },
            required=schema.get("required", [])
        )

    return types.FunctionDeclaration(
        name=tool.name,
        description=tool.description or "",
        parameters=parameters
    )


async def run_demo():
    transport = PythonStdioTransport("src/server.py")
    async with Client(transport) as mcp_client:

        gemini = genai.Client()

        mcp_tools = await mcp_client.list_tools()
        print(
            f"[DEBUG] Tools from MCP server: {[t.name for t in mcp_tools]}\n")

        if not mcp_tools:
            print("ERROR: No tools returned from server.")
            return

        gemini_tools = [
            types.Tool(function_declarations=[
                       mcp_tool_to_gemini(t) for t in mcp_tools])
        ]

        # Shared config — thinking disabled to avoid thought_signature errors
        cfg = types.GenerateContentConfig(
            tools=gemini_tools,
            thinking_config=types.ThinkingConfig(thinking_budget=0)
        )

        async def call_with_tools(prompt: str) -> str:
            # Turn 1: send prompt, get tool call decision
            response = await gemini.aio.models.generate_content(
                model=MODEL,
                contents=prompt,
                config=cfg
            )

            # Find function call among parts
            parts = response.candidates[0].content.parts
            fn = None
            for part in parts:
                if hasattr(part, "function_call") and part.function_call and part.function_call.name:
                    fn = part.function_call
                    break

            if not fn:
                print("[DEBUG] No tool call made.")
                return response.text or "(no text)"

            print(f"  → Tool call: {fn.name}({dict(fn.args)})")

            # Execute tool on MCP server
            tool_result = await mcp_client.call_tool(fn.name, dict(fn.args))
            result_text = tool_result.content[0].text
            print(f"  → Tool result: {result_text}")

            # Turn 2: send full history + tool result back for final answer
            final = await gemini.aio.models.generate_content(
                model=MODEL,
                contents=[
                    types.Content(role="user", parts=[
                                  types.Part(text=prompt)]),
                    # echo ALL parts back
                    types.Content(role="model", parts=parts),
                    types.Content(role="user", parts=[
                        types.Part(function_response=types.FunctionResponse(
                            name=fn.name,
                            response={"result": result_text}
                        ))
                    ]),
                ],
                config=cfg
            )
            return final.text

        print("Sending prompt for Alpha...")
        resp_a = await call_with_tools("Please run the charlie tool for me.")
        print(f"Gemini says: {resp_a}\n")

        print("Sending prompt for Beta...")
        resp_b = await call_with_tools("I need to trigger the b process (jk, dont call anything).")
        print(f"Gemini says: {resp_b}")


if __name__ == "__main__":
    asyncio.run(run_demo())
