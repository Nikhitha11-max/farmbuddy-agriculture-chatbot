# FarmBuddy V1 architecture

## Request lifecycle

1. The user selects English, Telugu, or Hindi for replies and enters an agricultural question in the React composer.
2. React retains messages in state, prevents duplicate sends, and submits the current question plus up to 10 previous messages to `POST /api/chat` using Fetch.
3. FastAPI/Pydantic validate question size, roles, order, history count, and total history size. A safe 422 response rejects malformed input.
4. A backend-only system prompt is prepended to history and the new question. The lifespan-scoped `OllamaService` uses a shared `httpx.AsyncClient` to POST to local Ollama `/api/chat` with `stream: false` and temperature 0.3.
5. Ollama runs the configured local model, `qwen2.5:1.5b` by default. No API key or paid inference provider is used.
6. The service validates the JSON, assistant role, completed response, and non-empty bounded text. FastAPI returns `{ "response": "..." }` or a safe error code/message.
7. React adds the assistant response, scrolls only the conversation region, clears loading state, and announces the new text. On error, the previous completed conversation and question draft are restored.

## Ownership and boundaries

- `frontend/src/components`: header/logo, welcome/chat window, message bubbles, input, loading state.
- `frontend/src/App.tsx`: session state, cancellation, duplicate guard, request deadline, and reset behavior.
- `frontend/src/services/chatApi.ts`: same-origin Fetch requests and allowlisted error messages.
- `frontend/src/types/chat.ts`: shared frontend limits and history trimming in complete pairs.
- `backend/app/core/config.py`: validated local origin, model, timeout, and CORS configuration.
- `backend/app/schemas/chat.py`: strict question/history contract.
- `backend/app/services/ollama_service.py`: HTTP pooling, prompt, generation, response parsing, deadlines, and status probing.
- `backend/app/api/chat.py`: thin HTTP routes with safe failure responses.
- `backend/app/main.py`: application lifecycle, HTTP client cleanup, CORS, and validation handler.

The logo is a static original PNG in `frontend/public`; it is not sent to the model. Lucide remains available for interface icons. No database, authentication, file upload, or background inference worker is introduced.

## Context and resource bounds

The current question is separate from the completed history. Up to five user/assistant exchanges are sent, with a combined history cap of 24,000 characters. Each history item is capped at 12,000 characters and the new question at 4,000. The UI trims the oldest complete pairs. The backend independently validates these limits. Token counts vary with text, so character bounds do not guarantee that all context fits the model.

Generation requests specify a 2,048-token context and 512-token output cap to limit laptop resource use. Default total backend deadline: 180 seconds, including the local request. HTTP connection timeout: at most five seconds. Browser transport watchdog: 615 seconds, beyond the maximum configurable backend deadline of 600 seconds. Stale VITE_CHAT_TIMEOUT_MS values are ignored. Requests specify keep_alive=30m and temperature=0.3. Status checks have a separate five-second deadline. Model initialization may consume much of a first request's deadline.

Clear Chat aborts Fetch and invalidates the controller identity. Any old success, failure, or finalizer is ignored after a reset or newer request. This protects the current conversation without claiming that the local runtime stops work immediately.

## Status and failure semantics

`/api/health` verifies FastAPI only. `/api/ai/status` calls Ollama `/api/tags` and checks the configured model by name (including implicit `:latest`). `available` means a successful, valid model-list response; `model_available` reflects whether that model appears. A missing or malformed response produces false availability instead of guessed success. The endpoint exposes the model name by design, never the internal base URL or timeout.

Chat maps a 404 from Ollama to `model_not_found` (503), connection/other upstream availability failures to `ai_unavailable` (503), timeouts to `ai_timeout` (504), and malformed/empty responses to `invalid_ai_response` (502). Validation failures are 422. The UI renders only its known error strings, not raw response details.

Logs include completion duration, safe error codes, upstream status codes, or exception class names. They omit full questions, answers, stack traces, and provider payloads.

## HCI and safety

Visible loading feedback, live response announcements, actionable recovery, retained drafts, keyboard controls, accessible branding, and Clear Chat support user control and reduce confusion. Mobile CSS keeps the same components and control order. The static Local AI label describes the provider; it is not an online-status claim.

The model is instructed to respond in the selected language, stay relevant to agriculture, ask clarifying questions, acknowledge uncertainty, avoid invented live data or references, and avoid unsupported diagnoses and chemical dosages. These are behavioral instructions, not an accuracy guarantee. Local model output can be incorrect or incomplete and does not replace professional agricultural advice.

## Verification strategy

Backend HTTPX MockTransport tests exercise the real service parsing and request-building code without contacting a model. Frontend tests exercise Fetch, UI state, keyboard input, context, limits, cancellation, timeout, logo, and error mapping. Browser checks validate responsive presentation and the real unavailable-service path. Real-model quality, context retention, and latency require Ollama and downloaded weights; use the integration procedure in the README and record observed results.

## Scope policy

The system prompt classifies intent conversationally: agricultural help, contextual
follow-up, greeting/capability question, unclear intent, or unrelated request. It asks
for clarification when context is insufficient and redirects clearly unrelated topics
without answering them. A new unrelated topic is not made agricultural just because
previous messages discussed farming. Farming-related tools and technology are allowed.

There is no keyword rejection layer or additional model/provider call. Schema validation remains unchanged. If the model emits the complete standard
redirect and then continues with unrelated advice, a narrow response guard returns
only that redirect. Other answers pass through without keyword filtering. The prompt emphasizes concise answers,
uncertainty, and avoiding fixed watering/fertilizer schedules without relevant details.
Unit tests verify policy and history delivery; opt-in live tests exercise local model
behavior, with human review needed beyond their broad content assertions.

## Response-language and rendering update

The browser sends an optional validated `language` code (`en`, `te`, or `hi`) with
chat requests. English remains the backward-compatible default. The backend uses
only those known values to build system instructions and chooses a corresponding
scope redirect. Previous messages keep their original text; the selected language
applies to the next answer. The UI tags each assistant message with its generation
language for assistive technology and excludes that display metadata from history
sent back to the API.

React Markdown renders assistant formatting without raw HTML or remote images.
The user message path remains plain text. New messages scroll the conversation
region when near its bottom, preserving the reader's position when they scroll up.
No streaming or backend architecture changes were introduced.

Capped generations use a complete localized fallback over HTTP 200, unless they contain a known complete scope redirect. Visible cutoff detection does not establish semantic completeness; arbitrary capped agricultural instructions are withheld even when ending in punctuation. This path makes no additional model requests.
