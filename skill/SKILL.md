---
name: isobase
description: Work with IsoBase, a provider-neutral Python automation framework (source lives in this repository, imported relative to the repo root). Covers provider-neutral LLM clients (OpenAIChat, AnthropicMessages), FunctionTool/ToolSet with web and knowledge search, the knowledge-base/RAG pipeline, the JSON-driven workflow engine with pause/resume snapshots, SQL and MongoDB models, and core/locale/utils helpers. Use when writing code that imports isobase, when adding or modifying IsoBase modules, or when running IsoBase tests.
---

# IsoBase

IsoBase (Isomorphic Base) is a Python library (no `setup.py`; code is imported relative to the repo root). It has three pillars plus supporting modules:

| Pillar          | Package                                                               | Purpose                                                                                |
| --------------- | --------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| LLM layer       | `isobase.llm`                                                         | Provider-neutral chat clients, tools, streaming, tool calling, neutral message history |
| Knowledge base  | `isobase.knowledge`                                                   | Chunking, embeddings, stores (memory/SQL/Mongo), dense/sparse/hybrid retrieval, rerank |
| Workflow engine | `isobase.workflow`                                                    | JSON "order" files → execution trees with optional SQL status persistence, snapshot/resume |
| Supporting      | `isobase.core`, `isobase.database`, `isobase.locale`, `isobase.utils` | Logging, files, images; SQL/Mongo services; locale/phone helpers; JSON/Markdown fixers |

## Import Map

Only `core` and `locale` symbols are re-exported from top-level `isobase`:

```python
from isobase import LOGGER, file_system, LocaleManager, country, phone
```

Everything else must be imported from its subpackage:

```python
from isobase.llm import OpenAIChat, AnthropicMessages, FunctionTool, ToolSet
from isobase.llm.tools import SearchTool, TavilySearchProvider, BraveSearchProvider
from isobase.llm.tools.knowledge import create_knowledge_search_tool
from isobase.knowledge import KnowledgeBaseService, RetrievalOption
from isobase.knowledge.chunking import FixedSizeChunker, MarkdownChunker
from isobase.knowledge.embeddings import OpenAIEmbeddingClient, BaseEmbeddingClient
from isobase.knowledge.stores import MemoryKnowledgeStore, SqlKnowledgeStore, MongoKnowledgeStore
from isobase.knowledge.retrieval import RetrievalPipeline, SparseRetriever, RankFusion
from isobase.workflow import GeneralWorkUnit, WorkFlow, WorkUnit, UNIT_API_MAPPER, StatusCode
from isobase.database import SqlDbService, SqlDbModelMixin, configure_sql_db, sql_db
from isobase.database import MongoDbService, MongoDbModel, configure_mongo_db, mongo_db
from isobase.utils import JsonFixer, MarkdownFixer
```

## Core Design Rules

- **Provider neutrality**: `LLMResponse`, `ToolCall`, `LLMMessage`, `MessageContentBlock`, and `LLMMessageHistory` are neutral data types; providers translate to/from vendor wire formats. Never leak vendor JSON into business logic.
- **Data → Logic → Adapters** in `llm/`: `entities.py` (DTOs), `tools/` (engine), `providers/` (adapters).
- **Defaults stay simple, advanced features are opt-in**: memory store + dense retrieval first; SQL/Mongo stores, sparse/hybrid retrieval, reranking, thinking, search providers are opt-in.
- **Synchronous APIs everywhere** (no async clients yet).
- **`isobase.core` helpers are meant for reuse** (files, logging, images) instead of re-implementing them.
- **Knowledge base is the source of truth for chunking**: `create_knowledge_base()` snapshots the chunker's `chunk_size`/`chunk_overlap` into the KB entity; later `index_text()` uses the KB's values, not the chunker instance's defaults.

## Quick Recipes

### LLM client + tool calling

```python
from isobase.llm import OpenAIChat, FunctionTool

def get_weather(city: str) -> tuple[bool, str]:
    """Get the current weather for a city.

    Args:
        city: The name of the city.
    """
    return True, f"It is 22C and sunny in {city}."

client = OpenAIChat(api_key="sk-...", tools=[FunctionTool(get_weather)])
resp = client.ask("What's the weather in Paris?")   # runs the tool loop
print(resp.content)
```

### Knowledge base / RAG

```python
from isobase.knowledge import KnowledgeBaseService
from isobase.knowledge.chunking import FixedSizeChunker
from isobase.knowledge.embeddings import OpenAIEmbeddingClient
from isobase.knowledge.stores import MemoryKnowledgeStore

service = KnowledgeBaseService(
    embedding_client=OpenAIEmbeddingClient(api_key="...", model="text-embedding-3-small"),
    store=MemoryKnowledgeStore(),
    chunker=FixedSizeChunker(chunk_size=512, chunk_overlap=50),
)
kb = service.create_knowledge_base(name="Docs")
service.index_text(kb.id, "RAG stands for Retrieval-Augmented Generation.", title="Intro")
results = service.retrieve("What is RAG?", kb.id, top_k=3)
```

### Workflow

```python
from isobase.database import SqlDbService
from isobase.workflow import GeneralWorkUnit, UNIT_API_MAPPER

UNIT_API_MAPPER.update({"print": lambda value: print(value)})  # register custom APIs first

general = GeneralWorkUnit.from_json_filepath(
    json_filepath="order.json",
    working_directory="work",
    save_snapshot=True,
    sql_service=SqlDbService.sqlite("work/database.db", overwrite=True),
)
return_key, return_value = general.execute()
```

JSON order units are dicts `{"api": ..., "store_as": ..., "args": {...}}`; strings like ``"`var_name`"`` are resolved from workflow variables at runtime.

## API Notes & Pitfalls

- `GeneralWorkUnit` constructors all accept `sql_service`; pass `SqlDbService.sqlite(path, overwrite=...)` to persist execution status to a local SQLite file. Without `sql_service`, status is not persisted.
- `KnowledgeBaseService.retrieve(..., option=RetrievalOption(...))` uses the singular `option` keyword (same for `retrieve_as_context` and `RetrievalPipeline.search`).
- `ToolSet` has `add_tool(tool)`, holds `.tools`, and is not iterable (`list(toolset)` raises `TypeError`). Use `tools=[tool]`, `ToolSet(tools=[tool])`, or `ToolSet().add_tool(tool)`. It has no schema-conversion methods.
- `build_user_message_content` is a `BaseLLMClient` classmethod, not a module-level function; import `BaseLLMClient` from `isobase.llm.providers.base` (or call `client.build_user_message_content`).
- `SqlDbService` takes `uri=` (or use `SqlDbService.sqlite(filepath, overwrite=False)`), not `connection_url=`.
- Mongo global config is `configure_mongo_db(...)`; reloading a snapshot uses `reload_json_filepath(path)` / `reload_json_string(...)` / `reload_json_file_object(...)`; the transaction wrapper is `execute_transaction(...)`.

## Reference Files

- [references/llm.md](references/llm.md) — clients, streaming, tools, search, callbacks, neutral history, thinking, multimodal
- [references/knowledge.md](references/knowledge.md) — service API, retrieval modes, chunkers, stores, embeddings, rerankers
- [references/workflow.md](references/workflow.md) — order JSON format, custom APIs, control units, snapshots/reload, status codes
- [references/database.md](references/database.md) — SQL and Mongo services, model operations, transactions
- [references/core-locale-utils.md](references/core-locale-utils.md) — logging, file system, images, locale/phone, JSON/Markdown fixers
- [references/development.md](references/development.md) — tests, env, code conventions, branches, packaging
