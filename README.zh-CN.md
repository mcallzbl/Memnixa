# Memnixa 中文文档

[English Version](README.md)  | [架构文档](docs/architecture.zh-CN.md)

## 项目简介

Memnixa 是一个 Python 智能体

支持 CLI、gateway、SQLite 持久化、多模型配置与会话级切换

这个项目目前主要为自用，同时整理到了可安装、可部署的程度。

## 当前能力

- 根据工作区信息、系统提示词、工具列表与会话历史构建上下文
- 调用 OpenAI 兼容的 `/chat/completions` 接口
- 执行工具并将结果回填给模型
- 既可以直接作为 CLI 运行，也可以作为独立 gateway 运行
- gateway 可同时接收 HTTP、飞书、QQ
- 使用 SQLite 存储 session、消息和 session 元数据
- 支持配置多个 provider，并按 session 动态切换模型
- 支持 OpenClaw 风格的本地 Skills 发现与按需读取
- 支持渠道身份归一，本地 CLI 固定视为主人
- 已绑定到主人的直聊消息可与本地 `main` 会话共享上下文

## 安装

使用 `uv` 从 PyPI 直接安装：

```bash
uv tool install memnixa
```

或者使用 `pipx` 安装：

```bash
pipx install memnixa
```

安装完成后，可以直接使用 `memnixa` 命令：

```bash
memnixa --help
```

如果你要在本地开发这个项目，再使用源码安装：

```bash
uv tool install --editable .
```

本地开发时也可以使用 `Makefile`：

```bash
make help
make sync
make install
make run
```

## 快速开始

1. 同步默认配置到 `~/.memnixa/config.json`

```bash
memnixa config sync
```

2. 查看或打开配置文件

```bash
memnixa config path
memnixa config open
```

3. 安装好包后添加一个模型

最直接的方式是使用内置命令追加一个 provider 配置，而不是手动编辑 JSON。

例如添加 OpenAI：

```bash
memnixa config add-model \
  --provider openai_chatgpt \
  --api-key YOUR_OPENAI_API_KEY \
  --model gpt-4.1-mini \
  --id openai \
  --label "OpenAI GPT-4.1 Mini" \
  --set-default
```

例如添加智谱 Coding Plan：

```bash
memnixa config add-model \
  --provider zhipu_coding_plan \
  --api-key YOUR_ZHIPU_API_KEY \
  --model glm-4.7 \
  --id zhipu \
  --label "Zhipu GLM-4.7" \
  --set-default
```

例如添加自定义 OpenAI 兼容接口：

```bash
memnixa config add-model \
  --provider custom_openai_compatible \
  --api-key YOUR_API_KEY \
  --api-base http://localhost:8000/v1 \
  --model your-model-name \
  --id local-model \
  --label "Local Compatible Model" \
  --set-default
```

执行后，配置会写入 `~/.memnixa/config.json` 或当前项目的 `config.json`，之后就可以直接连接到大模型。

4. 如有需要，再手动补充或调整配置字段

5. 启动 CLI

```bash
memnixa
```

6. 单次执行

```bash
memnixa --message "Summarize this repository"
```

7. 启动 gateway

```bash
memnixa gateway
```

8. 在渠道对话里查看当前身份

先在飞书或 QQ 里给 Memnixa 发：

```text
/whoami
```

它会直接回显当前这条消息解析到的：

- `identity_status`
- `actor_user_id`
- `actor_external_id`
- `actor_is_owner`
- `session_id`

其中最重要的是 `actor_external_id`，后面绑定主人时会用到。

9. 在本地把这个渠道身份绑定给主人

例如飞书：

```bash
memnixa identity bind-owner --channel feishu --external-id YOUR_FEISHU_OPEN_ID
```

例如 QQ：

```bash
memnixa identity bind-owner --channel qq --external-id YOUR_QQ_EXTERNAL_ID
```

执行后，这个渠道身份就会被系统层认定为主人，不依赖大模型自己推断。

