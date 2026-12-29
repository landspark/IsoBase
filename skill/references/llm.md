# IsoBase LLM Module (`isobase.llm`)

Provider-neutral LLM client layer. `OpenAIChat` and `AnthropicMessages` share the same public methods and return the same `LLMResponse`.

## Providers

```python
from isobase.llm import OpenAIChat, AnthropicMessages

client = OpenAIChat(
    api_key="sk-...",
    base_url=None,                 # optional compatible gateway
    default_model="gpt-5.4-mini",
    instructions="",               # system prompt
    messages=None,                 # initial conversation history
    tools=None,                    # ToolSet or list[FunctionTool]
    conversation_mode=True,        # preserve history across asks
    max_tool_rounds=5,
)
```

```python
client = AnthropicMessages(
    api_key="sk-ant-...",
    base_url=None,
    default_model="claude-opus-4-8",
    instructions="",               # sent as top-level system parameter
    messages=None,
    tools=None,
    conversation_mode=True,
    max_tool_rounds=5,
    max_tokens=4096,               # required by the Messages API
    thinking=None,                 # e.g. {"type": "adaptive"}
)
```

### Methods

| Method | Signature (key args) | Returns |
| --- | --- | --- |
| `ask` | `(prompt, images=None, stream=False, callbacks=None, **kwargs)` | `LLMResponse` or `Iterator[LLMResponse]` |
| `generate` | `(messages, model=None, **kwargs)` | `LLMResponse` |
| `generate_stream` | `(messages, model=None, **kwargs)` | `Iterator[LLMResponse]` |
| `latest_tool_call_result` | attribute | `dict[str, bool]` success map of last tool executions |

- `ask()` handles conversation history internally when `conversation_mode=True` and runs the bounded tool-calling loop automatically (`max_tool_rounds`), forcing a final plain-text summary if the limit is hit.
- `generate()` is the low-level single request; pass full `messages` list yourself.
- Streaming: iterate chunks; final chunk carries tool calls and usage.

```python
for chunk in client.ask("Count from 1 to 5.", stream=True):
    if chunk.content:
        print(chunk.content, end="", flush=True)
```

### Key Data Types (`isobase.llm.entities`)

- `LLMResponse`: `success: bool`, `status_code: int`, `content: str`, `role: str = "assistant"`, `usage: TokenUsage`, `tool_calls: list[ToolCall]`, `raw_response`, `reasoning_content: str`.
- `TokenUsage`: `input_tokens`, `output_tokens`, `total_tokens`.
- `ToolCall`: `id`, `name`, `arguments` (JSON string).
- `LLMMessage`: `role` in `system|user|assistant|tool`, `content` is `str` or `list[MessageContentBlock]`.
- `MessageContentBlock`: `type` in `text|image|tool_use|tool_result|raw`, with `text`, `source`, `tool_call`, `tool_call_id`, `name`, `is_error`, `raw`.
- `LLMMessageHistory`: `.messages`, `.append()`, `.copy()`, `.to_list()`, `.from_list()`.

## Tools

```python
from isobase.llm import FunctionTool, ToolSet
```

- `FunctionTool(mapped_callable, name=None, description=None, parameters_schema=None, tool_function_callable_kwargs=None)`:
  - Auto-generates `name`, first docstring line as `description`, and JSON schema from signature + type hints; parses Google/Sphinx-style `Args:` descriptions.
  - Variadic `*args` / `**kwargs` are ignored during schema generation.
  - Explicit `name` / `description` / `parameters_schema` override auto-generation.
  - `execute(arguments_json: str) -> Any`.
- `ToolSet(tools=None)`: holds a `.tools` list, `.add_tool(tool)` (appends a tool), and `.execute_tool_calls(tool_calls, callbacks=None) -> (results: list[Any], success_map: dict[str, bool])`. It has no schema-conversion methods and is not iterable (do not use `list(toolset)`). Construct with `ToolSet(tools=[tool])` or call `add_tool(tool)`.
- Pass tools as `tools=[tool]` or `tools=ToolSet(tools=[tool])` to the client constructor.

