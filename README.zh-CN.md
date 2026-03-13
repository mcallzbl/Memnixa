# VoidBot 中文文档

[返回文档入口](README.md) | [English Version](README.en.md) | [架构文档](docs/architecture.zh-CN.md)

## 项目简介

VoidBot 是一个 Python 智能体

支持 CLI、gateway、SQLite 持久化、多模型配置与会话级切换

## 当前能力

- 根据工作区信息、系统提示词、工具列表与会话历史构建上下文
- 调用 OpenAI 兼容的 `/chat/completions` 接口
- 执行工具并将结果回填给模型
- 既可以直接作为 CLI 运行，也可以作为独立 gateway 运行
- gateway 可同时接收 HTTP、飞书、QQ
- 使用 SQLite 存储 session、消息和 session 元数据
- 支持配置多个 provider，并按 session 动态切换模型
- 支持渠道身份归一，本地 CLI 固定视为主人
- 已绑定到主人的直聊消息可与本地 `main` 会话共享上下文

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

3. 安装后添加一个模型

最直接的方式是使用内置命令追加一个 provider 配置，而不是手动编辑 JSON。

例如添加 OpenAI：

```bash
voidbot config add-model \
  --provider openai_chatgpt \
  --api-key YOUR_OPENAI_API_KEY \
  --model gpt-4.1-mini \
  --id openai \
  --label "OpenAI GPT-4.1 Mini" \
  --set-default
```

例如添加智谱 Coding Plan：

```bash
voidbot config add-model \
  --provider zhipu_coding_plan \
  --api-key YOUR_ZHIPU_API_KEY \
  --model glm-4.7 \
  --id zhipu \
  --label "Zhipu GLM-4.7" \
  --set-default
```

例如添加自定义 OpenAI 兼容接口：

```bash
voidbot config add-model \
  --provider custom_openai_compatible \
  --api-key YOUR_API_KEY \
  --api-base http://localhost:8000/v1 \
  --model your-model-name \
  --id local-model \
  --label "Local Compatible Model" \
  --set-default
```

执行后，配置会写入 `~/.voidbot/config.json` 或当前项目的 `config.json`，之后就可以直接连接到大模型。

4. 如有需要，再手动补充或调整配置字段

5. 启动 CLI

```bash
voidbot
```

6. 单次执行

```bash
voidbot --message "Summarize this repository"
```

7. 启动 gateway

```bash
voidbot gateway
```

8. 在渠道对话里查看当前身份

先在飞书或 QQ 里给 VoidBot 发：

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
voidbot identity bind-owner --channel feishu --external-id YOUR_FEISHU_OPEN_ID
```

例如 QQ：

```bash
voidbot identity bind-owner --channel qq --external-id YOUR_QQ_EXTERNAL_ID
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
/whoami
```

- `/models` 查看所有可用模型
- `/use <id>` 只切换当前 session
- `/whoami` 查看当前这条消息对应的身份解析结果
- 当前选择会写入 SQLite 的 session 元数据

## 身份绑定

如果您希望某个飞书或 QQ 直聊和本地 CLI 共享主人上下文，推荐流程如下：

1. 在该渠道私聊里发送 `/whoami`
2. 记下返回里的 `actor_external_id`
3. 在本地执行 `voidbot identity bind-owner --channel <channel> --external-id <id>`
4. 之后该渠道直聊会被路由到主会话 `main`

可用命令：

```bash
voidbot identity bind-owner --channel feishu --external-id YOUR_FEISHU_OPEN_ID
voidbot identity bind-owner --channel qq --external-id YOUR_QQ_EXTERNAL_ID
voidbot identity list
```

说明：

- `bind-owner` 只能通过本地 CLI 执行，用来把某个外部身份绑定给主人
- `identity list` 用于查看当前数据库里的规范用户与外部身份绑定
- 目前更建议绑定私聊身份，不建议先绑定群聊身份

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
- 当历史上下文接近窗口上限时，VoidBot 会把较早的消息压缩为摘要，并保留最近的活动尾部消息
- 如果模型直接返回上下文超限错误，VoidBot 会尝试自动压缩并重试
- `voidbot` 默认启动交互式 CLI
- `voidbot gateway` 启动 HTTP 与已启用渠道监听