10. 绑定后继续在渠道私聊或本地 CLI 中对话

当前规则是：

- 本地 `cli` 永远视为主人，固定进入 `main`
- 已绑定到主人的直聊消息也会进入 `main`
- 未绑定身份或群聊消息不会自动并入 `main`

所以当您把飞书或 QQ 的私聊身份绑定给主人后，本地和该渠道私聊会共享同一段上下文。

11. 查看 SQLite 数据

```bash
memnixa data dump
memnixa data dump --session-id main
memnixa data export-memory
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
- `providers[].context_window_tokens`：可选，单个模型的上下文窗口上限
- `providers[].max_output_tokens`：可选，单个模型的输出预留上限
- `workspace`：工具执行与上下文读取的工作区
- `database_path`：SQLite 数据库路径
- `cli_via`：`local` / `gateway` / `auto`
- `context_window_tokens`：全局默认上下文窗口
- `max_output_tokens`：全局默认输出预留
- `context_warn_threshold_ratio`：接近窗口时的告警阈值
- `context_compact_threshold_ratio`：触发上下文压缩的阈值
- `context_safety_margin_tokens`：输入预算的保守余量
- `context_compaction_max_rounds`：单次进入模型前最多做几轮压缩
- `memory.enabled`：是否开启长期记忆提取与召回
- `memory.extraction_provider_id`：开启记忆时必填，必须指向一个已配置的 provider id
- `memory.extraction_timeout_seconds`：记忆提取请求专用超时秒数
- `memory.retrieval_limit`：每次注入或搜索返回的最大记忆条数
- `memory.max_injected_chars`：注入模型上下文的记忆总字符上限

渠道相关字段：

- `channels.feishu.enabled`
- `channels.feishu.app_id`
- `channels.feishu.app_secret`
- `channels.feishu.group_policy`
- `channels.qq.enabled`
- `channels.qq.app_id`
- `channels.qq.secret`

飞书配置可直接参考 OpenClaw 官方文档：
<https://docs.openclaw.ai/channels/feishu>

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
/whoami
```

- `/models` 查看所有可用模型
- `/use <id>` 只切换当前 session
- `/whoami` 查看当前这条消息对应的身份解析结果
- 当前选择会写入 SQLite 的 session 元数据

## 长期记忆

Memnixa 现在提供一层首版长期记忆能力，叠加在已有的会话历史和压缩摘要之上。

设计方式：

- 会话历史仍然负责短期连续性
- `session_compactions` 仍然只存储会话压缩摘要
- 长期记忆单独存储在 SQLite 的 `memory_items` 表中
- 记忆作用域分为 `self`、`agent`、`user`、`session`

开启记忆后：

- Memnixa 会在当前轮开始前，把召回到的稳定记忆作为额外 `system` 消息注入
- 模型可以主动调用 `memory_search` 和 `memory_get`
- 当前轮结束后，Memnixa 会调用配置好的记忆提取 provider，提取候选长期记忆，再做校验与落库

### 配置

建议增加独立的 `memory` 配置块：

```json
{
  "memory": {
    "enabled": true,
    "extraction_provider_id": "8",
    "extraction_timeout_seconds": 20,
    "retrieval_limit": 5,
    "max_injected_chars": 2400
  }
}
```

规则：

- `memory.enabled = true` 时必须配置 `memory.extraction_provider_id`
- `memory.extraction_provider_id` 必须对应 `providers[]` 里真实存在的 id
- 更推荐使用一个更便宜的小模型作为提取器，例如 8B 级别模型

### 推荐的多 Provider 方案

可以让一个主模型负责正常 agent 循环，再让一个更小的模型专门做记忆提取：

```json
{
  "default_provider": "1",
  "providers": [
    {
      "id": "1",
      "preset": "zhipu_coding_plan",
      "api_key": "YOUR_MAIN_KEY",
      "model": "glm-4.7"
    },
    {
      "id": "8",
      "preset": "custom_openai_compatible",
      "api_key": "YOUR_MEMORY_KEY",
      "api_base": "http://localhost:11434/v1",
      "model": "qwen-memory-8b",
      "label": "Memory Extractor 8B"
    }
  ],
  "memory": {
    "enabled": true,
    "extraction_provider_id": "8",
    "extraction_timeout_seconds": 20
  }
}
```

