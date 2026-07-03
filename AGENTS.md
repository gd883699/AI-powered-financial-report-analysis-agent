# Repository Guidelines

## Project Structure & Module Organization

This repository contains a FastAPI + LangGraph backend and a React + Vite frontend for financial report analysis. Backend source lives in `src/learning_agent/`: `api/` for HTTP/SSE endpoints, `agent/` for workflow logic, `knowledge/` for loading/indexing/retrieval, `tools/` for deterministic tools, and `reports/finance/` for domain models. Backend tests are in `tests/`, with fixtures in `tests/fixtures/`. Frontend code is in `frontend/src/`, with API clients in `api/`, chat state in `chat/`, UI components in `components/`, and assets in `assets/` or `public/`. Source documents for indexing belong in `knowledge_base/`; generated local data stays under `.data/`.

## Build, Test, and Development Commands

- `cp .env.docker.example .env`: create local Docker configuration, then add `DEEPSEEK_API_KEY`.
- `docker compose up -d api`: start the backend development container.
- `curl http://localhost:8000/health`: verify backend readiness.
- `curl -X POST http://localhost:8000/documents/index`: index files in `knowledge_base/`.
- `python -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"`: set up local Python.
- `.venv/bin/python -m pytest -q` or `docker compose run --rm api pytest -q`: run backend tests.
- `cd frontend && npm install && npm run dev -- --host 127.0.0.1`: run the frontend locally.
- `cd frontend && npm run lint && npm test && npm run build`: lint, test, and build the frontend.

## Coding Style & Naming Conventions

Use Python 3.11+, four-space indentation, type hints for public functions, and `snake_case` for modules, functions, variables, and tests. Keep FastAPI schemas in `api/schemas.py` and configuration in `config.py`. Frontend files use TypeScript, two-space indentation, single quotes, PascalCase React components, and camelCase hooks/utilities.

## Testing Guidelines

Backend tests use `pytest`; name files `test_*.py` and test functions `test_*`. Use lightweight fakes for LLMs, embeddings, and vector stores instead of real provider calls. Frontend tests use Vitest and Testing Library; name files `*.test.ts` or `*.test.tsx`. Include build/lint checks for UI work.

## Commit & Pull Request Guidelines

Recent history uses conventional prefixes such as `feat:`, `fix:`, `docs:`, `style:`, and `refactor:`. Keep commits focused and imperative, for example `fix: avoid routing prose to calculator`. Pull requests should describe the user-facing change, list verification commands, link related issues or plans when available, and include screenshots for visible frontend changes.

## Security & Configuration Tips

Never commit `.env`, API keys, model cache contents, or `.data/` indexes. Use the provided `.env.example` and `.env.docker.example` files for configuration shape only. Do not paste secrets into tests, docs, screenshots, logs, or chat transcripts.
