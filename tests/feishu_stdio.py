import asyncio
import sys
import sysconfig
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check():
    root = Path(sysconfig.get_path("scripts"))
    server = StdioServerParameters(
        command=str(
            root
            / ("unified-doc-mcp.exe" if sys.platform == "win32" else "unified-doc-mcp")
        )
    )
    async with stdio_client(server) as streams, ClientSession(*streams) as client:
        init = await client.initialize()
        assert init.serverInfo.name == "unified-doc-mcp"
        names = {tool.name for tool in (await client.list_tools()).tools}
        assert names == {
            "wps_local_read",
            "word_read",
            "word_edit",
            "wps_status",
            "wps_outline",
            "wps_read",
            "wps_search",
            "wps_selection",
            "wps_objects",
            "wps_edit",
            "wps_comments",
            "wps_revisions",
            "doc_status",
            "doc_outline",
            "doc_read",
            "doc_search",
            "doc_edit",
            "doc_history",
            "doc_comments",
        }
        status = await client.call_tool("doc_status", {})
        print(sorted(names), status.structuredContent)
        assert not status.isError
        bad = await client.call_tool(
            "doc_read",
            {"document": "https://example.feishu.cn/file/File123", "start": "b1"},
        )
        assert bad.isError


asyncio.run(check())