### 记忆工具

开启记忆后，运行时会额外注册：

- `memory_search`：搜索与当前请求相关的长期记忆
- `memory_get`：查看 `memory_search` 返回的某条记忆详情

### 导出

您现在可以通过下面两个接口导出全部长期记忆：

```bash
memnixa data export-memory
```

或者通过 gateway：

```text
GET /v1/memory/export
```

### 会存什么

提取器预期会生成这类更稳定、更值得保留的信息：

- 偏好
- 约束
- 纠正
- 目标
- 项目事实
- 自我认知
- 决策
- 待办
- 用户画像

像 API Key、密码、Cookie、Token 这类敏感信息会被过滤，不应该进入长期记忆。

其中 `self_model` 会写入固定作用域 `self:memnixa`，用于保存智能体自己的长期身份、角色、能力边界和行为契约。这类记忆会跨用户、跨 session、跨当前工作区上下文生效。

## Skills

Memnixa 现在支持一版 OpenClaw 风格的本地 Skills 能力。

设计方式：

- 运行时会发现本地 skill 目录中的 `SKILL.md`
- 系统提示只会注入可用 skill 清单，不会默认把所有 skill 内容塞进上下文
- 模型需要时再调用 `skill_read` 按需读取某个 skill
- 也可以先调用 `skill_list` 看当前有哪些可用 skills

当前支持的发现路径，按优先级从高到低：

- `<workspace>/skills`
- `<workspace>/.agents/skills`
- `~/.agents/skills`
- `~/.memnixa/skills`

每个 skill 目录至少需要一个 `SKILL.md`，推荐使用 AgentSkills 风格的 frontmatter：

```md
---
name: release-checklist
description: Use when preparing a release checklist or release notes.
---

# Release Checklist

Always confirm version, changelog, and tests.
```

运行时提供的 skill 工具：

- `skill_list`：列出当前可用的 skills
- `skill_read`：读取选中 skill 的 `SKILL.md` 或同目录参考文件

## 身份绑定

如果您希望某个飞书或 QQ 直聊和本地 CLI 共享主人上下文，推荐流程如下：

1. 在该渠道私聊里发送 `/whoami`
2. 记下返回里的 `actor_external_id`
3. 在本地执行 `memnixa identity bind-owner --channel <channel> --external-id <id>`
4. 之后该渠道直聊会被路由到主会话 `main`

可用命令：

```bash
memnixa identity bind-owner --channel feishu --external-id YOUR_FEISHU_OPEN_ID
memnixa identity bind-owner --channel qq --external-id YOUR_QQ_EXTERNAL_ID
memnixa identity list
```

说明：

- `bind-owner` 只能通过本地 CLI 执行，用来把某个外部身份绑定给主人
- `identity list` 用于查看当前数据库里的规范用户与外部身份绑定
- 目前更建议绑定私聊身份，不建议先绑定群聊身份

## 用户目录

默认用户级数据目录为 `~/.memnixa`：

- `~/.memnixa/config.json`
- `~/.memnixa/memnixa.db`
- `~/.memnixa/cli_history`

不带 `--config` 时，配置查找顺序是：

1. `./config.json`
2. `~/.memnixa/config.json`

## 说明

- 模型调用层目前优先支持 OpenAI 兼容接口
- 内置工具有 `list_dir`、`read_file`、`write_file`、`run_command`
- 当历史上下文接近窗口上限时，Memnixa 会把较早的消息压缩为摘要，并保留最近的活动尾部消息
- 如果模型直接返回上下文超限错误，Memnixa 会尝试自动压缩并重试
- `memnixa` 默认启动交互式 CLI
- `memnixa gateway` 启动 HTTP 与已启用渠道监听
