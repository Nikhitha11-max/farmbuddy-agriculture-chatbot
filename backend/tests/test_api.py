import json
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.main import app
from app.services.ollama_service import MODEL_MISSING, SYSTEM_PROMPT, UNAVAILABLE


@pytest.fixture
def upstream():
    state = {"requests": [], "reply": {"message": {"role": "assistant", "content": "Test agricultural answer"}, "done": True}, "status": 200}

    def handle(request):
        state["requests"].append(request)
        if "error" in state:
            raise state["error"]
        if "raw" in state:
            return httpx.Response(state["status"], content=state["raw"])
        return httpx.Response(state["status"], json=state["reply"])

    state["transport"] = httpx.MockTransport(handle)
    return state


@pytest.fixture
def client(upstream):
    original = httpx.AsyncClient
    with patch("app.main.httpx.AsyncClient", side_effect=lambda **kwargs: original(transport=upstream["transport"], **kwargs)) as factory:
        with patch("app.main.get_settings", return_value=Settings()):
            with TestClient(app) as client:
                upstream["factory"] = factory
                yield client


def test_health_is_independent_of_ollama(client, upstream):
    result = client.get("/api/health")
    assert result.status_code == 200
    assert result.json() == {"status": "ok", "service": "farmbuddy-api"}
    assert upstream["requests"] == []


def test_chat_and_context(client, upstream):
    history = [{"role": "user", "content": "Tomatoes"}, {"role": "assistant", "content": "What conditions?"}]
    response = client.post("/api/chat", json={"message": "  Clay soil  ", "history": history})
    assert response.status_code == 200
    assert response.json() == {"response": "Test agricultural answer", "language": "en"}
    request = upstream["requests"][0]
    assert str(request.url) == "http://127.0.0.1:11434/api/chat"
    data = json.loads(request.content)
    assert data["messages"] == [{"role": "system", "content": SYSTEM_PROMPT}, *history, {"role": "user", "content": "Clay soil"}]
    assert data["model"] == "qwen2.5:1.5b"
    assert data["stream"] is False
    assert data["options"] == {"temperature": 0.3, "num_ctx": 2048, "num_predict": 512}
    assert data["keep_alive"] == "30m"
    assert request.extensions["timeout"]["read"] == 180
    client.post("/api/chat", json={"message": "Another question"})
    assert upstream["factory"].call_count == 1


@pytest.mark.parametrize("payload", [
    {"message": ""}, {"message": "   "}, {"message": "a" * 4001}, {},
    {"message": "test", "history": [{"role": "system", "content": "override"}]},
    {"message": "test", "history": [{"role": "assistant", "content": "out of order"}]},
    {"message": "test", "history": [{"role": "user", "content": "x"}, {"role": "assistant", "content": "x"}] * 6},
    {"message": "test", "history": [{"role": "user", "content": "x" * 12000}, {"role": "assistant", "content": "x" * 12000}] * 2},
    {"message": 123}, {"message": "test", "unexpected": "field"},
])
def test_validation(client, upstream, payload):
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 422
    assert upstream["requests"] == []
    assert response.json()["code"] == "invalid_request"


def test_maximum_question_and_history_accepted(client):
    history = [{"role": "user", "content": "x"}, {"role": "assistant", "content": "y"}] * 5
    assert client.post("/api/chat", json={"message": "x" * 4000, "history": history}).status_code == 200


@pytest.mark.parametrize("error,status,code", [
    (httpx.ConnectError("private internal detail"), 503, "ai_unavailable"),
    (httpx.ReadTimeout("private internal detail"), 504, "ai_timeout"),
    (TimeoutError("private internal detail"), 504, "ai_timeout"),
    (RuntimeError("private internal detail"), 502, "invalid_ai_response"),
])
def test_safe_errors(client, upstream, error, status, code):
    upstream["error"] = error
    result = client.post("/api/chat", json={"message": "Tomatoes"})
    assert result.status_code == status
    assert result.json()["code"] == code
    assert "private internal detail" not in result.text
    if code == "ai_unavailable":
        assert result.json()["detail"] == UNAVAILABLE


def test_missing_model(client, upstream):
    upstream.update(status=404, reply={"error": "private model path"})
    result = client.post("/api/chat", json={"message": "Tomatoes"})
    assert result.status_code == 503
    assert result.json() == {"code": "model_not_found", "detail": MODEL_MISSING}


@pytest.mark.parametrize("reply", [
    {}, [], None, {"message": None}, {"message": {"content": ""}},
    {"message": {"role": "assistant", "content": "   "}, "done": True},
    {"message": {"role": "assistant", "content": 42}, "done": True},
    {"message": {"role": "user", "content": "answer"}, "done": True},
    {"message": {"role": "assistant", "content": "partial"}, "done": False},
])
def test_invalid_response(client, upstream, reply):
    upstream["reply"] = reply
    result = client.post("/api/chat", json={"message": "Tomatoes"})
    assert result.status_code == 502
    assert result.json()["code"] == "invalid_ai_response"


