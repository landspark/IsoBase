# IsoBase Knowledge Base / RAG (`isobase.knowledge`)

Pipeline: chunk → embed → store → retrieve. Components are pluggable and provider-neutral.

## Quick Start

```python
from isobase.knowledge import KnowledgeBaseService
from isobase.knowledge.chunking import FixedSizeChunker
from isobase.knowledge.embeddings import OpenAIEmbeddingClient
from isobase.knowledge.stores import MemoryKnowledgeStore

service = KnowledgeBaseService(
    embedding_client=OpenAIEmbeddingClient(
        api_key="...",
        base_url="https://api.openai.com/v1",
        model="text-embedding-3-small",
        dimensions=None,             # explicit, else auto-detected from first response
    ),
    store=MemoryKnowledgeStore(),
    chunker=FixedSizeChunker(chunk_size=512, chunk_overlap=50),
    embed_batch_size=20,            # chunks per embedding API call (DashScope-safe default)
)

kb = service.create_knowledge_base(name="Product Docs", description="", metadata=None)
doc = service.index_text(kb.id, text, title="RAG Overview", source_uri="docs/rag.md", metadata=None)
results = service.retrieve(query="What is RAG?", knowledge_base_id=kb.id, top_k=3)
```

## `KnowledgeBaseService` API

| Method | Notes |
| --- | --- |
| `create_knowledge_base(name, description="", metadata=None)` | Snapshots `chunker.chunk_size` / `chunk_overlap` into the KB entity |
| `index_text(knowledge_base_id, text, title="", source_uri="", metadata=None)` | Chunks, embeds (batched), stores; returns `KnowledgeDocument` |
| `retrieve(query, knowledge_base_id, top_k=5, option=None)` | Returns `list[RetrievalResult]` |
| `retrieve_as_context(query, knowledge_base_id, top_k=5, separator="\n\n---\n\n", option=None)` | Formatted prompt-ready context string |
| `get_document(document_id)` | Raises `KeyError` if missing |
| `list_knowledge_bases()` / `list_documents(kb_id)` | Lifecycle listings |
| `delete_document(document_id)` / `delete_knowledge_base(kb_id)` | Cascade deletes; no undo |

**Note**: pass retrieval options with the singular keyword `option=RetrievalOption(...)` (both `retrieve` and `retrieve_as_context`).

## Entities (`isobase.knowledge.entities`)

- `RetrievalOption(top_k=5, candidate_k=None, metadata_filter={}, use_sparse=False, use_hybrid=False)`; method `effective_candidate_k()` returns `max(candidate_k, top_k)` or `top_k`.
- `KnowledgeBase`: `id`, `name`, `description`, `embedding_model_id`, `dimensions`, `chunk_size`, `chunk_overlap`, `metadata`, timestamps.
- `KnowledgeDocument`: `id`, `knowledge_base_id`, `title`, `source_uri`, `content`, `metadata`, `created_time`.
- `KnowledgeChunk`: chunk text + metadata + parent ids.
- `RetrievalResult`: `chunk`, `score`, `document`, `score_source`; `__str__` formats for context injection.

## Retrieval Modes

| Mode | Option | Notes |
| --- | --- | --- |
| Dense (default) | `use_sparse=False, use_hybrid=False` | Cosine similarity |
| Sparse | `use_sparse=True` | Pure-Python BM25; requires query text |
| Hybrid | `use_hybrid=True` | Dense + sparse → RRF fusion → optional rerank |

`score_source` is one of `"dense"`, `"sparse"`, `"fused"`, `"rerank"`.

Low-level components from `isobase.knowledge.retrieval`:
- `SparseRetriever(k1=1.5, b=0.75, stopwords=curated_stopwords(), tokenizer=None)`, `SparseRetrievalItem`, `curated_stopwords()`, `load_stopwords()`, `tokenize_text()`.
- `RankFusion(k=60)`, `FusedResult`.
- `DenseRetriever`, `cosine_similarity`.
- `RetrievalPipeline(store, reranker=None, sparse_retriever=None)` with `.search(kb_id, query_embedding, option, query_text=None)`.
- `BaseReranker`, `NoOpReranker`.

