# Memnixa 架构文档

[返回入口](../README.md) | [中文总览](../README.zh-CN.md) | [English Version](architecture.en.md)

## 设计目标

- 首版保持小而可运行
- 从一开始就分离 gateway、runtime、provider adapter
- 统一工具调用结构，方便后续增加 provider

## 分层

### 1. Gateway

涉及文件：

- `src/memnixa/gateway/cli.py`
- `src/memnixa/gateway/client.py`
- `src/memnixa/gateway/messages.py`
- `src/memnixa/gateway/server.py`
- `src/memnixa/channels/*`

职责：

- 解析 CLI 输入
- 规范化 `InboundMessageContext`
- 生成 `session_id`、`run_id`、`message_id`
- 决定走本地 runtime 还是独立 gateway
- 接收 HTTP / 飞书 / QQ 消息
- 管理 `~/.memnixa` 下的配置、数据导出和历史输入

### 2. Runtime

涉及文件：

- `src/memnixa/agent.py`
- `src/memnixa/context.py`
- `src/memnixa/session.py`

职责：

- 从 SQLite 读取历史
- 管理 session 元数据，例如当前 `provider_id`
- 构建模型上下文
- 执行模型调用与工具循环
- 处理 `/models`、`/use <id>` 这类内建命令

### 3. Provider Compatibility

涉及文件：

- `src/memnixa/providers/base.py`
- `src/memnixa/providers/manager.py`
- `src/memnixa/providers/registry.py`
- `src/memnixa/providers/compat.py`
- `src/memnixa/providers/openai_compatible.py`

职责：

- 解析 provider 预设
- 解析配置中的 provider 编号
- 统一请求 payload
- 隐藏 provider 差异

### 4. Tools

涉及文件：

- `src/memnixa/tools/base.py`
- `src/memnixa/tools/filesystem.py`
- `src/memnixa/tools/shell.py`

职责：

- 定义工具 schema
- 执行真实能力
- 以纯文本形式返回结果

## 消息流

```text
CLI / 渠道消息
  -> InboundMessageContext
  -> SessionStore(读取 session 元数据)
  -> ProviderManager(解析当前 provider)
  -> AgentRuntime.run_turn()
  -> Provider.chat()
  -> ToolRegistry.execute()
  -> SQLite 持久化
```

```text
memnixa config sync
  -> 内置示例配置
  -> 合并缺失字段
  -> 保留用户已有字段
```

```text
memnixa data dump
  -> 读取 SQLite
  -> 输出 session 与 message 数据
```

## 为什么这样设计

- `nanobot` 给了轻量循环和消息归一化的思路
- `openclaw` 给了 gateway/runtime/provider 分层的方向
- SQLite + session 元数据让模型切换与多渠道上下文更稳定

