"""通过 MCP stdio client 自测适配器：连接 server.py → 列工具 → 调用 list_projects / create_task。

用法：
  JW_API_URL=http://localhost:8000/api/v1 JW_TOKEN=<PAT> python mcp_server/selfcheck.py
"""

from __future__ import annotations

import asyncio
import os
import pathlib

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = str(pathlib.Path(__file__).with_name("server.py"))


async def main() -> None:
    params = StdioServerParameters(
        command="python",
        args=[SERVER],
        env={
            "JW_API_URL": os.environ.get("JW_API_URL", "http://localhost:8000/api/v1"),
            "JW_TOKEN": os.environ.get("JW_TOKEN", ""),
            "PATH": os.environ.get("PATH", ""),
        },
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("tools:", [t.name for t in tools.tools])

            projects = await session.call_tool("list_projects", {})
            print("list_projects ok:", not projects.isError)

            created = await session.call_tool(
                "create_task",
                {"project_id": "proj_001", "description": "selfcheck via mcp", "type": "bugfix"},
            )
            print("create_task ok:", not created.isError)
            # 打印返回文本的前 200 字符，便于人工核对绑定的 env/sandbox
            for block in created.content:
                if getattr(block, "text", None):
                    print("  ", block.text[:200])
                    break


if __name__ == "__main__":
    asyncio.run(main())
