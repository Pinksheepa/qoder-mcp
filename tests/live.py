"""Explicit opt-in smoke test using Qoder credits and a disposable workspace."""

import asyncio
import os
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def smoke():
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as state:
        root = Path(tmp)
        server = StdioServerParameters(
            command="qoder-mcp",
            args=["--workspace", tmp, "--allow-edit"],
            env={**os.environ, "XDG_STATE_HOME": state},
        )
        async with (
            stdio_client(server) as (read, write),
            ClientSession(read, write) as client,
        ):
            await client.initialize()
            assert len((await client.list_tools()).tools) == 7

            async def call(tool, **params):
                response = await client.call_tool("qoder_" + tool, params)
                assert not response.isError, response.content
                return response.structuredContent

            async def finish(job):
                async with asyncio.timeout(120):
                    while (await call("status", **job))["status"] == "running":
                        await asyncio.sleep(1)
                data = await call("result", **job)
                assert data["status"] == "completed", data
                return data

            first = await call(
                "execute",
                prompt="Write only BLUE in hello.txt in current directory. Remember 739. Reply done.",
                edit=True,
            )
            a = await finish({"job_id": first["job_id"]})
            assert (root / "hello.txt").read_text().strip() == "BLUE"
            second = await call(
                "resume",
                job_id=a["job_id"],
                prompt="Replace BLUE in hello.txt with only the number I asked you to remember. Reply done.",
            )
            b = await finish({"job_id": second["job_id"]})
            assert a["session"] == b["session"]
            assert (root / "hello.txt").read_text().strip() == "739"
            assert (await call("list"))["total"] == 2
            usage = await call("usage")
            assert usage["jobs"] == 2
            print(usage)
            assert (await call("cancel", job_id=b["job_id"]))["status"] == "completed"
            print("Live MCP round trip passed")


if __name__ == "__main__":
    asyncio.run(smoke())
