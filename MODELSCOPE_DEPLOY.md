# 魔搭社区（ModelScope）托管部署指南

本项目已发布为可通过 `uvx` 安装的 Python 包，并已推送至 GitHub：

- 仓库地址：https://github.com/River831/glm-vision-mcp
- 包名（entry point）：`glm-vision-mcp`
- 部署方式：**GitHub 仓库 + uvx**（无需 PyPI 账号）

## 环境要求

- GitHub 仓库已存在并包含本包（已推送，commit 见仓库历史）
- 魔搭账号（https://modelscope.cn/ 注册登录）

## 魔搭控制台操作步骤

1. 登录 https://modelscope.cn/ ，进入 **MCP 部署服务**。
2. 点击 **自定义 MCP 部署**。
3. 填写服务配置：

   | 字段 | 填写值 |
   |---|---|
   | 安装命令（Command） | `uvx` |
   | 参数（Args） | `--from` `git+https://github.com/River831/glm-vision-mcp.git` `glm-vision-mcp` `--transport` `stdio` |

   > ⚠️ **关键**：命令框只填 `uvx`。后面 5 个词全部作为独立「参数」填。
   > 如果界面只有一个「参数」输入框，用空格分隔写成一行：
   > `--from git+https://github.com/River831/glm-vision-mcp.git glm-vision-mcp --transport stdio`

4. 环境变量：`ZHIPU_API_KEY` 可先留空（选填），部署完成后再填。
5. 点击部署，等待实例状态变为「运行中」。

## 部署后填写 API Key

1. 进入实例的「环境变量」设置。
2. 新增一项：`ZHIPU_API_KEY` = 你的智谱 API Key
   （获取：https://open.bigmodel.cn/usercenter/apikeys ，glm-4.6v-flash 免费）。
3. 重启实例使环境变量生效。

## 部署后验证

1. 让模型「列出 MCP 工具」，应看到：
   - `analyze_image` —— 图片分析 / OCR / 多图对比
   - `check_config` —— 检查 Key 与端点配置（不会泄露 Key）
2. 调用 `check_config`：返回 `"api_key_configured": true` 即 Key 生效。
3. 让模型「描述这张图片」，即可云端识图。

## 本地复现验证（可选）

```powershell
# 模拟魔搭拉取 GitHub 仓库运行（与部署同一条链路）
uvx --from "git+https://github.com/River831/glm-vision-mcp.git" glm-vision-mcp --transport stdio
```

## 常见问题

| 现象 | 原因 | 解决 |
|---|---|---|
| 部署失败 / 找不到包 | 仓库名或包名拼错、uvx 拉不到 GitHub | 确认仓库是 public；参数顺序：`--from git+URL glm-vision-mcp --transport stdio` |
| `check_config` 显示 api_key_configured: false | 环境变量未填或未重启 | 在实例环境变量填 `ZHIPU_API_KEY` 并重启实例 |
| 调用报 401 | Key 失效/复制漏字 | 去智谱控制台重新生成 Key |
| 调用报 429/限流 | 免费模型高峰期 | 稍等 15~30 秒重试（已内置自动重试 + 模型降级） |
| GitHub 推送需认证 | 需 Personal Access Token | https://github.com/settings/tokens 创建带 repo 权限的 Token |

## 安全提示

- Key 不写进代码、不提交 Git；魔搭实例环境变量里填写。
- 若担心 Key 泄露，可在智谱控制台随时吊销并重新生成。
