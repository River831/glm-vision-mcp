"""GLM-4.6V-Flash 视觉 API 客户端。

职责：
- 把图片输入（本地路径 / http(s) URL / data URI）转成智谱 OpenAI 兼容请求；
- 带限流韧性调用：多 Key 轮询、模型降级、429 指数退避；
- 把响应解析为结构化结果。

密钥只从环境变量读取，禁止硬编码进源码。
"""
from __future__ import annotations

import base64
import json
import os
import time
from pathlib import Path
from typing import Any

import httpx

DEFAULT_ENDPOINT = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
DEFAULT_MODELS = "glm-4.6v-flash,glm-4.1v-thinking-flash"

# 免费模型常见限流：HTTP 429、错误码 1302（并发/速率限制）、1305（平台过载）。
RATE_LIMIT_CODES = {429, 1302, 1305}
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 官方上限 10MB
BACKOFF_SECONDS = (2.0, 4.0)  # 每次退避重试的等待时间
TIMEOUT_SECONDS = 60.0

_MIME_BY_SUFFIX = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
}


class GLMVisionError(RuntimeError):
    """调用失败时抛出，携带面向使用者的可读信息。"""


def _endpoint() -> str:
    return os.environ.get("GLM_API_BASE", DEFAULT_ENDPOINT)


def _api_keys() -> list[str]:
    """读取 API Key，支持逗号分隔多 Key 轮询。"""
    raw = os.environ.get("ZHIPU_API_KEY", "")
    keys = [k.strip() for k in raw.split(",") if k.strip()]
    if not keys:
        raise GLMVisionError(
            "未配置 API Key：请设置环境变量 ZHIPU_API_KEY"
            "（多个 Key 用英文逗号分隔，如 key1,key2）"
        )
    return keys


def _models() -> list[str]:
    """模型优先级，逗号分隔，前面的优先。"""
    raw = os.environ.get("GLM_VISION_MODELS", DEFAULT_MODELS)
    return [m.strip() for m in raw.split(",") if m.strip()]


def _image_to_data_uri(image: str) -> str:
    """本地路径转 data URI；URL / data URI 原样返回。"""
    if image.startswith(("http://", "https://", "data:")):
        return image
    path = Path(image).expanduser()
    if not path.is_file():
        raise GLMVisionError(f"图片不存在：{image}")
    size = path.stat().st_size
    if size > MAX_IMAGE_BYTES:
        raise GLMVisionError(
            f"图片超过 10MB 上限：{image}（{size} 字节），请先压缩后再试"
        )
    mime = _MIME_BY_SUFFIX.get(path.suffix.lower())
    if mime is None:
        raise GLMVisionError(
            f"不支持的图片格式：{path.suffix}，支持 jpg/jpeg/png/webp/gif/bmp"
        )
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


def build_request(
    prompt: str,
    images: list[str],
    temperature: float = 0.7,
    max_tokens: int = 2048,
    thinking: bool = False,
) -> dict[str, Any]:
    """构造 OpenAI 兼容请求体（model 字段由调用方填充）。"""
    content: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
    for img in images:
        content.append(
            {"type": "image_url", "image_url": {"url": _image_to_data_uri(img)}}
        )
    payload: dict[str, Any] = {
        "messages": [{"role": "user", "content": content}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if thinking:
        # 仅当显式开启时才传 thinking，避免部分模型不支持导致 400。
        payload["thinking"] = {"type": "enabled"}
    return payload


def _parse_response(data: dict[str, Any], model: str) -> dict[str, Any]:
    try:
        message = data["choices"][0]["message"]
        content = message["content"]
    except (KeyError, IndexError, TypeError) as exc:
        snippet = json.dumps(data, ensure_ascii=False)[:500]
        raise GLMVisionError(f"响应格式异常：{snippet}") from exc

    # content 可能是 str，也可能是分段 list。
    if isinstance(content, list):
        parts = [
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and "text" in block
        ]
        text = "".join(parts)
    else:
        text = str(content)

    result: dict[str, Any] = {"model": model, "content": text.strip()}
    reasoning = message.get("reasoning_content")
    if reasoning:
        result["reasoning"] = reasoning
    return result


def _raise_api_error(resp: httpx.Response) -> None:
    """非限流错误（401/400 等）直接报错，不降级、不重试，避免掩盖配置问题。"""
    try:
        body = resp.json()
    except ValueError:
        body = resp.text[:300]
    raise GLMVisionError(f"API 返回 {resp.status_code}：{body}")


def call_glm(
    prompt: str,
    images: list[str],
    temperature: float = 0.7,
    max_tokens: int = 2048,
    thinking: bool = False,
    timeout: float = TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """带限流韧性调用 GLM 视觉模型。

    策略：按模型优先级遍历 → 每个模型下轮询各 Key → 每个 (模型, Key)
    组合内对限流退避重试一次。非限流错误立即抛出。
    """
    keys = _api_keys()
    models = _models()
    payload = build_request(
        prompt=prompt,
        images=images,
        temperature=temperature,
        max_tokens=max_tokens,
        thinking=thinking,
    )
    started = time.monotonic()
    last_error: str | None = None

    with httpx.Client(timeout=timeout) as client:
        for model in models:
            payload["model"] = model
            for key in keys:
                headers = {
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                }
                # 首次尝试 + 一次退避重试（限流/网络错误才重试）。
                for attempt in range(len(BACKOFF_SECONDS) + 1):
                    try:
                        resp = client.post(_endpoint(), json=payload, headers=headers)
                    except httpx.HTTPError as exc:
                        last_error = f"网络错误：{exc}"
                        if attempt < len(BACKOFF_SECONDS):
                            time.sleep(BACKOFF_SECONDS[attempt])
                            continue
                        break  # 该 Key 网络错误，换下一个 Key

                    if resp.status_code == 200:
                        result = _parse_response(resp.json(), model)
                        result["elapsed_ms"] = int(
                            (time.monotonic() - started) * 1000
                        )
                        return result

                    if resp.status_code in RATE_LIMIT_CODES:
                        last_error = f"限流（HTTP {resp.status_code}）"
                        if attempt < len(BACKOFF_SECONDS):
                            time.sleep(BACKOFF_SECONDS[attempt])
                            continue
                        break  # 该 Key 两次都限流，换下一个 Key

                    # 非限流错误：不降级不重试，直接暴露真实原因。
                    _raise_api_error(resp)

    raise GLMVisionError(
        "所有可用模型与 API Key 均被限流或调用失败，请稍后错峰重试"
        + (f"（最后错误：{last_error}）" if last_error else "")
    )