### Reranker

```python
from isobase.knowledge.retrieval import RetrievalPipeline
from isobase.knowledge.retrieval.providers import OpenAIReranker

reranker = OpenAIReranker(api_key="...", base_url="https://{workspace}.cn-beijing.maas.aliyuncs.com/compatible-api/v1", model="qwen3-rerank")
service._pipeline = RetrievalPipeline(service.store, reranker=reranker)
```

Reranker results carry `score_source="rerank"`.

## Chunkers (`isobase.knowledge.chunking`)

- `FixedSizeChunker(chunk_size=512, chunk_overlap=50)` — character-based, returns `list[ChunkSection]` with `metadata={"chunk_strategy": "fixed"}`.
- `MarkdownChunker(chunk_size=512, chunk_overlap=50)` — ATX heading-aware; never merges across heading boundaries; overlap applies within a section only; oversized sections are split with `FixedSizeChunker` and inherit `heading_path`; returns metadata like `{"chunk_strategy": "markdown", "heading_path": [...]}`.
- Base types: `BaseChunker.chunk(text, chunk_size=None, chunk_overlap=None) -> list[ChunkSection]`, `ChunkSection(content, metadata)`.

Chunking parameters come from the **KB entity** at index time (see Quick Context in SKILL.md).

## Embeddings (`isobase.knowledge.embeddings`)

- `BaseEmbeddingClient(model=None, dimensions=None, **kwargs)`: abstract methods `embed_texts(texts, **kwargs) -> list[list[float]]`, `embed_query(query, **kwargs) -> list[float]`, `fetch_dimensions() -> int`, and abstract property `dimensions`; `model` attribute is read by `create_knowledge_base()`.
- `OpenAIEmbeddingClient(api_key, base_url="https://api.openai.com/v1", model="text-embedding-3-small", dimensions=None, **kwargs)`: works with OpenAI, DashScope (`base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"`, `model="text-embedding-v4"`), AIMLAPI, Azure, any OpenAI-compatible endpoint. `fetch_dimensions()` can discover dimensions eagerly.

## Stores (`isobase.knowledge.stores`)

- `MemoryKnowledgeStore()` — zero setup, not persistent, not thread-safe.
- `SqlKnowledgeStore(sql_service=None)` — SQLAlchemy storage; if omitted, uses in-memory SQLite. Pass `SqlDbService(uri="sqlite:///knowledge.db")` for persistence.
- `MongoKnowledgeStore(mongo_service=None)` — uses the global `mongo_db` service when omitted.

Store contract highlights:
- Chunks and embeddings are stored separately (one chunk can carry multiple embedding variants).
- `source_uri` is provenance only; the store persists an indexing snapshot, not a live mirror of external files.
- Cascade deletes: document deletes its chunks/embeddings; KB deletes all documents.
- Errors: `ValueError` for duplicate KB id, chunk/embedding count mismatch, vector dimension mismatch; `KeyError` for missing KB/document.

## LLM Integration

```python
from isobase.llm.tools import ToolSet
from isobase.llm.tools.knowledge import create_knowledge_search_tool

toolset = ToolSet(tools=[create_knowledge_search_tool(service, kb.id, top_k=3)])
client = OpenAIChat(api_key="...", tools=toolset)   # or tools=[...]
resp = client.ask("What is RAG?")
```

Pass a list of tools or the `ToolSet` object directly to client constructors; use `ToolSet.add_tool(tool)` to append tools one by one.

Manual context injection alternative: `service.retrieve_as_context(...)`, then insert into the prompt.

## Common Failures

- `ModuleNotFoundError: openai` → install `openai`.
- Empty results → check documents indexed, non-empty query, correct kb id, embedding dimensions match.
- Sparse/hybrid empty → query text must be available (`KnowledgeBaseService` passes it automatically).
