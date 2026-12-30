"""Exercise the real OpenAI/LangChain request and structured response path without paid inference."""

import json

import httpx
import langchain_openai

from repairdesk.language import extractor


def test_langchain_structured_model_call(monkeypatch):
    details = {
        "problem": "AC noisy",
        "landmark": "near Lake Gate",
        "preferred_slot": "14:00",
        "availability": "available",
        "urgent": False,
        "opt_out": False,
        "question": None,
    }
    calls = []

    def handler(request):
        body = json.loads(request.content)
        calls.append(body)
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-synthetic",
                "object": "chat.completion",
                "created": 1893456000,
                "model": "test-deployment",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": json.dumps(details)},
                    }
                ],
            },
            request=request,
        )

    real = langchain_openai.ChatOpenAI
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://mock.example/v1")
    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        monkeypatch.setattr(
            langchain_openai,
            "ChatOpenAI",
            lambda **kw: real(**kw, http_client=http, use_responses_api=False),
        )
        parsed = extractor("live", "test-deployment").invoke(
            {"reply": "AC noisy; near Lake Gate; 14:00"}
        )
    assert parsed.model_dump() == details
    assert calls[0]["response_format"]["type"] == "json_schema"
    assert any(m["role"] == "system" for m in calls[0]["messages"])
