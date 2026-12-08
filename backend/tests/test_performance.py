import asyncio
import json

from evaluation.performance import benchmark
from app.services.ollama_service import OllamaService
from app.services.prompts import LENGTH_FALLBACKS


def test_benchmark_distinguishes_fallback_from_generated_answer(monkeypatch, capsys):
    async def status(self):
        return {'model_available': True}

    async def generate(self, request):
        return LENGTH_FALLBACKS[request.language]

    monkeypatch.setattr(OllamaService, 'status', status)
    monkeypatch.setattr(OllamaService, 'generate_answer', generate)
    assert asyncio.run(benchmark(1)) == 0
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert rows[0]['num_predict'] == 512
    assert [row['language'] for row in rows[2:]] == ['en', 'te', 'hi']
    assert all(row['outcome'] == 'length_fallback' for row in rows[2:])
