# Personal Learning Knowledge Agent Design

## Goal

Build a Python-based personal learning knowledge-base Agent that helps a learner ask questions about their Markdown notes, generate study plans, and understand the core Agent development flow through a clear FastAPI + LangChain + LangGraph + RAG + Milvus Lite architecture.

## Audience And Learning Outcome

The project is for a Python developer with basic programming experience who wants to learn Agent development by reading and running a real project. The codebase should make each Agent concept visible:

- FastAPI exposes the Agent as an application service.
- Server-Sent Events stream Agent output to clients.
- LangChain provides document loading, text splitting, embeddings, retrievers, prompts, and tool wrappers.
- LangGraph defines the Agent workflow as explicit state transitions.
- Milvus Lite stores and searches note embeddings.
- RAG grounds answers in local learning notes.
- Tool calling gives the Agent controlled actions.
- Prompt engineering keeps behavior, answer format, and citation rules maintainable.
- pytest covers deterministic business logic without depending on live model responses for every test.

## Scope

The first implementation should produce a working backend service and command-line friendly API. It should not include a frontend UI in the first version.

Included in version 1:

- Load Markdown notes from `knowledge_base/`.
- Split documents into chunks.
- Generate embeddings and store them in Milvus Lite.
- Expose document indexing through FastAPI.
- Expose streaming chat through FastAPI SSE.
- Use LangGraph to orchestrate a single learning Agent workflow.
- Provide tools for knowledge retrieval, study-plan generation, and simple calculation.
- Return answers with concise source citations when knowledge-base context is used.
- Include focused tests for configuration, document loading, chunking, tool behavior, and graph routing helpers.

Deferred to later versions:

- Multi-Agent collaboration.
- MCP server integration.
- Web UI.
- Authentication and user accounts.
- Production monitoring, tracing dashboards, and distributed deployment.
- Full Docker Milvus cluster. Version 1 uses Milvus Lite to keep setup approachable.

## Recommended Architecture

The system should be organized as a backend application with explicit boundaries:

1. API layer receives HTTP requests and streams responses.
2. Knowledge layer loads Markdown files, chunks text, embeds chunks, and stores them in Milvus Lite.
3. Tool layer exposes deterministic capabilities the Agent may call.
4. Agent layer defines prompts, graph state, routing decisions, and graph nodes.
5. Configuration layer centralizes environment variables and runtime defaults.

The first version should use a single LangGraph workflow instead of multiple agents. That keeps the project understandable while still teaching the most important Agent idea: stateful orchestration around an LLM and tools.

## Main Workflow

The chat workflow should follow this flow:

1. User sends a question to `/chat/stream`.
2. API layer creates an initial graph state containing the user message and empty context.
3. LangGraph routes the message through a planning or classification node.
4. If the question needs local notes, the graph invokes the knowledge retrieval tool.
5. If the question asks for a study schedule, the graph invokes the study-plan tool.
6. If the question needs arithmetic, the graph invokes the calculator tool.
7. The answer node builds a prompt from the user question, retrieved context, tool results, and behavior instructions.
8. The model response is streamed back through SSE.
9. The final event includes metadata such as source filenames and tool names used.

## API Design

Version 1 should expose these endpoints:

- `GET /health`
  - Returns service status and basic configuration readiness.

- `POST /documents/index`
  - Re-indexes Markdown files from `knowledge_base/`.
  - Returns indexed file count and chunk count.

- `POST /chat/stream`
  - Accepts a user message and optional session ID.
  - Returns `text/event-stream`.
  - Streams answer deltas and a final metadata event.

Example chat request shape:

```json
{
  "message": "根据我的 Python 笔记，帮我规划一周的 LangGraph 学习路线",
  "session_id": "local-demo"
}
```

## Data Model

The project should define small Pydantic models:

- `ChatRequest`
  - `message: str`
  - `session_id: str | None`

- `SourceReference`
  - `path: str`
  - `title: str | None`
  - `chunk_id: str`

- `IndexResult`
  - `files_indexed: int`
  - `chunks_indexed: int`

