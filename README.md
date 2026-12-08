# FarmBuddy – AI-Powered Agricultural Chatbot

**Your Friendly AI Farming Assistant**

FarmBuddy is an agricultural chatbot with English, Telugu, and Hindi response selection for the **University of the Cumberlands Artificial Intelligence for Human-Computer Interaction (AI-HCI) group project**. It runs React, FastAPI, and a local Ollama model without paid AI API keys, accounts, or a database.

## Problem statement and objectives

Farmers need understandable explanations of cultivation, irrigation, soil, nutrients, pests, and plant health. FarmBuddy explores whether a simple conversational interface can make these topics easier to discuss. The objectives are practical guidance in the selected response language, follow-up conversation, clear system feedback, error recovery, and keyboard-accessible interaction suitable for usability testing. The prototype is educational, not a validated agronomic decision system.

## Features and technology

- React + TypeScript + Vite, Tailwind CSS, Lucide React, and Fetch.
- Python 3.11+, FastAPI, Uvicorn, Pydantic, python-dotenv, and asynchronous HTTPX.
- Ollama with `qwen2.5:1.5b` by default; `llama3.2:3b` is an optional alternative.
- Responsive chat, supplied FarmBuddy logo, welcome message, suggested questions, and distinct user/assistant messages.
- Enter to send, Shift+Enter for a newline, loading feedback, readable paragraphs/numbered lists, and safe errors.
- Browser-session conversation state, bounded history, timeout recovery, duplicate prevention, and Clear Chat with stale-response protection.
- Pytest and Vitest/React Testing Library tests with mocked AI requests.

No login, database, voice, image uploads, live weather, market prices, payments, or administration are included in V1.

## Architecture

```text
React browser interface
  -> POST /api/chat { message, history }
  -> Vite development proxy -> FastAPI request validation
  -> OllamaService -> HTTPX -> local Ollama /api/chat
  -> Qwen2.5 response -> FastAPI { response } -> React
```

The backend owns the system prompt and a pooled HTTP client. It stores no conversations. The browser sends at most five completed exchanges with each question. See [architecture and HCI details](docs/architecture.md).

## Why Ollama and Qwen2.5 1.5B?

Ollama exposes a local HTTP API and lets the project run inference without a paid service or API key. Once dependencies and weights are downloaded, inference can run without an internet connection. The app defaults to a loopback-only Ollama address and does not follow redirects or use environment HTTP proxies.