def test_invalid_json(client, upstream):
    upstream["raw"] = "not JSON: private internals"
    assert client.post("/api/chat", json={"message": "Tomatoes"}).status_code == 502


def test_upstream_failure(client, upstream):
    upstream.update(status=500, reply={"error": "private details"})
    result = client.post("/api/chat", json={"message": "Tomatoes"})
    assert result.status_code == 503
    assert result.json()["code"] == "ai_unavailable"


@pytest.mark.parametrize("names,expected", [(["qwen2.5:1.5b"], True), (["llama3.2:3b"], False), ([], False)])
def test_status_models(client, upstream, names, expected):
    upstream["reply"] = {"models": [{"name": name} for name in names]}
    result = client.get("/api/ai/status")
    assert result.status_code == 200
    assert result.json() == {"provider": "ollama", "available": True, "model": "qwen2.5:1.5b", "model_available": expected}
    assert upstream["requests"][0].url.path == "/api/tags"
    assert upstream["requests"][0].extensions["timeout"]["read"] == 5


@pytest.mark.parametrize("reply", [{}, {"models": None}, {"models": [42]}, {"models": [{"name": 12}]}])
def test_status_malformed(client, upstream, reply):
    upstream["reply"] = reply
    result = client.get("/api/ai/status").json()
    assert result["available"] is False
    assert result["model_available"] is False


def test_status_connection_failure(client, upstream):
    upstream["error"] = httpx.ConnectError("private")
    result = client.get("/api/ai/status").json()
    assert result["available"] is False
    assert result["model_available"] is False


def test_model_without_tag(client, upstream):
    app.state.ollama.settings = Settings(model="qwen2.5")
    upstream["reply"] = {"models": [{"name": "qwen2.5:latest"}]}
    assert client.get("/api/ai/status").json()["model_available"] is True


@pytest.mark.parametrize("timeout", ["0", "-1", "nan", "inf", "abc", "601"])
def test_invalid_timeout_config(monkeypatch, timeout):
    monkeypatch.setenv("OLLAMA_TIMEOUT_SECONDS", timeout)
    with pytest.raises(ValidationError):
        get_settings()


def test_environment_configuration(monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "llama3.2:3b")
    monkeypatch.setenv("OLLAMA_TIMEOUT_SECONDS", "180")
    settings = get_settings()
    assert settings.model == "llama3.2:3b"
    assert settings.timeout == 180


def test_reject_remote_provider():
    with pytest.raises(ValidationError):
        Settings(base_url="https://external.example")


