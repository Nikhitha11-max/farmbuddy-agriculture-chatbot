"""Content-free local benchmark: python -m evaluation.performance --runs 3."""
import argparse
import asyncio
import json
import time

import httpx

from app.core.config import get_settings
from app.schemas.chat import ChatRequest
from app.services.prompts import LENGTH_FALLBACKS
from app.services.ollama_service import OllamaError, OllamaService, performance_metrics


async def benchmark(runs: int):
    settings = get_settings()
    print(json.dumps({"model": settings.model, "timeout_seconds": settings.timeout,
                      "num_ctx": settings.num_ctx, "num_predict": settings.num_predict,
                      "temperature": settings.temperature, "keep_alive": settings.keep_alive}))
    async with httpx.AsyncClient(base_url=settings.base_url, trust_env=False,
                                 timeout=httpx.Timeout(settings.timeout, connect=5)) as client:
        service = OllamaService(client, settings)
        status = await service.status()
        print(json.dumps(status), flush=True)
        if not status["model_available"]:
            return 1
        captured = {}

        async def capture(response):
            await response.aread()
            try:
                data = response.json()
                captured.update(performance_metrics(data))
                reason = data.get("done_reason") if isinstance(data, dict) else None
                captured["done_reason"] = reason if reason in ("stop", "length") else "unknown"
            except ValueError:
                pass

        client.event_hooks["response"] = [capture]
        # First request may already be warm. No forced unload disrupts other users.
        for language in ("en", "te", "hi"):
            for run in range(1, runs + 1):
                captured.clear()
                started = time.perf_counter()
                outcome = "success"
                try:
                    answer = await service.generate_answer(ChatRequest(
                        message="In one short sentence, how can I check whether soil needs watering?",
                        language=language))
                    if answer == LENGTH_FALLBACKS[language]:
                        outcome = "length_fallback"
                except OllamaError as exc:
                    outcome = exc.code
                print(json.dumps({"language": language, "run": run, "outcome": outcome,
                                  "elapsed_seconds": round(time.perf_counter() - started, 3),
                                  **captured}), flush=True)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, choices=range(1, 11), default=3)
    raise SystemExit(asyncio.run(benchmark(parser.parse_args().runs)))
