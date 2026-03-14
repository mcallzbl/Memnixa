# Memnixa Architecture

[Back to Index](../README.md) | [Project Overview](../README.en.md) | [中文版本](architecture.zh-CN.md)

## Design Goals

- Keep the first version small and runnable
- Separate gateway, runtime, and provider adapter from the start
- Normalize tool-calling so more providers can be added later

## Layers

### 1. Gateway

Files:

- `src/memnixa/gateway/cli.py`
- `src/memnixa/gateway/client.py`
- `src/memnixa/gateway/messages.py`
- `src/memnixa/gateway/server.py`
- `src/memnixa/channels/*`

Responsibilities:

- Parse CLI input
- Normalize `InboundMessageContext`
- Generate `session_id`, `run_id`, and `message_id`
- Decide between local runtime and standalone gateway
- Receive HTTP / Feishu / QQ traffic
- Manage config, data export, and CLI history under `~/.memnixa`

### 2. Runtime

Files:

- `src/memnixa/agent.py`
- `src/memnixa/context.py`
- `src/memnixa/session.py`

Responsibilities:

- Load history from SQLite
- Manage session metadata such as the active `provider_id`
- Build model context
- Execute the model/tool loop
- Handle built-in commands like `/models` and `/use <id>`

### 3. Provider Compatibility

Files:

- `src/memnixa/providers/base.py`
- `src/memnixa/providers/manager.py`
- `src/memnixa/providers/registry.py`
- `src/memnixa/providers/compat.py`
- `src/memnixa/providers/openai_compatible.py`

Responsibilities:

- Resolve provider presets
- Resolve configured provider ids
- Normalize request payloads
- Hide provider-specific differences

### 4. Tools

Files:

- `src/memnixa/tools/base.py`
- `src/memnixa/tools/filesystem.py`
- `src/memnixa/tools/shell.py`

Responsibilities:

- Define tool schemas
- Execute real capabilities
- Return plain-text results

## Message Flow

```text
CLI / channel message
  -> InboundMessageContext
  -> SessionStore(load session metadata)
  -> ProviderManager(resolve current provider)
  -> AgentRuntime.run_turn()
  -> Provider.chat()
  -> ToolRegistry.execute()
  -> SQLite persistence
```

```text
memnixa config sync
  -> built-in example config
  -> merge missing fields
  -> preserve user-defined fields
```

```text
memnixa data dump
  -> read SQLite
  -> print session and message data
```

## Why This Shape

- `nanobot` informs the lightweight loop and normalized message handling
- `openclaw` informs the gateway/runtime/provider separation
- SQLite plus session metadata keeps model switching and multi-channel context stable

