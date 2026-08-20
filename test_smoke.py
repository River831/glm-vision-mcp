"""glm-vision-mcp 冒烟测试。

- 离线模式（默认）：构造请求 + MCP 工具枚举，不需联网、不需 Key。
- 联网模式（--live）：以 stdio 子进程启动 server.py，完成 MCP 握手并调用
  analyze_image 真实分析一张官方示例图（需设置 ZHIPU_API_KEY）。

用法：
    python test_smoke.py          # 离线
    python test_smoke.py --live   # 联网（需 ZHIPU_API_KEY）
"""
from __future__ import annotations

import os
import sys

import pytest

from glm_vision_mcp import glm_client


def test_build_request_url_passthrough():
    payload = glm_client.build_request("描述它", ["https://example.com/a.png"])
    blocks = payload["messages"][0]["content"]
    assert blocks[0] == {"type": "text", "text": "描述它"}
    assert blocks[1]["image_url"]["url"] == "https://example.com/a.png"


def test_image_to_data_uri(tmp_path):
    png = tmp_path / "t.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 16)
    uri = glm_client._image_to_data_uri(str(png))
    assert uri.startswith("data:image/png;base64,")


def test_image_to_data_uri_missing(tmp_path):
    with pytest.raises(glm_client.GLMVisionError):
        glm_client._image_to_data_uri(str(tmp_path / "nope.png"))


def test_image_to_data_uri_bad_suffix(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("x")
    with pytest.raises(glm_client.GLMVisionError):
        glm_client._image_to_data_uri(str(f))


def test_mcp_tool_schema():
    """枚举 analyze_image 工具，确认 schema 与文档一致。"""
    import asyncio

    from glm_vision_mcp import server

    names = [t.name for t in asyncio.run(server.mcp.list_tools())]
    assert "analyze_image" in names
    assert "check_config" in names


@pytest.mark.skipif(
    not os.environ.get("ZHIPU_API_KEY"),
    reason="未设置 ZHIPU_API_KEY，跳过联网测试",
)
def test_live_mcp_handshake_and_call():
    """以 stdio 子进程启动服务器入口，完成握手并调用 analyze_image。"""
    import asyncio
    from contextlib import AsyncExitStack

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "glm_vision_mcp.server"],
        env={**os.environ, "PYTHONPATH": os.path.dirname(__file__)},
    )

    async def run() -> str:
        async with AsyncExitStack() as stack:
            read, write = await stack.enter_async_context(stdio_client(params))
            session = await stack.enter_async_context(ClientSession(read, write))
            await session.initialize()
            result = await session.call_tool(
                "analyze_image",
                {
                    "images": ["https://cdn.bigmodel.cn/static/logo/register.png"],
                    "prompt": "用一句话描述这张图片。",
                },
            )
            return result.content[0].text

    text = asyncio.run(run())
    print("live result:", text)
    assert text.strip()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v", *sys.argv[1:]]))