- `AgentResponseMetadata`
  - `sources: list[SourceReference]`
  - `tools_used: list[str]`

## Knowledge Base And RAG

Markdown files live in `knowledge_base/`. The indexing pipeline should:

1. Discover `.md` files recursively.
2. Load file content with metadata containing the source path.
3. Split content into moderately sized chunks.
4. Generate embeddings through the configured embedding model.
5. Store chunks and metadata in Milvus Lite.

The retrieval tool should accept a natural-language query and return the top relevant chunks with source metadata. The answer prompt should tell the Agent to cite filenames when it uses retrieved content.

## Tools

Version 1 tools:

- `search_learning_notes(query: str) -> list[RetrievedChunk]`
  - Retrieves relevant Markdown chunks from Milvus Lite.

- `create_study_plan(goal: str, days: int = 7) -> StudyPlan`
  - Produces a structured study plan from a goal, optionally using retrieved context.

- `calculate(expression: str) -> str`
  - Evaluates simple arithmetic expressions using a safe parser, not unrestricted `eval`.

These tools should be ordinary Python functions first, then wrapped for LangChain or LangGraph usage. That makes them easy to test and understand.

## Prompt Design

The system prompt should define the Agent as a personal learning coach. It should require:

- Explain concepts in plain language.
- Prefer answers grounded in the user's notes when relevant.
- Say when the knowledge base has no supporting material.
- Provide short study steps rather than broad advice.
- Include source references when retrieved notes are used.
- Avoid pretending that uncited claims came from the user's notes.

Prompt templates should live in their own module so the learning material is easy to inspect.

## Error Handling

The service should handle expected failures clearly:

- Missing API key returns a configuration error during startup or health checks.
- Empty `knowledge_base/` returns a successful index result with zero files and a clear message.
- Empty or whitespace chat messages return HTTP 422 validation errors.
- Retrieval errors are converted into a tool error result that the Agent can explain.
- Streaming errors emit a final SSE error event before closing the stream when possible.

## Testing Strategy

Tests should prioritize deterministic behavior:

- Configuration loading.
- Markdown file discovery.
- Chunk metadata preservation.
- Calculator safety.
- Study-plan data shape.
- Graph routing helper decisions.
- API validation for empty messages.

Model-dependent integration tests should be optional and skipped unless an API key is present. This keeps local test runs fast and reliable.

## Project Structure

Expected structure:

```text
agent_learn/
  pyproject.toml
  README.md
  .env.example
  knowledge_base/
    README.md
  src/
    learning_agent/
      __init__.py
      config.py
      api/
        __init__.py
        app.py
        schemas.py
        sse.py
      agent/
        __init__.py
        graph.py
        prompts.py
        state.py
      knowledge/
        __init__.py
        indexer.py
        retriever.py
        documents.py
      tools/
        __init__.py
        calculator.py
        learning_notes.py
        study_plan.py
      llm/
        __init__.py
        factory.py
  tests/
    test_config.py
    test_documents.py
    test_calculator.py
    test_study_plan.py
    test_api_validation.py
```

## Technology Choices

- Python 3.11 or newer for modern typing and ecosystem compatibility.
- FastAPI for a small, readable service layer.
- Uvicorn for local development.
- LangChain for common LLM application primitives.
- LangGraph for explicit Agent workflow orchestration.
- Milvus Lite for local vector storage without Docker in version 1.
- OpenAI models for chat and embeddings.
- Pydantic for request, response, and internal structured data.
- pytest for tests.
- python-dotenv for local environment loading.

## Success Criteria

The version 1 project is successful when:

- A learner can add Markdown notes to `knowledge_base/`.
- Running the indexing endpoint stores note chunks in Milvus Lite.
- Asking a question through `/chat/stream` streams an answer.
- The Agent can cite note sources when it uses RAG.
- The code demonstrates LangGraph state and node transitions clearly.
- The README explains setup, indexing, chatting, and the learning path through the code.
- The deterministic test suite passes locally without requiring live model calls.

