# VoidBot

VoidBot is a minimal Python agent runtime designed around three ideas:

- Borrow the lightweight execution loop and session persistence style from `nanobot`.
- Borrow the provider compatibility and gateway/runtime separation from `openclaw`.
- Keep the first version small: single session, CLI gateway, OpenAI-compatible model calls, tool loop.

## Architecture

```text
CLI Gateway
  -> AgentRuntime
    -> ContextBuilder
    -> SessionStore
    -> ToolRegistry
    -> ProviderRegistry
      -> OpenAI Compatible Provider
```

See [docs/architecture.md](/home/mcallzbl/File2/Workshop/Projects/VoidBot/docs/architecture.md) for the layer breakdown and message flow.

## Initial Capabilities

- Build runtime context from workspace metadata, system prompt, tool list, and session history
- Call an OpenAI-compatible chat completions endpoint
- Execute tools and feed tool results back into the model loop
- Run as a single-session CLI gateway
- Support provider presets for:
  - `openai_chatgpt`
  - `zhipu_coding_plan`
  - `custom_openai_compatible`

## Quick Start

1. Create a config file:

```json
{
  "provider": "zhipu_coding_plan",
  "api_key": "YOUR_API_KEY",
  "model": "glm-4.7",
  "workspace": ".",
  "max_iterations": 8
}
```

You can also start from [config.example.json](/home/mcallzbl/File2/Workshop/Projects/VoidBot/config.example.json).

2. Run one turn:

```bash
/home/mcallzbl/.local/bin/uv run voidbot chat --config /home/mcallzbl/File2/Workshop/Projects/VoidBot/config.example.json --message "Summarize this repository"
```

3. Run interactive mode:

```bash
/home/mcallzbl/.local/bin/uv run voidbot chat --config /path/to/config.json
```

## Config Fields

- `provider`: provider preset name
- `api_key`: provider API key
- `api_base`: optional override for the provider base URL
- `model`: optional override for the model ID
- `workspace`: workspace path used by tools and context
- `session_file`: optional JSONL transcript path
- `max_iterations`: max tool-call rounds in one turn
- `history_limit`: number of previous messages to include
- `system_prompt`: optional custom system prompt

## Notes

- The current gateway is CLI-only and single-session by design.
- The model layer is deliberately OpenAI-compatible first, so adding more gateways later is straightforward.
- The current built-in tools are `list_dir`, `read_file`, `write_file`, and `run_command`.
- Every inbound request gets `session_id`, `run_id`, and `message_id` before entering the runtime.
