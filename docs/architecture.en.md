# VoidBot Architecture

[Back to Index](../README.md) | [Project Overview](../README.en.md) | [中文版本](architecture.zh-CN.md)

## Design Goals

- Keep the first version small and runnable
- Separate gateway, runtime, and provider adapter from the start
- Normalize tool-calling so more providers can be added later

## Layers

### 1. Gateway

Files:

- `src/voidbot/gateway/cli.py`
- `src/voidbot/gateway/client.py`
- `src/voidbot/gateway/messages.py`
- `src/voidbot/gateway/server.py`
- `src/voidbot/channels/*`

Responsibilities:

- Parse CLI input
- Normalize `InboundMessageContext`
- Generate `session_id`, `run_id`, and `message_id`
- Decide between local runtime and standalone gateway
- Receive HTTP / Feishu / QQ traffic
- Manage config, data export, and CLI history under `~/.voidbot`

### 2. Runtime

Files:

- `src/voidbot/agent.py`
- `src/voidbot/context.py`
- `src/voidbot/session.py`

Responsibilities:

- Load history from SQLite
- Manage session metadata such as the active `provider_id`
- Build model context
- Execute the model/tool loop
- Handle built-in commands like `/models` and `/use <id>`

### 3. Provider Compatibility

Files:

- `src/voidbot/providers/base.py`
- `src/voidbot/providers/manager.py`
- `src/voidbot/providers/registry.py`
- `src/voidbot/providers/compat.py`
- `src/voidbot/providers/openai_compatible.py`

Responsibilities:

- Resolve provider presets
- Resolve configured provider ids
- Normalize request payloads
- Hide provider-specific differences

### 4. Tools

Files:

- `src/voidbot/tools/base.py`
- `src/voidbot/tools/filesystem.py`
- `src/voidbot/tools/shell.py`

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
voidbot config sync
  -> built-in example config
  -> merge missing fields
  -> preserve user-defined fields
```

```text
voidbot data dump
  -> read SQLite
  -> print session and message data
```

## Why This Shape

- `nanobot` informs the lightweight loop and normalized message handling
- `openclaw` informs the gateway/runtime/provider separation
- SQLite plus session metadata keeps model switching and multi-channel context stable