Tool callable convention: return value is passed back to the model; `tools/` is vendor-neutral and knows nothing about OpenAI/Anthropic formats.

### Web Search

```python
from isobase.llm.tools import SearchTool, TavilySearchProvider, BraveSearchProvider
from isobase.llm.tools.search import BaseSearchProvider

search = SearchTool()                                   # relies on provider-native search when supported
search = SearchTool(provider=TavilySearchProvider(api_key="tvly-..."))
search = SearchTool(provider=BraveSearchProvider(api_key="..."), force_external=True)
```

- `SearchTool` subclasses `FunctionTool`; args: `provider=None, mapped_callable=None, force_external=False, name="web_search", description="", parameters_schema=None, tool_function_callable_kwargs=None`.
- `force_external=True` requires `provider` or `mapped_callable`.
- Providers that support native search (OpenAI, Qwen, GLM) receive a native web-search tool; others fall back to local function calling.

### Knowledge Search Tool

```python
from isobase.llm.tools.knowledge import create_knowledge_search_tool

tool = create_knowledge_search_tool(
    service, knowledge_base_id, top_k=5,
    tool_name="search_knowledge_base",
    description=None,
)
toolset = ToolSet(tools=[tool])
```

Use distinct `tool_name` values when exposing multiple knowledge bases.

### Callbacks

```python
from isobase.llm.callbacks import BaseLLMCallback

class MyCallback(BaseLLMCallback):
    def on_tool_start(self, tool_name: str, arguments: dict) -> None: ...
    def on_tool_end(self, tool_name: str, result: object) -> None: ...
    def on_error(self, error: Exception) -> None: ...

client.ask("...", callbacks=[MyCallback()])
```

## Neutral Message History

```python
from isobase.llm import (
    LLMMessage, LLMMessageHistory, MessageContentBlock, ToolCall,
    OpenAIChat, AnthropicMessages,
)

history = LLMMessageHistory()
history.append(LLMMessage(role="user", content="Weather in Paris?"))
history.append(LLMMessage(role="assistant", content=[
    MessageContentBlock(type="tool_use",
        tool_call=ToolCall(id="c1", name="get_weather", arguments='{"city":"Paris"}')),
]))
saved = history.to_list()                        # JSON-compatible
reloaded = LLMMessageHistory.from_list(saved)

oai_msgs = [OpenAIChat.from_neutral_message(m) for m in reloaded.messages]
ant_msgs, system_prompt = AnthropicMessages.from_neutral_history(reloaded)
```

Also available: `to_neutral_message(native_message)` on each provider. `from_neutral_history` returns `(messages, system_prompt)` because Anthropic carries system separately.

## Multimodal & Thinking

```python
from PIL import Image
from isobase.llm.providers.base import BaseLLMClient

resp = client.ask("Describe this:", images=[Image.open("photo.jpg")])

# Manual messages:
messages = [{"role": "user", "content": BaseLLMClient.build_user_message_content("Describe this:", [img])}]
resp = client.generate(messages=messages)
```

```python
client = AnthropicMessages(api_key="sk-ant-...", thinking={"type": "adaptive"})
resp = client.ask("Solve 27 * 453 step by step.")
print(resp.reasoning_content, resp.content)
```

`build_user_message_content(prompt, images=None)` is a `BaseLLMClient` classmethod (also callable as `client.build_user_message_content(...)`), not a module-level function. It returns a string for text-only or a content list for multimodal.

## Image Helpers (`isobase.core.image_service`)

- `convert_image_to_data_url(image)` — OpenAI data URL.
- `convert_image_to_base64(image)` — returns `(media_type, base64_data)` for Anthropic.

## Not Implemented (do not promise)

MCP, async clients, structured outputs, prompt caching/batching, OpenAI Responses API, Gemini, automatic RAG orchestration.
