# VoidBot Architecture

## Design Goals

- Keep the first version small and runnable.
- Separate gateway, runtime, and model adapter from the start.
- Normalize tool calling so more providers can be added later without rewriting the agent loop.

## Layers

### 1. Gateway

Files:

- `src/voidbot/gateway/cli.py`
- `src/voidbot/gateway/client.py`
- `src/voidbot/gateway/messages.py`
- `src/voidbot/gateway/server.py`
- `src/voidbot/channels/base.py`
- `src/voidbot/channels/manager.py`
- `src/voidbot/channels/feishu.py`
- `src/voidbot/channels/qq.py`

Responsibilities:

- Parse CLI input
- Normalize inbound text into `InboundMessageContext`
- Generate `session_id`, `run_id`, and `message_id`
- Either call the local runtime directly or send the request to a standalone gateway server
- Accept HTTP requests and forward them to the same runtime implementation
- Accept Feishu and QQ messages and route them through the same runtime
- Send the final agent reply back to the originating channel
- Manage the user-level `~/.voidbot` home, including config sync, config open/path helpers, data dump, and CLI history

### 2. Runtime

Files:

- `src/voidbot/agent.py`
- `src/voidbot/context.py`
- `src/voidbot/session.py`

Responsibilities:

- Load aligned history from SQLite
- Keep a separate logical session per `session_id`
- Store per-session metadata such as the selected provider id
- Build a stable system prompt and a volatile runtime block
- Execute the loop:
  - call model
  - inspect tool calls
  - execute tools
  - inject tool results
  - continue until final answer or iteration limit
- Intercept built-in commands like `/models` and `/use <id>`

### 3. Model Compatibility Layer

Files:

- `src/voidbot/providers/base.py`
- `src/voidbot/providers/manager.py`
- `src/voidbot/providers/registry.py`
- `src/voidbot/providers/compat.py`
- `src/voidbot/providers/openai_compatible.py`

Responsibilities:

- Resolve provider presets
- Resolve configured provider ids from the user config
- Normalize request payload shape
- Hide provider-specific API details behind one `chat()` method
- Keep compatibility rules out of the runtime loop

### 4. Tools

Files:

- `src/voidbot/tools/base.py`
- `src/voidbot/tools/filesystem.py`
- `src/voidbot/tools/shell.py`

Responsibilities:

- Provide OpenAI-style JSON schema definitions
- Execute real capabilities inside the workspace
- Return plain text results that can be injected back into the transcript

## Current Message Flow

```text
CLI input
  -> InboundMessageContext
  -> SessionStore(session metadata lookup)
  -> local AgentRuntime.run_turn()
  -> ContextBuilder.build_messages()
  -> ProviderManager.resolve(session provider)
  -> Provider.chat()
  -> LLMResponse
  -> ToolRegistry.execute() if tool calls exist
  -> tool result messages appended
  -> Provider.chat() again
  -> final assistant reply
  -> SQLite session persistence
```

```text
CLI input
  -> GatewayClient
  -> Gateway HTTP server
  -> GatewayApplication
  -> AgentRuntime.run_turn()
  -> final JSON response
```

```text
Feishu / QQ message
  -> ChannelManager
  -> InboundMessageContext(session_id=<channel>:<chat>)
  -> AgentRuntime.run_turn()
  -> channel.send_text()
```

```text
voidbot config sync
  -> built-in example config
  -> merge missing fields into ~/.voidbot/config.json
  -> preserve unknown/custom user fields
```

```text
voidbot data dump
  -> load configured SQLite database path
  -> read sessions table
  -> read messages table
  -> print JSON
```

## Why This Matches openclaw + nanobot

- From `nanobot`: the loop is kept simple and centered on normalized `LLMResponse`, tool schemas, and append-only history.
- From `openclaw`: gateway context is explicit, direct and gateway modes coexist, provider presets are registry-driven, and compatibility logic is separated from the loop.
- From both: channel ingress is outside the core runtime, so CLI, HTTP, Feishu, and QQ all converge on one `AgentRuntime`.
- The added provider catalog and SQLite session metadata keep model selection stable across turns and channels.

## Planned Next Extensions

- Streaming output adapter
- WebSocket gateway and event streaming in addition to the current HTTP gateway
- More providers and provider-specific compat patches
- Safer command execution policies and approval hooks
- Richer channel payloads such as attachments, cards, and structured replies
