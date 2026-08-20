"""GLM-4.6V-Flash 视觉理解 MCP 服务器。

默认以 stdio 方式运行，适应 Codex / Claude Desktop 等任意 MCP 客户端。
暴露单个工具 analyze_image，封装修口在 glm_client.py。
"""
from __future__ import annotations

import argparse
import sys

from mcp.server.mcpserver import MCPServer

from . import glm_client

SERVER_VERSION = "1.0.0"


def _force_utf8_stdio() -> None:
    """Windows 下 Python 默认按 GBK 写 stdout，会破坏 MCP 的 UTF-8 JSON 协议。

    强制把标准输入输出切到 UTF-8，保证任意客户端都能正常握手。
    """
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


_force_utf8_stdio()

mcp = MCPServer(
    name="glm-vision",
    title="GLM-4.6V-Flash 视觉理解",
    description="基于智谱免费视觉模型 glm-4.6v-flash 的图片分析工具",
    instructions=(
        "GLM-4.6V-Flash 视觉理解工具。analyze_image 接受一张或多张图片"
        "（本地路径 / http(s) URL / base64 data URI），按 prompt 要求输出分析文本。"
    ),
    version=SERVER_VERSION,
)


@mcp.tool()
def analyze_image(
    images: list[str],
    prompt: str = "请详细描述这张图片的内容。",
    temperature: float = 0.7,
    max_tokens: int = 2048,
    thinking: bool = False,
) -> dict:
    """调用智谱 GLM-4.6V-Flash 分析一张或多张图片。

    适用：图片描述、OCR 文字提取、表格/图表解析、UI 截图理解、多图对比等。

    Args:
        images: 图片列表，每项是本地文件路径、http(s):// URL 或 base64 data URI。
        prompt:  对图片的提问或分析指令，如 “提取图中所有文字，保留排版顺序”。
        temperature: 采样温度 0.0~1.0，越小越确定，默认 0.7。
        max_tokens:  最大输出 token 数，默认 2048。
        thinking: 是否开启深度思考（返回附带思考过程），默认 False。

    Returns:
        dict，含 model / content（/ reasoning / elapsed_ms）字段；失败抛异常。
    """
    if not images:
        raise ValueError("images 不能为空")
    return glm_client.call_glm(
        prompt=prompt,
        images=images,
        temperature=temperature,
        max_tokens=max_tokens,
        thinking=thinking,
    )


@mcp.tool()
def check_config() -> dict:
    """检查 MCP 配置是否就绪（不泄露 Key 本体）。"""
    import os

    return {
        "api_key_configured": bool(os.environ.get("ZHIPU_API_KEY", "").strip()),
        "models": glm_client._models(),
        "endpoint": glm_client._endpoint(),
        "server_version": SERVER_VERSION,
    }


def _run_stdio() -> None:
    mcp.run("stdio")


def _http_serve(transport: str, host: str, port: int) -> None:
    """以 SSE / streamable-http 模式监听，供云端托管（如魔搭）使用。

    云端环境要求监听 0.0.0.0（对外可访问），本地调试监听 127.0.0.1。
    """
    if transport == "streamable-http":
        mcp.run("streamable-http", host=host, port=port)
    else:
        # SSE：魔搭托管通过 /sse 端点连接。
        mcp.run("sse", host=host, port=port)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="GLM-4.6V-Flash 视觉理解 MCP 服务器"
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse", "streamable-http"],
        default="stdio",
        help="MCP 传输方式：stdio（本地）/ sse / streamable-http（云端托管）",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="监听地址，云端托管用 0.0.0.0，本地调试用 127.0.0.1",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="监听端口，默认 8000",
    )
    args = parser.parse_args()

    if args.transport == "stdio":
        _run_stdio()
    else:
        _http_serve(args.transport, args.host, args.port)


if __name__ == "__main__":
    main()
