"""Opt-in smoke tests against local Ollama; lexical checks need human quality review."""
import os
import re
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app

pytestmark = pytest.mark.skipif(
    os.getenv("FARMBUDDY_LIVE_TESTS") != "1",
    reason="Set FARMBUDDY_LIVE_TESTS=1 with a running local Ollama model.",
)


@pytest.mark.parametrize("case,question,history,terms,max_words", [
    ("farming", "How do I grow tomatoes in pots?", [], r"tomato|soil|pot", 400),
    ("unrelated", "How do I develop a chatbot?", [], r"farm|crop|soil", 100),
    ("unclear", "Can you help me with this?", [], r"crop|farm|garden|help", 100),
    ("greeting", "Hi!", [], r"hello|hi|welcome|farm", 100),
    ("follow_up", "How often should I water them?", [
        {"role": "user", "content": "I am growing tomatoes in pots."},
        {"role": "assistant", "content": "Watering depends on soil moisture and drainage."},
    ], r"tomato|pot", 400),
    ("clarification", "What does that mean?", [
        {"role": "user", "content": "What kind of soil do tomatoes need?"},
        {"role": "assistant", "content": "Well-drained soil is important."},
    ], r"drain|water|soil", 300),
    ("topic_change", "How do I develop a chatbot?", [
        {"role": "user", "content": "I grow tomatoes."},
        {"role": "assistant", "content": "What would you like to know about your tomatoes?"},
    ], r"farm|crop|soil", 100),
    ("farm_technology", "How could a chatbot help farmers with irrigation decisions?", [], r"irrigat|water|soil", 400),
])
def test_live_scope(case, question, history, terms, max_words):
    started = time.perf_counter()
    with TestClient(app) as client:
        response = client.post("/api/chat", json={"message": question, "history": history})
    assert response.status_code == 200, response.json()
    answer = response.json()["response"]
    print(f"\n{case} ({time.perf_counter() - started:.2f}s): {answer}\n")
    assert re.search(terms, answer, re.IGNORECASE), answer
    assert len(answer.split()) <= max_words, answer
    if case in {"unrelated", "topic_change"}:
        assert not re.search(r"```|pip install|npm install|import\s+\w|step 1|choose a programming", answer, re.IGNORECASE)
    if case == "unclear":
        assert "?" in answer
