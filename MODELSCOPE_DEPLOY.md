# 魔搭社区（ModelScope）托管部署指南

本项目的 MCP 服务器已打包成可通过 `uvx` 安装的 Python 包（`glm-vision-mcp`），
可以直接在魔搭社区的「MCP 部署服务 → 自定义 MCP」中部署，远端随时可调用。

## 关键事实

- 魔搭托管的是 **stdio 模式**：魔搭负责运行你的 MCP 实例，通过它自己的通道与
  模型对话，不需要你自己准备服务器或公网 URL。
- 安装命令统一填 `uvx`（魔搭的 Linux 环境已内置）。
- `ZHIPU_API_KEY` 是**选填**项：部署时可留空，部署完成后在实例的环境变量里填。

## 前置条件：把包发布到 PyPI

魔搭的自定义部署从 **PyPI**（或 Git 仓库）拉取你的包。二选一：

### 方式 A：发布到 PyPI（推荐，魔搭官方要求）

1. 安装并配置发布工具（本地先跑通）：
   ```powershell
   uv tool install twine
   ``` 
2. 构建分发包：
   ```powershell
   cd glm-vision-mcp
   uv build
   ```
   产物在 `dist/` 下（`glm_vision_mcp-1.0.0-py3-none-any.whl`）。
3. 上传到 PyPI（需要先在 https://pypi.org 注册账号并创建 API token）：
   ```powershell
   twine upload dist/*
   ```
4. 记录你的包名 `glm-vision-mcp`（即 `pyproject.toml` 里的 name）。

> 如果你还没有 PyPI 账号/不想公开，也可用「方式 B」推到一个 GitHub 仓库，
> 魔搭从 Git 拉取（安装命令仍填 `uvx`）。

## 魔搭控制台操作步骤

1. 登录 https://modelscope.cn/ ，进入 **MCP 部署服务**（顶部导航或「创空间/服务」区）。
2. 点击 **自定义 MCP 部署**。
3. 填写服务配置：

   | 字段 | 填写值 |
   |---|---|
   | 安装命令（Command） | `uvx` |
   | 参数（第一个） | `glm-vision-mcp` |
   | 参数（第二个） | `--transport` |
   | 参数（第三个） | `stdio` |

   > ⚠️ 注意：不要把所有内容粘进「命令」一个框里。命令框只填 `uvx`，
   > 后面三个词分别作为三个独立参数（参照魔搭托管 STDIO 的要求，空格分隔的词拆开填）。
   > 如果界面只有一个「参数」输入框，用空格分隔写：`glm-vision-mcp --transport stdio`。

4. 环境变量：先把 `ZHIPU_API_KEY` 留空（选填），部署完成后再填：
   - 在你刚才的智谱 Key 基础上，进入实例的环境变量设置，添加
     `ZHIPU_API_KEY = 861f79a2afd340599c842706f6578939.SKJZdeGbXBHrjLdE`
     （换成你自己的真实 Key）。
5. 点击部署，等待实例状态变为「运行中」。

## 部署后如何验证

1. 魔搭会给你的实例一个地址/入口。在魔搭 MCP 实验场或你的客户端
   （如 Kelivo / Cherry Studio）里连接该 MCP。
2. 让它「列出工具」，应能看到两个工具：
   - `analyze_image` —— 图片分析 / OCR / 多图对比
   - `check_config` —— 检查 Key 是否配置成功（不会泄露 Key）
3. 调用 `check_config`：若返回 `"api_key_configured": true`，说明 Key 已生效；
   然后让模型「描述这张图片」即可。

## 常见问题

| 现象 | 原因 | 解决 |
|---|---|---|
| 部署失败 / 找不到包 | 包未发布到 PyPI，或包名拼错 | 确认 `twine upload` 成功，包名是 `glm-vision-mcp` |
| `check_config` 显示 api_key_configured: false | 环境变量未填或未重启 | 在实例环境变量填 `ZHIPU_API_KEY` 并重启实例 |
| 调用报 401 | Key 失效 | 去智谱控制台重新生成 Key |
| 调用报 429/限流 | 免费模型高峰期 | 稍等 15~30 秒重试（已内置自动重试 + 模型降级） |

## 安全提示

- Key 别写进代码或提交到仓库；魔搭实例环境变量是选填项，建议部署后再填。
- 若担心 Key 泄露，可在智谱控制台随时吊销重建。
