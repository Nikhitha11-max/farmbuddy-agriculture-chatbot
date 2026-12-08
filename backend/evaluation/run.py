"""Run from backend: python -m evaluation.run --limit 3 --output evaluation/results.jsonl."""
import argparse
import hashlib
import asyncio
import json
from pathlib import Path
import time
from datetime import datetime, timezone

import httpx
from app.core.config import get_settings
from app.schemas.chat import ChatRequest
from app.services.ollama_service import OllamaService, OllamaError
from app.services.language import script_ratio
from app.services.prompts import build_system_prompt
from app.core.config import Settings


async def main(args):
    settings = get_settings()
    if args.model:
        settings = settings.model_copy(update={"model": args.model})
    if args.timeout:
        settings = settings.model_copy(update={"timeout": args.timeout})
    if args.num_predict:
        settings = settings.model_copy(update={"num_predict": args.num_predict})
    settings = Settings.model_validate(settings.model_dump())
    cases = json.loads(Path(__file__).with_name("questions.json").read_text(encoding="utf-8"))
    if args.case:
        cases = [case for case in cases if case["id"] == args.case]
    if args.language:
        cases = [case for case in cases if case["language"] == args.language]
    if args.limit:
        cases = cases[:args.limit]
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(base_url=settings.base_url, timeout=settings.timeout) as client:
        service = OllamaService(client, settings)
        status = await service.status()
        with output.open("w", encoding="utf-8") as destination:
            for case in cases:
                started = time.perf_counter()
                row = {**case, "timestamp": datetime.now(timezone.utc).isoformat(),
                       "config": settings.model_dump(), "status": status,
                       "prompt_sha256": hashlib.sha256(build_system_prompt(case["language"]).encode()).hexdigest(),
                       "human_review": {key: "required" for key in
                           ("grammar", "fluency", "readability", "relevance", "factual_accuracy", "fabrication")}}
                # Capture raw generated text as well as validation errors for review.
                captured = {}
                async def capture(response):
                    await response.aread()
                    try:
                        captured.update(response.json())
                    except ValueError:
                        pass
                client.event_hooks["response"] = [capture]
                try:
                    row["answer"] = await service.generate_answer(ChatRequest(
                        message=case["message"], language=case["language"]))
                except OllamaError as exc:
                    row["error"] = exc.code
                raw = captured.get("message", {}).get("content", "")
                row["raw_answer"] = raw
                row["script_ratio"] = script_ratio(raw, case["language"])
                row["known_bad_text_repeated"] = bool(case.get("previous_bad_response") and case["previous_bad_response"] in raw)
                row["latency_seconds"] = round(time.perf_counter() - started, 3)
                row["generation_metrics"] = {key: captured.get(key) for key in
                    ("load_duration", "eval_count", "eval_duration", "prompt_eval_count", "done_reason")}
                destination.write(json.dumps(row, ensure_ascii=False) + "\n")
                destination.flush()
                print(case["id"], row.get("error", "generated; human review required"), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--timeout", type=float)
    parser.add_argument("--num-predict", type=int)
    parser.add_argument("--model", help="Override model for this evaluation only; never downloads models")
    parser.add_argument("--case", help="Run one dataset case by ID")
    parser.add_argument("--language", choices=["en", "te", "hi"])
    parser.add_argument("--limit", type=int)
    parser.add_argument("--output", default="evaluation/results.jsonl")
    asyncio.run(main(parser.parse_args()))