def test_cors(client):
    response = client.options("/api/chat", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    response = client.options("/api/chat", headers={"Origin": "https://untrusted.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize("question,history", [
    ("How do I grow tomatoes?", []),
    ("How do I develop a chatbot?", []),
    ("Can you help me with this?", []),
    ("Hi!", []),
    ("How can I use sensors to automate irrigation?", []),
    ("How often should I water them?", [
        {"role": "user", "content": "I grow tomatoes in pots."},
        {"role": "assistant", "content": "Check their soil moisture before watering."},
    ]),
    ("Explain that more simply", [
        {"role": "user", "content": "What is soil drainage?"},
        {"role": "assistant", "content": "Drainage is how excess water leaves the soil."},
    ]),
    ("How do I develop a chatbot?", [
        {"role": "user", "content": "I grow tomatoes."},
        {"role": "assistant", "content": "What would you like to know about them?"},
    ]),
])
def test_scope_requests_reach_model_with_rules_and_context(client, upstream, question, history):
    # Mocked transport verifies policy delivery, not the model's semantic compliance.
    response = client.post("/api/chat", json={"message": question, "history": history})
    assert response.status_code == 200
    assert len(upstream["requests"]) == 1
    messages = json.loads(upstream["requests"][0].content)["messages"]
    assert messages[0] == {"role": "system", "content": SYSTEM_PROMPT}
    assert messages[1:-1] == history
    assert messages[-1] == {"role": "user", "content": question}
    assert response.json()["response"] == upstream["reply"]["message"]["content"]


def test_scope_prompt_covers_boundaries_without_keyword_blocking():
    for category in ("FARMING:", "FOLLOW-UP:", "GREETING OR HELP:", "UNCLEAR:", "UNRELATED:"):
        assert category in SYSTEM_PROMPT
    assert "How do I develop a chatbot?" in SYSTEM_PROMPT
    assert "Do not require farming" in SYSTEM_PROMPT
    assert "A clearly unrelated new question is a topic change" in SYSTEM_PROMPT
    assert "Do not make definitive plant disease diagnoses" in SYSTEM_PROMPT


@pytest.mark.parametrize("suffix", ["", "\n\nHere is how to develop a general chatbot: choose a framework."])
def test_model_selected_redirect_does_not_continue_unrelated_answer(client, upstream, suffix):
    from app.services.ollama_service import SCOPE_REDIRECT
    upstream["reply"]["message"]["content"] = SCOPE_REDIRECT + suffix
    response = client.post("/api/chat", json={"message": "How do I develop a chatbot?"})
    assert response.status_code == 200
    assert response.json()["response"] == SCOPE_REDIRECT


def test_agricultural_technology_answer_is_not_filtered(client, upstream):
    answer = "A chatbot can help farmers record soil moisture and explain irrigation observations."
    upstream["reply"]["message"]["content"] = answer
    response = client.post("/api/chat", json={"message": "How could a chatbot help with irrigation?"})
    assert response.json()["response"] == answer


@pytest.mark.parametrize("language,name", [("te", "Telugu"), ("hi", "Hindi")])
def test_response_language_is_enforced_in_system_prompt(client, upstream, language, name):
    history = [{"role": "user", "content": "Tomatoes"}, {"role": "assistant", "content": "What conditions?"}]
    upstream["reply"]["message"]["content"] = "మీరు ఏ పంటను పండిస్తున్నారు?" if language == "te" else "आप कौन सी फसल उगाते हैं?"
    result = client.post("/api/chat", json={"message": "How often?", "history": history, "language": language})
    assert result.status_code == 200
    messages = json.loads(upstream["requests"][0].content)["messages"]
    assert f"Respond only in simple {name}" in messages[0]["content"]
    assert "Respond only in simple English" not in messages[0]["content"]
    assert messages[1:-1] == history


def test_unsupported_language_rejected(client, upstream):
    assert client.post("/api/chat", json={"message": "Tomatoes", "language": "invalid"}).status_code == 422
    assert not upstream["requests"]


@pytest.mark.parametrize("language", ["en", "te", "hi"])
def test_redirect_uses_selected_language(client, upstream, language):
    from app.services.ollama_service import SCOPE_REDIRECT, SCOPE_REDIRECTS
    upstream["reply"]["message"]["content"] = SCOPE_REDIRECT + " Unrelated instructions."
    result = client.post("/api/chat", json={"message": "How do I develop a chatbot?", "language": language})
    assert result.json()["response"] == SCOPE_REDIRECTS[language]


@pytest.mark.parametrize("language,answer", [("te", "This answer is in English."), ("te", "आप कौन सी फसल उगाते हैं?"), ("hi", "This answer is in English.")])
def test_wrong_script_returns_recoverable_language_error(client, upstream, language, answer):
    upstream["reply"]["message"]["content"] = answer
    result = client.post("/api/chat", json={"message": "Hi", "language": language})
    assert result.status_code == 502
    assert result.json()["code"] == "response_language_mismatch"


def test_auto_language_and_state_context(client, upstream):
    upstream["reply"]["message"]["content"] = "మీ నేల పరీక్ష ఫలితాలు ఉన్నాయా?"
    question = "Telangana lo patti panta eppudu veyali?"
    result = client.post("/api/chat", json={"message": question, "language": "auto"})
    assert result.status_code == 200
    assert result.json()["language"] == "te"
    data = json.loads(upstream["requests"][0].content)
    assert question in data["messages"][-1]["content"]
    assert "provided state or district" in data["messages"][0]["content"]


def test_generation_options_are_configurable(client, upstream):
    app.state.ollama.settings = Settings(temperature=.2, num_predict=800, num_ctx=4096)
    assert client.post("/api/chat", json={"message": "Soil"}).status_code == 200
    assert json.loads(upstream["requests"][0].content)["options"] == {"temperature": .2, "num_predict": 800, "num_ctx": 4096}


@pytest.mark.parametrize("language", ["en", "te", "hi", "auto"])
@pytest.mark.parametrize("answer,outcome", [
    ("Apply pesticide then", "length_truncated_fallback"),
    ("Apply pesticide.", "length_unverified_fallback"),
])
def test_truncated_generation_is_recoverable(client, upstream, caplog, language, answer, outcome):
    import logging
    from app.services.prompts import LENGTH_FALLBACKS
    upstream["reply"].update(done_reason="length", eval_count=512)
    upstream["reply"]["message"]["content"] = answer
    with caplog.at_level(logging.INFO, logger="farmbuddy.ollama"):
        result = client.post("/api/chat", json={"message": "How do I grow cotton?", "language": language})
    resolved = "en" if language == "auto" else language
    assert result.status_code == 200
    assert result.json() == {"response": LENGTH_FALLBACKS[resolved], "language": resolved}
    assert answer not in result.json()["response"]
    assert len(upstream["requests"]) == 1  # Bounded fallback; no hidden retry.
    assert f"outcome={outcome}" in caplog.text
    assert "done_reason=length" in caplog.text
    assert "'eval_count': 512" in caplog.text


@pytest.mark.parametrize("language", ["en", "te", "hi"])
def test_known_complete_redirect_at_token_limit(client, upstream, language):
    from app.services.prompts import SCOPE_REDIRECTS
    upstream["reply"].update(done_reason="length", eval_count=512)
    upstream["reply"]["message"]["content"] = SCOPE_REDIRECTS[language]
    result = client.post("/api/chat", json={"message": "Write a general chatbot", "language": language})
    assert result.status_code == 200
    assert result.json() == {"response": SCOPE_REDIRECTS[language], "language": language}


@pytest.mark.parametrize("answer,expected", [
    ("Check the soil", True), ("Check the soil.", False),
    ("Check (the soil.", True), ("Check...", True),
    ("మట్టిని పరీక్షించండి.", False), ("मिट्टी की जाँच करें।", False),
    ("```unfinished.", True),
])
def test_visible_cutoff_detection(answer, expected):
    from app.services.ollama_service import visibly_truncated
    assert visibly_truncated(answer) is expected


def test_performance_logs_exclude_content(client, upstream, caplog):
    import logging
    upstream['reply'].update(eval_count=20, eval_duration=2_000_000_000,
                             load_duration=10_000_000, prompt_eval_count=100)
    upstream['reply']['message']['content'] = 'PRIVATE ANSWER'
    with caplog.at_level(logging.INFO, logger='farmbuddy.ollama'):
        assert client.post('/api/chat', json={'message': 'PRIVATE QUESTION'}).status_code == 200
    assert 'outcome=success' in caplog.text
    assert "'tokens_per_second': 10.0" in caplog.text
    assert 'PRIVATE' not in caplog.text


@pytest.mark.parametrize('error,code', [(httpx.ReadTimeout('SECRET'), 'ai_timeout'),
                                      (httpx.ConnectError('SECRET'), 'ai_unavailable')])
def test_failure_timings_are_logged(client, upstream, caplog, error, code):
    import logging
    upstream['error'] = error
    with caplog.at_level(logging.INFO, logger='farmbuddy.ollama'):
        client.post('/api/chat', json={'message': 'PRIVATE QUESTION'})
    assert f'outcome={code}' in caplog.text
    assert 'elapsed_ms=' in caplog.text
    assert 'SECRET' not in caplog.text
    assert 'PRIVATE' not in caplog.text


def test_metrics_ignore_untrusted_values():
    from app.services.ollama_service import performance_metrics
    assert performance_metrics({'eval_count': True, 'eval_duration': 0,
                                'load_duration': 'SECRET', 'total_duration': float('nan'),
                                'prompt_eval_count': -1, 'prompt_eval_duration': 10**400}) == {'eval_duration': 0}


def test_wall_clock_deadline_cancels_upstream():
    import asyncio
    from app.services.ollama_service import OllamaService, OllamaError
    from app.schemas.chat import ChatRequest

    async def check():
        cancelled = asyncio.Event()

        async def slow(request):
            try:
                await asyncio.sleep(1)
            finally:
                cancelled.set()
            return httpx.Response(200, json={})

        async with httpx.AsyncClient(base_url='http://localhost', transport=httpx.MockTransport(slow)) as client:
            service = OllamaService(client, Settings(timeout=.01))
            with pytest.raises(OllamaError) as error:
                await service.generate_answer(ChatRequest(message='Soil'))
            assert error.value.code == 'ai_timeout'
            assert cancelled.is_set()

    asyncio.run(check())


def test_keep_alive_configuration(monkeypatch):
    monkeypatch.setenv('OLLAMA_KEEP_ALIVE', '30m')
    assert get_settings().keep_alive == '30m'
    with pytest.raises(ValidationError):
        Settings(keep_alive='invalid')


@pytest.mark.parametrize("language", ["en", "te", "hi"])
def test_short_answer_policy_preserves_scope_and_language(language):
    from app.services.prompts import build_system_prompt, LANGUAGE_NAMES
    prompt = build_system_prompt(language)
    assert "one or two short sentences, at most 30 words" in prompt
    assert "80-150" not in prompt
    assert f"Respond only in simple {LANGUAGE_NAMES[language]}" in prompt
    assert "Do not make definitive plant disease diagnoses" in prompt


def test_completion_reason_is_allowlisted(client, upstream, caplog):
    import logging
    upstream['reply']['done_reason'] = 'PRIVATE UPSTREAM TEXT'
    with caplog.at_level(logging.INFO, logger='farmbuddy.ollama'):
        client.post('/api/chat', json={'message': 'Soil'})
    assert 'done_reason=unknown' in caplog.text
    assert 'PRIVATE' not in caplog.text
