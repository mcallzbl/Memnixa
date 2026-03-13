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
- Manage the user-level `~/.voidbot` home, including config sync and CLI history

### 2. Runtime

Files:

- `src/voidbot/agent.py`
- `src/voidbot/context.py`
- `src/voidbot/session.py`

Responsibilities:

- Load aligned history from JSONL
- Keep a separate transcript file per `session_id`
- Build a stable system prompt and a volatile runtime block
- Execute the loop:
  - call model
  - inspect tool calls
  - execute tools
  - inject tool results
  - continue until final answer or iteration limit

### 3. Model Compatibility Layer

Files:

- `src/voidbot/providers/base.py`
- `src/voidbot/providers/registry.py`
- `src/voidbot/providers/compat.py`
- `src/voidbot/providers/openai_compatible.py`

Responsibilities:

- Resolve provider presets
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
  -> local AgentRuntime.run_turn()
  -> ContextBuilder.build_messages()
  -> Provider.chat()
  -> LLMResponse
  -> ToolRegistry.execute() if tool calls exist
  -> tool result messages appended
  -> Provider.chat() again
  -> final assistant reply
  -> JSONL session persistence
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

## Why This Matches openclaw + nanobot

- From `nanobot`: the loop is kept simple and centered on normalized `LLMResponse`, tool schemas, and append-only history.
- From `openclaw`: gateway context is explicit, direct and gateway modes coexist, provider presets are registry-driven, and compatibility logic is separated from the loop.
- From both: channel ingress is outside the core runtime, so CLI, HTTP, Feishu, and QQ all converge on one `AgentRuntime`.

## Planned Next Extensions

- Streaming output adapter
- WebSocket gateway and event streaming in addition to the current HTTP gateway
- More providers and provider-specific compat patches
- Safer command execution policies and approval hooks
- Richer channel payloads such as attachments, cards, and structured replies
