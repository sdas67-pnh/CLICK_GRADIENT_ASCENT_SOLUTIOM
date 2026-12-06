# Models and tools used

| Stage | Model (exact ID) | Provider | Notes |
| --- | --- | --- | --- |
| reader, spec, solution, tests (main) | openai/gpt-6-luna | OpenAI API (direct) | $0.05 in / $0.25 out per 1M tokens. Verified live 2026-12-03; spec for click-option-max-count passed lint first try for $0.0014. |
| all (backup) | google/gemini-3.8-flash | Perplexity Orchestrator API | Used automatically if OpenAI is unavailable. Verified live 2026-12-01/02 (smoke, spec). |
| spec review (optional `--review`) | google/gemini-3.8-flash | Perplexity Orchestrator API | Different model family from the main writer, so blind spots differ. |
| ideator (candidates already generated) | perplexity/deepseek-v4.1-flash | Perplexity Orchestrator API | $0 listed; reasoning model, needs max_tokens 48000. |

Tried and not used:
- perplexity/deepseek-v4-pro-0813 as reviewer: spent all 48,000 output tokens thinking, empty reply ($0.19).
- openai/gpt-5.4-mini, openai/gpt-5.6-luna: work, passed lint; gpt-6-luna chosen as cheapest.

Any model can be overridden per stage with `FACTORY_MODEL_<STAGE>`; the backup with `FACTORY_FALLBACK_MODEL`.

Per stage (2026-12-04): reader (facts.md), spec writer, solution agent and blind test agent all run on
`openai/gpt-6-luna`; the spec reviewer (optional `--review`) on `google/gemini-3.8-flash`. Experiments: T24/T25
(one call vs reader->writer), T30 (blind vs non-blind tests, same model).

Used only for checking (2026-12-05, T31b, not part of the pipeline): independent solutions written from the spec
alone by `openai/gpt-6.1-terra` and `openai/gpt-6.2-sol` (OpenAI direct), `perplexity/deepseek-v4.1-flash` and
`perplexity/glm-5.3-flash` (Perplexity). `google/gemini-3.8-flash` was rate-limited (HTTP 429) on these large prompts.

## Tools used to build the project

Declared as the hackathon rules require (any coding agent or tool used must be listed).

| Tool | Used for |
| --- | --- |
| Claude Code | Coding agent: writing and reviewing pipeline code, scripts, tests and docs; Harbor task packaging |
| Codex (OpenAI) | Coding agent: pipeline code and reviews |
| Antigravity (Google) | Agentic coding IDE: development and code edits |
| CodeRabbit | AI code review of the pipeline code |
| Perplexity API (router) | Model routing for the backup and checking models (Perplexity Orchestrator API, see table above) |
| OpenAI Agents SDK | OpenAI tooling during development |
| GitHub Desktop | Git commits and publishing the repository |

Runtime and validation tools: Python, pytest, Docker, Harbor 0.25.0 (see `docs/technical.md`).
