# VoidBot 中文文档

[返回文档入口](README.md) | [English Version](README.en.md) | [架构文档](docs/architecture.zh-CN.md)

## 项目简介

VoidBot 是一个 Python 智能体运行时，设计重点有三点：

- 借鉴 `nanobot` 的轻量执行循环与会话持久化思路
- 借鉴 `openclaw` 的 provider 兼容层与 gateway/runtime 分层
- 保持首版可运行，同时支持 CLI、gateway、SQLite 持久化、多模型配置与会话级切换

## 当前能力

- 根据工作区信息、系统提示词、工具列表与会话历史构建上下文
- 调用 OpenAI 兼容的 `/chat/completions` 接口
- 执行工具并将结果回填给模型
- 既可以直接作为 CLI 运行，也可以作为独立 gateway 运行
- gateway 可同时接收 HTTP、飞书、QQ
- 使用 SQLite 存储 session、消息和 session 元数据
- 支持配置多个 provider，并按 session 动态切换模型

## 安装

```bash
uv tool install --editable .
```

安装完成后，可以直接使用：

```bash
voidbot --help
```

也可以使用 `Makefile`：

```bash
make help
make sync
make install
make run
```

## 快速开始

1. 同步默认配置到 `~/.voidbot/config.json`

```bash
voidbot config sync
```

2. 查看或打开配置文件

```bash
voidbot config path
voidbot config open
```

3. 填写真实的 API Key 与模型配置

4. 启动 CLI

```bash
voidbot
```

5. 单次执行

```bash
voidbot --message "Summarize this repository"
```

6. 启动 gateway

```bash
voidbot gateway
```

7. 查看 SQLite 数据

```bash
voidbot data dump
voidbot data dump --session-id main
```

常用 `make` 目标：

- `make help`
- `make sync`
- `make sync-dev`
- `make install`
- `make reinstall`
- `make run`
- `make gateway`
- `make test`
- `make fmt`
- `make lint`

## 配置结构

核心配置字段：

- `default_provider`：新 session 默认使用的 provider 编号
- `providers`：模型配置列表
- `providers[].id`：稳定编号，用于 `/use <id>` 切换
- `providers[].preset`：provider 预设名
  可用内置预设包括 `openai_chatgpt`、`zhipu_coding_plan`、`siliconflow`、`custom_openai_compatible`
- `providers[].api_key`：模型 API Key
- `providers[].api_base`：可选的兼容接口地址
- `providers[].model`：模型名
- `providers[].label`：显示名称
- `workspace`：工具执行与上下文读取的工作区
- `database_path`：SQLite 数据库路径
- `cli_via`：`local` / `gateway` / `auto`

渠道相关字段：

- `channels.feishu.enabled`
- `channels.feishu.app_id`
- `channels.feishu.app_secret`
- `channels.feishu.group_policy`
- `channels.qq.enabled`
- `channels.qq.app_id`
- `channels.qq.secret`

## 动态切换模型

每个 provider 都有唯一编号，例如：

```json
{
  "default_provider": "1",
  "providers": [
    { "id": "1", "preset": "zhipu_coding_plan", "api_key": "...", "model": "glm-4.7" },
    { "id": "2", "preset": "openai_chatgpt", "api_key": "...", "model": "gpt-4.1-mini" },
    { "id": "3", "preset": "siliconflow", "api_key": "...", "model": "deepseek-ai/DeepSeek-V3" }
  ]
}
```

在对话中可使用：

```text
/models
/use 2
```

- `/models` 查看所有可用模型
- `/use <id>` 只切换当前 session
- 当前选择会写入 SQLite 的 session 元数据

## 用户目录

默认用户级数据目录为 `~/.voidbot`：

- `~/.voidbot/config.json`
- `~/.voidbot/voidbot.db`
- `~/.voidbot/cli_history`

不带 `--config` 时，配置查找顺序是：

1. `./config.json`
2. `~/.voidbot/config.json`

## 说明

- 模型调用层目前优先支持 OpenAI 兼容接口
- 内置工具有 `list_dir`、`read_file`、`write_file`、`run_command`
- `voidbot` 默认启动交互式 CLI
- `voidbot gateway` 启动 HTTP 与已启用渠道监听
