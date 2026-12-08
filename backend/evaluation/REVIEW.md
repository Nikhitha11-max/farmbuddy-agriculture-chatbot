# Multilingual evaluation — November 21, 2026

These are development smoke checks, not a fluent-speaker or agronomist certification.
The local configuration was `qwen2.5:1.5b`; both that model and `llama3.2:latest`
were installed. No model downloads or persistent configuration changes were made.

## Observations

`review-configured-te.jsonl` records two Telugu cases using the initial prompt in
this change, 1200 output tokens, 8192 context and temperature 0.3:

- Telangana cotton and costs: timed out at 120.988 seconds; no quality verdict.
- Andhra Pradesh rice planting: returned after 34.528 seconds. Script ratio was
  1.0, but the text repeatedly used planting-related words in sentences that did
  not answer the question. This is a failed relevance/meaning smoke check, not a pass.

The prompt was then shortened to remove repeated examples and instructions.
Subsequent evaluation files capture a SHA-256 prompt fingerprint when available.
Do not compare these latencies as a controlled benchmark: model loading, prompt
versions, output limits and other local workloads differ.

## Review procedure and acceptance

For every case, a fluent speaker must review grammar, natural terminology,
readability, relevance, invented words and repetition. An agricultural reviewer
must check facts, regional assumptions, chemical advice, costs and estimates.
Do not interpret script detection or a successful HTTP response as acceptance.
The original malformed Telugu sentence itself passes the script check; a unit
test deliberately demonstrates this limitation.

The full 31-case dataset is available for repeatable local runs. Only bounded smoke
cases were run in this implementation session; the full model-quality matrix and
fluent-speaker/agronomist reviews remain outstanding. The eight opt-in live scope
tests are separate and were not enabled in the automated regression run.

## Alternatives

Ollama catalog availability was verified for `qwen3:4b`, `qwen3:8b`, and `gemma3:4b`.
They were not installed or benchmarked here. Qwen3:4b is a practical first candidate
to evaluate; Qwen3:8b trades more memory for a larger model. These are candidates,
not proven Telugu improvements. A best verified alternative cannot be identified
from this session's evidence. See README for sources, sizes and switching commands.
