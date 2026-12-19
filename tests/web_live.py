"""Read-only verification against an existing paired document via STDIO or a local Magpie route."""

import asyncio
import sys
import os

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client


async def run():
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "unified_doc_mcp.server"]
    )
    if len(sys.argv) > 1 and sys.argv[1].startswith("http://127.0.0.1:"):
        connection = streamable_http_client(sys.argv[1])
    else:
        if len(sys.argv) > 1:
            params = StdioServerParameters(command=sys.argv[1])
        connection = stdio_client(params)
    async with connection as streams, ClientSession(*streams[:2]) as client:
        await client.initialize()
        tools = await client.list_tools()
        print("tools", len(tools.tools))

        async def call(name, **args):
            args["document"] = os.environ.get("WPS_DEFAULT_DOCUMENT", "")
            result = await client.call_tool(name, args)
            if result.isError:
                raise RuntimeError(result.content[0].text)
            if result.structuredContent is not None:
                return result.structuredContent
            import json

            return json.loads(result.content[0].text)

        state = await call("wps_status")
        print("online", "info" in state)
        if "info" not in state:
            raise SystemExit(2)
        outline = await call("wps_outline", level=1)
        print("headings", outline["count"])
        if not outline["rows"]:
            print("No level-one heading, skipping edit preview")
            return
        row = outline["rows"][0]
        read = await call("wps_read", start=row["index"])
        assert read["rows"][0]["text"] == row["text"]
        preview = await call(
            "wps_edit", start=row["start"], original=row["text"], text="preview"
        )
        assert preview["preview"]
        print("read and edit preview passed")


asyncio.run(run())