Qwen2.5 1.5B is a small instruction-capable model selected to make laptop testing more practical than larger models. The default Ollama artifact is approximately **986 MB**, with additional memory needed during execution. This is a size-based choice, not a claim that its agricultural accuracy has been validated. See the [official model page](https://ollama.com/library/qwen2.5:1.5b).

As a practical starting point, use a modern 64-bit Windows laptop with 8 GB or more RAM and several GB of free disk space; 16 GB offers more headroom. These are project planning guidelines, not measured minimum requirements. GPU acceleration can help but actual latency depends on hardware, prompt length, and whether the model is already loaded. The first response may be slower. The optional 3B model needs more resources.

## Prerequisites

- Python 3.11+ and Node.js 22.12+ with npm.
- [Ollama for Windows](https://ollama.com/download/windows), installed using its official installer.
- Git and two PowerShell terminals for the frontend/backend; a third only if Ollama needs to run in the foreground.
- Internet access for initial package/model downloads. No paid AI key or token is required.

## Ollama setup (Windows PowerShell)

```powershell
ollama --version
ollama pull qwen2.5:1.5b
ollama list
ollama run qwen2.5:1.5b
```

At the model prompt, ask `How do I grow tomatoes in my home garden?`; enter `/bye` to exit the interactive session.

Ollama normally starts its API automatically. Check it first:

```powershell
Invoke-RestMethod http://127.0.0.1:11434/api/tags
```

Only if that service is not running, open another terminal and run:

```powershell
ollama serve
```

Do not start a second server when the endpoint is already responding.

## Backend setup

From the repository root:

```powershell
cd C:\Users\thumm\OneDrive\Documents\ChatGPT\FarmBuddy
python -m venv backend/.venv
./backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt
if (-not (Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
cd backend
./.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --reload-dir app
```

For runtime-only dependencies, use `backend/requirements.txt`. Calling the virtual environment's Python directly avoids PowerShell activation-policy issues. If `.venv` already exists, reuse it. Existing `.env` files must be updated to the following configuration; the previous external-provider settings are no longer used.

```dotenv
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen2.5:1.5b
OLLAMA_TIMEOUT_SECONDS=180
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

The defaults work without an `.env` file. Timeout must be a finite number greater than zero and no more than 600 seconds. The base URL must be a local HTTP(S) origin using `localhost`, `127.0.0.1`, or `::1`, without credentials, paths, or query parameters. Invalid configuration fails at startup with a server-side validation error. No internal URLs or exceptions are returned to users.

To change models:

```powershell
ollama pull llama3.2:3b
```

Set `OLLAMA_MODEL=llama3.2:3b` in `backend/.env`, then restart FastAPI. Review the alternative model's license first.

## Frontend setup

In a separate PowerShell terminal:

```powershell
cd C:\Users\thumm\OneDrive\Documents\ChatGPT\FarmBuddy\frontend
npm install
npm run dev
```

Open [FarmBuddy](http://localhost:5173). Vite proxies `/api` to FastAPI. Other local URLs:

- [Backend health](http://localhost:8000/api/health)
- [AI status](http://localhost:8000/api/ai/status)
- [Swagger UI](http://localhost:8000/docs)
- [Ollama API](http://localhost:11434)

The backend owns the inference deadline (180 seconds by default, maximum 600). The browser's 615-second transport watchdog leaves room for every supported backend deadline and its friendly error response. `VITE_CHAT_TIMEOUT_MS` is no longer used, so stale frontend environment values cannot abort inference early. A completely unreachable or stalled backend can take up to 615 seconds to trigger this last-resort watchdog. Configure any deployment proxy timeout above the backend deadline plus a network margin.

## API contract

| Endpoint | Result |
| --- | --- |
| `GET /api/health` | `{"status":"ok","service":"farmbuddy-api"}`; independent of Ollama |
| `GET /api/ai/status` | Provider, configured model name, service availability, and model availability; checks `/api/tags` with a five-second deadline |
| `POST /api/chat` | Validates input, calls local Ollama, and returns `{"response":"..."}` |

```json
{
  "message": "How often should I water them?",
  "history": [
    { "role": "user", "content": "I am growing tomatoes." },
    { "role": "assistant", "content": "What would you like to know about your tomatoes?" }
  ]
}
```

Questions allow 1–4,000 characters after trimming. History is limited to 10 messages, 12,000 characters per message, and 24,000 characters total. Only completed alternating `user`/`assistant` pairs are accepted. The current question is sent separately, never duplicated. System roles and unknown fields are rejected.

AI status returns HTTP 200 with accurate booleans even when Ollama is unavailable. For example:

```json
{"provider":"ollama","available":false,"model":"qwen2.5:1.5b","model_available":false}
```

Chat errors have a safe `detail` and stable `code`: 422 `invalid_request`, 503 `ai_unavailable` or `model_not_found`, 504 `ai_timeout`, and 502 `invalid_ai_response`. The frontend maps codes to approved messages instead of rendering arbitrary upstream text.

## Tests and build

From the repository root:

```powershell
Push-Location backend
./.venv/Scripts/python.exe -m pytest -q
Pop-Location
Push-Location frontend
npm test
npm run build
Pop-Location
```

Backend tests use HTTPX MockTransport, so they require neither an installed model nor an Ollama process. The production bundle is `frontend/dist`. Production hosting must route `/api` to FastAPI; the Vite development proxy is not included in the static build. This project has not been publicly deployed.

## Real-model integration and usability checks

1. Verify `ollama list` contains `qwen2.5:1.5b`, then check `/api/ai/status` reports both booleans as true.
2. Ask an English crop question, then a follow-up such as “How often should I water them?” Check that crop context is retained.
3. Ask several consecutive questions, including one requesting numbered steps and a longer explanation. Inspect accuracy, English-only behavior, readability, and response completion.
4. Clear Chat during a request. Confirm the welcome returns and the old answer never appears. Ask a fresh question and verify that previous context is gone.
5. Stop Ollama only when it is not being used by another task. Verify the actionable unavailable-service error and retained draft; restart and retry. Select a nonexistent model temporarily to check the separate missing-model error.
6. Check keyboard-only use, mobile widths, visible focus, and the disclaimer with prospective users.

To measure actual local latency from the API:

```powershell
$payload = @{ message = 'How do I grow tomatoes?'; history = @() } | ConvertTo-Json
$timer = [Diagnostics.Stopwatch]::StartNew()
$answer = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/chat -ContentType 'application/json' -Body $payload -TimeoutSec 195
$timer.Stop()
$answer.response
$timer.Elapsed.TotalSeconds
```

Record the model, hardware, prompt, cold/warm state, measured seconds, and any quality concerns. No real-model latency or agricultural quality results are claimed until this test is run.

## Screenshots

The header uses the user-supplied [FarmBuddy logo](frontend/public/farmbuddy-logo.png) without modifying its artwork. These screenshots were captured from the running application:

- [Desktop welcome screen](docs/screenshots/desktop.png)
- [Mobile welcome screen](docs/screenshots/mobile.png)

Capture a successful local answer after installing Ollama as part of usability testing. Include no private conversations in shared screenshots.

## HCI considerations

- **System status:** loading text, live response announcements, and clear timeout/service/model messages.
- **Consistency:** stable header, message styles, and predictable keyboard behavior.
- **Error prevention:** disabled empty/busy submission and a synchronous duplicate-request guard.
- **User control:** editable questions, retained drafts after errors, follow-ups, and Clear Chat.
- **Accessibility:** semantic regions, image alternative text, labels, keyboard focus, reduced-motion support, and responsive layout.
- **Cognitive load:** one composer, a small set of suggestions, and concise structured guidance.

## Limitations and future work

The local model may give inaccurate or incomplete agricultural information. It is not a replacement for professional agricultural advice. The system prompt requests the selected response language, uncertainty, and cautious treatment guidance, but cannot guarantee model compliance. There is no live data, retrieval, disease-image analysis, or verified scientific knowledge base. Longer conversations are trimmed and may exceed the model's useful context; generation is capped at 1,200 tokens and an 8,192-token context window.

Messages remain in React memory until refresh/clear, but are sent to the configured local Ollama process for inference. The backend does not persist or log complete conversations. Browser cancellation prevents stale display; it does not guarantee that already-started model computation stops immediately. The Local AI label identifies the provider, not a live health indicator.

Public deployment would require rate limiting, request-size limits, abuse prevention, HTTPS, and a deployment/privacy review. Future versions may explore additional languages, voice, image assistance, or verified weather/market data; these are outside V1.

## Credits and licensing

- Logo: supplied by the project user; ownership and redistribution permission remain with its rights holder.
- Qwen2.5 1.5B: Alibaba/Qwen, [Apache 2.0 license and official model information](https://ollama.com/library/qwen2.5:1.5b).
- Optional Llama 3.2 3B: Meta, [Llama 3.2 Community License and Acceptable Use Policy](https://ollama.com/library/llama3.2:3b); not Apache/MIT.
- Ollama: [official runtime and MIT license](https://github.com/ollama/ollama); [chat API](https://docs.ollama.com/api/chat) and [model-list API](https://docs.ollama.com/api/tags).
- Frontend: [React](https://github.com/facebook/react), [Vite](https://github.com/vitejs/vite), [Tailwind CSS](https://github.com/tailwindlabs/tailwindcss), [Vitest](https://github.com/vitest-dev/vitest), and [Testing Library](https://github.com/testing-library/react-testing-library) (MIT); [TypeScript](https://github.com/microsoft/TypeScript) (Apache 2.0); [Lucide](https://github.com/lucide-icons/lucide) (ISC).
- Backend: [FastAPI](https://github.com/fastapi/fastapi), [Pydantic](https://github.com/pydantic/pydantic), [python-dotenv](https://github.com/theskumar/python-dotenv), and [Pytest](https://github.com/pytest-dev/pytest) (MIT); [Uvicorn](https://github.com/encode/uvicorn) and [HTTPX](https://github.com/encode/httpx) (BSD-3-Clause).
- Application implementation: preserves the FarmBuddy V1 components created in this repository. No external application template or model weights are bundled. Dependency license files remain authoritative for their specific versions.

## Git and pull requests

Work is on `feature/ollama-local-ai`. `.env`, virtual environments, `node_modules`, build artifacts, and model weights are ignored. No remote push or pull request has been performed.

After reviewing and explicitly deciding to publish the branch:

```powershell
git remote -v
# Only if no origin exists, replace OWNER/REPOSITORY with your repository:
# git remote add origin https://github.com/OWNER/REPOSITORY.git
git push -u origin feature/ollama-local-ai
```

On GitHub, choose **Compare & pull request**, select your intended base branch, describe the local Ollama migration and logo change, and include the test results. This repository initially had no commits; create an appropriate base branch before opening a PR if the remote is also empty. Do not force-push.

## Verified implementation results — November 20, 2026

- **Backend:** 47 tests passed using mocked Ollama HTTP calls.
- **Frontend:** 14 tests passed.
- **Build:** TypeScript check and Vite production build passed.
- **Live application plumbing:** FastAPI and Vite started; health returned 200 through the frontend proxy. AI status accurately returned `available: false` and `model_available: false`.
- **Browser:** checked desktop (1280 × 1000) and mobile (390 × 844) layouts, supplied logo, loading feedback, real unavailable-service message, retained question, and Clear Chat.
- **Original artwork:** SHA-256 comparison confirmed the copied logo is byte-for-byte identical to the attachment.
- **Unverified:** Ollama is not installed or reachable in this environment, so actual Qwen answers, follow-up quality, and inference latency were not measured. Follow the real-model checklist above.
- **Test environment:** Node 22.18.0 and Python 3.13.6 on Windows. Starlette's current TestClient emitted one non-failing httpx deprecation warning. Restricted agent sandboxes may need local-socket permission for Python's async event loop even with mocked requests.

## Farming scope and conversation behavior

The backend system prompt is the primary scope control. FarmBuddy answers farming
questions, welcomes greetings and questions about its capabilities, and uses recent
history to interpret follow-ups and requests to simplify an explanation. For unclear
requests it asks a brief clarification. Clearly unrelated requests receive a friendly
farming-focused redirect, including when they occur after an agricultural conversation.
Agricultural uses of technology remain in scope; no farming-keyword blocklist is used.

Example: “How do I develop a chatbot?” should receive a brief introduction to
FarmBuddy's farming focus and an invitation to ask about crops, soil, watering, pests,
or plant health, rather than software-development instructions.

Tests in `test_api.py` check that farming, unrelated, ambiguous, greeting, technology,
and follow-up requests reach Ollama with the system prompt and ordered context intact.
These mocked tests do not prove model compliance. Optional real-model smoke tests
exercise eight scenarios and print actual answers and elapsed times for review:

```powershell
cd backend
$env:FARMBUDDY_LIVE_TESTS = '1'
# Choose a model shown by ollama list; this overrides only this terminal:
$env:OLLAMA_MODEL = 'llama3.2:latest'
./.venv/Scripts/python.exe -m pytest tests/test_scope_live.py -q -s
Remove-Item Env:FARMBUDDY_LIVE_TESTS
Remove-Item Env:OLLAMA_MODEL
```

Live tests require Ollama and use local compute only. Their broad content checks are
smoke tests, not an agricultural accuracy evaluation. Review the printed answers;
prompt adherence can vary between models and runs. Restart FastAPI (or let development
reload finish) after changing the system prompt.

Scope update verification (November 21, 2026): the standard backend suite passed
59 tests, with 8 opt-in live cases skipped by default. A focused live check using
installed `llama3.2:latest` passed for “How do I develop a chatbot?” and returned the
requested farming redirect in 18.74 seconds. This is one observed local measurement,
not a performance guarantee or proof of compliance for every question.

A live regression exposed a small-model failure: a correct redirect followed by
unrelated advice. The response validator now trims only text appended after the full
standard model-selected redirect. It does not classify input or reject agricultural
technology questions. The prompt remains the primary scope control.

Final live scope run: all 8 smoke cases passed with `llama3.2:latest` in 221.95
seconds total. Observed per-case times were: farming 80.96s, unrelated 7.89s,
unclear 7.18s, greeting 5.39s, follow-up 24.20s, clarification 17.73s,
topic change 13.62s, and agricultural technology 63.86s. These broad tests verify
scope/context signals, not factual correctness. Human review found the model still
sometimes gave overly prescriptive fertilizer guidance and falsely claimed access
to real-time weather in the technology answer, despite explicit system instructions.
FarmBuddy has no live weather integration. Treat these as remaining model-quality
limitations; do not present the passing smoke checks as agronomic validation.

## Modern interface and response languages

The interface uses centralized forest-green, leaf-green, gold, orange, cream, and
white CSS tokens. Suggested cards lift on hover and stack vertically on phones.
Keyboard focus, reduced-motion support, Clear Chat feedback, and a typing indicator
are included. Incoming answers follow the conversation only when the reader is near
the bottom; sending a new question resumes following the latest messages.

Assistant answers render headings, paragraphs, bold text, and lists using
[react-markdown](https://github.com/remarkjs/react-markdown) (MIT). Raw HTML and model
images are not rendered; unsafe link protocols are filtered. User questions remain
literal text. Responses are non-streaming, as before.

Use the Response language dropdown to select **English**, **తెలుగు · Telugu**, or
**हिन्दी · Hindi**. This sets the language for new AI answers, not the interface labels
or existing messages. The selection stays through Clear Chat and refresh in the same browser session.
New sessions default to Auto Detect. It is disabled during generation to avoid changing the meaning of an
in-flight request. Switching languages preserves recent conversation context.

`POST /api/chat` now accepts an optional `language` field: `en` (default), `te`, or
`hi`, or `auto`. Unsupported values return 422. The backend builds the language instruction
and localized scope redirect; other validation, timeout, and error contracts remain
unchanged. Existing clients that omit the field still receive English answers.

Language fluency and instruction adherence depend on the installed Ollama model.
In particular, verify Telugu and Hindi advice with fluent speakers before relying on
it. No paid translation service or additional model has been introduced.

After pulling these changes, run `npm install` in `frontend` for the Markdown
renderer, then restart FastAPI and Vite so both sides support the language field.

A native-script sanity check rejects Telugu/Hindi responses that are mostly in the
wrong script with a recoverable `response_language_mismatch` (502) error. The UI
keeps the draft for retry. This check detects obvious language mismatches; it does
not establish translation accuracy or fluency. Hindi was observed working in a live
browser check; an initial Telugu follow-up incorrectly reused Hindi, motivating the
per-request language reminder and mismatch handling.

Verification: 21 frontend tests and 68 backend tests pass; 8 opt-in live-model tests
were skipped in the final backend run. The production frontend build passes.
Desktop, tablet, and phone layouts were checked in the browser. The current
`llama3.2` model produced Telugu script but poor wording during the live check;
Telugu fluency remains a model limitation.

Updated previews: [desktop](docs/screenshots/desktop-modern.png) and
[mobile](docs/screenshots/mobile-modern.png).


## Multilingual detection and evaluation

The selector defaults to **Auto Detect**. Telugu and Devanagari scripts are detected
locally. Common Romanized phrases are recognized, for example `Patti panta eppudu
veyali?` and `Kapas ki kheti kab karni chahiye?`. Romanized spelling varies: a small
heuristic cannot recognize every dialect or distinguish all mixed-language text.
Ambiguous messages reuse the most recent identifiable language in conversation
history, then fall back to English. Choose an explicit language if detection is wrong.
A clearly detected language change in Auto mode changes the reply language; an
explicit dropdown selection remains in effect until changed. Devanagari is treated
as Hindi within this three-language app, not as universal identification of Hindi.

For backward compatibility, API clients omitting `language` retain English; the UI
sends `auto` explicitly. Responses add `language` (`en`, `te`, `hi`) so screen readers
use the resolved language. Session storage keeps only the language preference, not
chat contents. Unicode font fallbacks use installed Nirmala UI/Noto fonts; no remote
font or inference service is required.

Examples:
- English: How should I grow cotton in Telangana and estimate costs per acre?
- Telugu: తెలంగాణలో పత్తికి ఎప్పుడు నీరు పెట్టాలో ఎలా తెలుసుకోవాలి?
- Hindi: मिट्टी की जाँच के अनुसार खाद कैसे चुनें?

Optional `backend/.env` settings (defaults shown):

```dotenv
OLLAMA_TEMPERATURE=0.3
OLLAMA_KEEP_ALIVE=30m
OLLAMA_NUM_PREDICT=512
OLLAMA_NUM_CTX=2048
OLLAMA_HISTORY_CHARS=8000
OLLAMA_TIMEOUT_SECONDS=180
```

History is trimmed by complete recent exchanges. Character budgets are approximate,
not tokenizer measurements; Telugu may consume more tokens than English. Increase
context when needed and allow more RAM/VRAM. Lower output limits can truncate answers;
large context/output limits increase latency. The browser transport watchdog exceeds the maximum supported
backend timeout. No automatic retry doubles
inference time. Script validation catches obvious mismatches, not gibberish or bad
agricultural advice. Prompt rules request regional context, uncertain cost/yield
estimates, natural wording, and safe agricultural guidance; they cannot supply
knowledge that the model lacks.

### Local model candidates

The current workspace config selects `qwen2.5:1.5b`; `llama3.2:latest` is also installed.
Neither is verified as consistently fluent in Telugu. No model was downloaded or
changed automatically. Candidate tags and download sizes verified from Ollama's
catalog on November 21, 2026:

| Candidate | Download size | Practical trade-off |
| --- | --- | --- |
| [qwen3:4b](https://ollama.com/library/qwen3) | 2.5 GB | First candidate to evaluate on limited hardware; multilingual coverage is not proof of Telugu fluency. |
| [qwen3:8b](https://ollama.com/library/qwen3) | 5.2 GB | Larger candidate for quality comparison; expect more memory and slower CPU inference. |
| [gemma3:4b](https://ollama.com/library/gemma3) | 3.4 GB | Alternative multilingual family to compare, not a verified winner. |

RAM/VRAM consumption exceeds model file size due to context cache and runtime overhead.
CPU execution is possible but speed is hardware-dependent; full GPU offload requires
sufficient free VRAM. Compare all three languages and factual accuracy using the same
questions and settings. The repository does not establish a best Telugu model yet.
Qwen3 may spend tokens on reasoning; inspect completion length and latency before use.

To try a candidate deliberately in PowerShell:

```powershell
ollama pull qwen3:4b
# Edit backend/.env: OLLAMA_MODEL=qwen3:4b
# Restart FastAPI after changing .env.
```

### Reproduce checks and evaluate quality

From the project root, using the backend development environment:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evaluation.run --output evaluation/results.jsonl
.\.venv\Scripts\python.exe -m evaluation.run --model llama3.2 --case te-malformed-regression --output evaluation/llama-regression.jsonl
# For an installed candidate, change --model; this script never pulls models.
cd ../frontend
npm test
npm run build
```

The dataset contains 10 agricultural questions per language plus a Telugu regression
case reproducing the reported failure. `--language te --limit 2` runs a short sample.
Output is overwritten at the selected path and includes raw output, errors, latency,
model settings, generation metrics, script ratio, and human-review fields.
Raw answers may be invalid: do not present evaluation files as approved advice.

Have Telugu/Hindi speakers assess grammar, meaning, readability and relevance; have
an agricultural reviewer verify facts, regional suitability, estimates and safety.
Mark each criterion pass/fail with notes, including fabricated terms, repeated
sentences and missing context. Script success is never a fluency pass. Compare cold
and warm latency separately and record hardware before making performance claims.
See `backend/evaluation/REVIEW.md` for this run's evidence and remaining gaps.


## Performance checks

The local configuration and defaults use `qwen2.5:1.5b`, a 180-second total
inference deadline, `num_ctx=2048`, `num_predict=512`, `temperature=0.3`, and
`keep_alive=30m`. Restart FastAPI and rebuild/restart the frontend after updating.
Shell environment variables override backend `.env`; check the benchmark's printed
configuration to verify the effective values. No model download or paid service is used.

Run from the project root:

```powershell
cd backend
./.venv/Scripts/python.exe -m pytest -q
./.venv/Scripts/python.exe -m evaluation.performance --runs 3
cd ../frontend
npm test
npm run build
```

The benchmark uses the actual service and fixed synthetic questions in English,
Telugu and Hindi. It prints configuration, availability, per-request elapsed seconds,
outcomes, model load time, prompt/generation durations, token counts and tokens/second.
Ollama durations are nanoseconds. It never prints prompts or generated text and never
unloads a model or retries requests automatically. The first request may already be
warm; compare load duration rather than assuming it is cold. Later repeated requests
benefit from both model residency and prompt caching. For a controlled comparison,
run the same command on the same hardware with previous and new settings, without
other inference workloads. This benchmark does not verify agricultural accuracy.

Normal backend INFO logs report `outcome`, `elapsed_ms`, and the same numeric metrics
for successful, malformed, truncated, language-mismatched and failed responses.
Prompts, answers and upstream error details are excluded. Existing API error codes
and friendly messages remain intact; a real total-deadline test verifies cancellation.
The browser retains the question after errors and Clear Chat still cancels its request.

The smaller context and output budget trade capacity for latency. Long conversations
can exceed 2,048 tokens (character-based history trimming is not token-accurate), and
Even 512 tokens may be insufficient for some Telugu or Hindi answers. Capped output
uses a complete localized fallback rather than displaying unfinished guidance. Multilingual
routing and validation are preserved; fluent-speaker review remains necessary.
Keep-alive retains model memory for 30 minutes and reduces repeated loading costs.
See the [Ollama chat API](https://docs.ollama.com/api/chat) for keep-alive and timing fields.


Observed local measurements (November 21, 2026), using the requested configuration:

| Language | First request | Repeated request | Result |
| --- | ---: | ---: | --- |
| English | 16.076 s | 0.511 s | Both accepted; first model load 13.687 s |
| Telugu | 22.963 s | 19.000 s | First hit 256-token cap and returned `invalid_ai_response`; second accepted |
| Hindi | 15.590 s | 8.677 s | Both accepted |

These are six sequential synthetic requests, not a statistical benchmark or a
before/after comparison. Accepted means service validation passed, not verified
fluency. The warm English improvement includes loading and prompt-cache effects.
Regression verification: 95 backend tests passed, 8 opt-in scope tests skipped;
23 frontend tests passed; TypeScript and production build passed. One existing
Starlette/httpx deprecation warning remains.


When `done_reason=length`, the backend checks for visible cutoff signs (unfinished
sentence, ellipsis, unclosed brackets or code block). Punctuation alone cannot prove
semantic completeness: a missing safety condition may follow a complete sentence.
Only a recognized full scope redirect is retained. Other capped answers are replaced
with a fixed English, Telugu or Hindi message explaining the limit, asking for one
specific question with crop/location/conditions, and directing treatment questions
to product labels and a local adviser. This is HTTP 200 through the existing chat
response contract, not a `response_too_long` 502. No unfinished instructions are shown.
The fallback is deliberately conservative and may replace an otherwise complete answer.

There is one generation call per chat, with no continuation or retry. Thus the
180-second total deadline stays bounded. Malformed replies, language mismatches on
normal replies, missing models and timeouts retain existing error handling. Prompt
instructions request concise complete sentences, direct answers without repetition,
and essential safety conditions alongside advice rather than later in the answer.
Logs include an allowlisted completion reason, timing, token counts and fallback
outcomes. The benchmark distinguishes `length_fallback` from a generated answer.

For Windows development, launch Uvicorn with the backend virtual environment and
`--reload-dir app` as above; test edits then do not trigger application reloads.
A reload-time `KeyboardInterrupt` followed by `Application startup complete` means
the replacement server started. It is separate from a subsequent chat HTTP 502.


Historical follow-up verification at 256 tokens: 99 backend tests and 24 frontend tests pass. A live run
with the shorter English instructions still capped one of two Telugu responses;
the added native-script brevity instruction also did not prevent a Telugu cap in
its first check. Keep the explicit length-limit error: do not treat this prompt
change as a guarantee of successful Telugu generation within 256 tokens. The model
and requested inference limits remain unchanged.

Current 512-token verification: 116 backend tests passed (8 opt-in scope checks
skipped), 24 frontend tests passed, and production build passed. Live synthetic
English and Telugu answers used 14 and 200 tokens, taking 2.181 and 18.109 seconds.
Hindi reached 512 tokens in 51.998 seconds; the initial benchmark did not distinguish
fallbacks from generated answers, so it is not evidence of a complete Hindi answer.
The benchmark now reports `length_fallback` separately, with regression coverage.
These timings are individual observations, not guarantees of latency or fluency.
