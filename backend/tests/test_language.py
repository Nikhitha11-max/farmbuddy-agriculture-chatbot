import json
from pathlib import Path
import pytest
from app.services.language import detect_language, resolve_language, script_ratio
from app.schemas.chat import ChatRequest
from app.services.ollama_service import OllamaService
from app.core.config import Settings


@pytest.mark.parametrize("text,expected", [
    ("How do I grow cotton?", "en"), ("పత్తి ఎప్పుడు వేయాలి?", "te"),
    ("कपास कब लगाएँ?", "hi"), ("Patti panta eppudu veyali?", "te"),
    ("Kapas ki kheti kab karni chahiye?", "hi"),
    ("cotton పంటకు water ఎప్పుడు?", "te"), ("rice की खेती कैसे करें?", "hi"),
    ("panta kheti", None), ("OK?", None), ("Patti", None),
    ("అ क", None),
])
def test_detection(text, expected):
    assert detect_language(text) == expected


def test_explicit_override_and_ambiguous_fallback():
    assert resolve_language(ChatRequest(message="పత్తి ఎప్పుడు వేయాలి?", language="hi")) == "hi"
    assert resolve_language(ChatRequest(message="OK?", language="auto")) == "en"
    history = [{"role": "user", "content": "పత్తి ఎప్పుడు వేయాలి?"},
               {"role": "assistant", "content": "మీ జిల్లా ఏది?"}]
    assert resolve_language(ChatRequest(message="Warangal", language="auto", history=history)) == "te"
    assert resolve_language(ChatRequest(message="How do I test soil?", language="auto", history=history)) == "en"


def test_history_budget_keeps_complete_recent_turns():
    request = ChatRequest(message="How often?", history=[
        {"role": "user", "content": "old question"}, {"role": "assistant", "content": "old answer"},
        {"role": "user", "content": "Telangana"}, {"role": "assistant", "content": "Cotton"}])
    service = OllamaService(None, Settings(history_chars=15))
    assert service.trim_history(request.history) == [item.model_dump() for item in request.history[-2:]]


def test_dataset_and_known_malformed_script_are_not_fluency_proof():
    cases = json.loads((Path(__file__).parents[1] / "evaluation/questions.json").read_text(encoding="utf-8"))
    for language in ("en", "te", "hi"):
        assert sum(case["language"] == language for case in cases) >= 10
    bad = next(case["previous_bad_response"] for case in cases if "previous_bad_response" in case)
    assert script_ratio(bad, "te") > .9  # Gibberish passes a script check; human review is essential.


@pytest.mark.parametrize("field,value", [("temperature", float("nan")), ("num_ctx", 0), ("num_predict", -1), ("history_chars", -1)])
def test_invalid_generation_settings(field, value):
    with pytest.raises(ValueError):
        Settings(**{field: value})
