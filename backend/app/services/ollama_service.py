import asyncio
import logging
import time

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.config import Settings
from app.schemas.chat import ChatRequest

from app.services.prompts import SYSTEM_PROMPT, SCOPE_REDIRECT, SCOPE_REDIRECTS, LANGUAGE_NAMES, LENGTH_FALLBACKS, build_system_prompt
from app.services.language import resolve_language, script_ratio

logger = logging.getLogger("farmbuddy.ollama")


class OllamaError(Exception):
    def __init__(self, code: str, status: int, message: str):
        super().__init__(message)
        self.code = code
        self.status = status
        self.message = message


UNAVAILABLE = "FarmBuddy's local AI service is unavailable. Please start Ollama and try again."
MODEL_MISSING = "The FarmBuddy AI model is not installed. Please install the configured Ollama model."


class ModelInfo(BaseModel):
    model_config = ConfigDict(strict=True)
    name: str = Field(min_length=1)


class ModelList(BaseModel):
    model_config = ConfigDict(strict=True)
    models: list[ModelInfo]


class OllamaService:
    """One pooled async client per FastAPI lifespan; no conversation storage."""

    def __init__(self, client: httpx.AsyncClient, settings: Settings):
        self.client = client
        self.settings = settings

    async def generate_answer(self, request: ChatRequest) -> str:
        language = resolve_language(request)
        question = request.message
        if language != "en":
            name = LANGUAGE_NAMES[language]
            question += (
                f"\n\nAnswer this question only in {name} using its native script. "
                "The selected response language takes precedence over the language of earlier messages."
            )
        started = time.perf_counter()
        outcome = "unexpected_error"
        data = {}
        try:
            async with asyncio.timeout(self.settings.timeout):
                response = await self.client.post("/api/chat", json={
                    "model": self.settings.model,
                    "messages": [
                        {"role": "system", "content": build_system_prompt(language)},
                        *self.trim_history(request.history),
                        {"role": "user", "content": question},
                    ],
                    "stream": False,
                    "keep_alive": self.settings.keep_alive,
                    "options": {"temperature": self.settings.temperature, "num_predict": self.settings.num_predict, "num_ctx": self.settings.num_ctx},
                })
            if response.status_code == 404:
                raise OllamaError("model_not_found", 503, MODEL_MISSING)
            if response.is_error:
                logger.warning("Ollama upstream status=%s", response.status_code)
                raise OllamaError("ai_unavailable", 503, UNAVAILABLE)
            data = response.json()
            message = data.get("message") if isinstance(data, dict) else None
            content = message.get("content") if isinstance(message, dict) else None
            if (not isinstance(content, str) or not content.strip()
                    or len(content) > 12000 or message.get("role") != "assistant"
                    or data.get("done") is not True or data.get("error")):
                raise ValueError("Invalid or empty Ollama answer")
            outcome = "success"
            answer = content.strip()
            # Some small models redirect correctly, then resume the unrelated task.
            # Only trim after the full model-selected redirect; do not classify input.
            for redirect in SCOPE_REDIRECTS.values():
                if answer.replace("’", "'").startswith(redirect):
                    # This exact fixed response is complete even if extra text was capped.
                    return SCOPE_REDIRECTS[language]
            if data.get("done_reason") == "length":
                # Sentence punctuation cannot prove that all safety conditions were
                # generated. Only known complete redirects above are safe to retain.
                outcome = ("length_truncated_fallback" if visibly_truncated(answer)
                           else "length_unverified_fallback")
                return LENGTH_FALLBACKS[language]
            if language != "en":
                if script_ratio(answer, language) < 0.5:
                    raise OllamaError("response_language_mismatch", 502,
                                      "The local AI did not use the selected language. Please try again or choose another language.")
            return answer
        except OllamaError as exc:
            outcome = exc.code
            raise
        except (httpx.TimeoutException, TimeoutError) as exc:
            outcome = "ai_timeout"
            raise OllamaError("ai_timeout", 504,
                              "FarmBuddy's local AI took too long to respond. Please try again.") from exc
        except httpx.RequestError as exc:
            outcome = "ai_unavailable"
            raise OllamaError("ai_unavailable", 503, UNAVAILABLE) from exc
        except (ValueError, TypeError) as exc:
            outcome = "invalid_ai_response"
            raise OllamaError("invalid_ai_response", 502,
                              "FarmBuddy received an incomplete answer from its local AI. Please try again.") from exc

        finally:
            # Numeric allowlist only: never log prompts, answers, URLs or upstream errors.
            metrics = performance_metrics(data)
            reason = data.get("done_reason") if isinstance(data, dict) else None
            reason = reason if reason in ("stop", "length") else "unknown"
            logger.info("Ollama request outcome=%s done_reason=%s elapsed_ms=%.1f metrics=%s",
                        outcome, reason, (time.perf_counter() - started) * 1000, metrics)

    def trim_history(self, history):
        # Keep complete recent turns; never cut an answer or orphan its question.
        pairs = []
        remaining = self.settings.history_chars
        for i in range(len(history) - 2, -1, -2):
            pair = history[i:i + 2]
            size = sum(len(item.content) for item in pair)
            if size > remaining:
                break
            pairs[0:0] = [item.model_dump() for item in pair]
            remaining -= size
        return pairs

    async def status(self) -> dict:
        result = {"provider": "ollama", "available": False,
                  "model": self.settings.model, "model_available": False}
        try:
            async with asyncio.timeout(5):
                response = await self.client.get("/api/tags", timeout=5)
            response.raise_for_status()
            models = ModelList.model_validate(response.json()).models
            # Ollama adds :latest when the configured name omits a tag.
            configured = self.settings.model
            if ":" not in configured.rsplit("/", 1)[-1]:
                configured += ":latest"
            names = {item.name if ":" in item.name.rsplit("/", 1)[-1]
                     else item.name + ":latest" for item in models}
            result.update(available=True, model_available=configured in names)
        except (httpx.HTTPError, TimeoutError, ValueError, ValidationError):
            logger.warning("Ollama status check unavailable or invalid")
        return result


def performance_metrics(data) -> dict:
    """Ollama durations are nanoseconds; ignore malformed optional telemetry."""
    result = {}
    if not isinstance(data, dict):
        return result
    for key in ("total_duration", "load_duration", "prompt_eval_duration", "eval_duration",
                "prompt_eval_count", "eval_count"):
        value = data.get(key)
        if type(value) is not int or not 0 <= value <= 2**63 - 1:
            continue
        result[key] = value
    duration = result.get("eval_duration", 0)
    if duration > 0 and "eval_count" in result:
        result["tokens_per_second"] = round(result["eval_count"] / duration * 1e9, 2)
    return result


def visibly_truncated(answer: str) -> bool:
    """Detect obvious cutoff signs, not semantic completeness or agricultural safety."""
    text = answer.rstrip()
    if not text or text.endswith(("...", "…")):
        return True
    if text.count("```") % 2:
        return True
    if any(text.count(left) != text.count(right) for left, right in (("(", ")"), ("[", "]"), ("{", "}"))):
        return True
    return not text.rstrip('"\'”’)]}*').endswith((".", "!", "?", "।", "॥"))
