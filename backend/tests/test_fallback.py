import asyncio
import json
import httpx
import pytest
from app import provider, main, discovery, reader
from app.chat import Answer


@pytest.mark.parametrize("failure", [429, 403, 400, "timeout", "chain"])
def test_fallback(monkeypatch, failure):
    calls = []
    for label in ("GEMINI", "DEEPSEEK", "OPENAI"):
        monkeypatch.setenv(label + "_API_KEY", label)
    monkeypatch.setattr(main, "portfolio", False)
    assert main.config()["provider"] == "Gemini"
    assert main.mode(None) is False

    def respond(request):
        data = json.loads(request.content)
        calls.append(
            (str(request.url), request.headers["Authorization"], data["model"])
        )
        assert data["response_format"] == {"type": "json_object"}
        if len(calls) == 1 and failure == "timeout":
            raise httpx.ReadTimeout("timeout", request=request)
        if len(calls) == 1 or (failure == "chain" and len(calls) == 2):
            return httpx.Response(
                failure if isinstance(failure, int) else 429,
                json={"error": {"message": "quota exhausted"}},
            )
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {"content": '{"answer":"ok"}', "role": "assistant"},
                        "index": 0,
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    sdk = provider.AsyncOpenAI

    def make(**opts):
        return sdk(
            **opts,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)),
        )

    monkeypatch.setattr(provider, "AsyncOpenAI", make)
    assert asyncio.run(provider.generate(Answer, "Reply", {})).answer == "ok"
    assert (
        calls
        == [
            (
                "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
                "Bearer GEMINI",
                "gemini-2.5-flash",
            ),
            (
                "https://api.deepseek.com/v1/chat/completions",
                "Bearer DEEPSEEK",
                "deepseek-chat",
            ),
            (
                "https://api.openai.com/v1/chat/completions",
                "Bearer OPENAI",
                "gpt-4.1-mini",
            ),
        ][: 3 if failure == "chain" else 2]
    )


def test_provider_modes(monkeypatch):
    monkeypatch.setattr(main, "portfolio", False)
    assert main.config()["default_demo"]
    monkeypatch.setenv("DEEPSEEK_API_KEY", "private")
    assert main.config()["provider"] == "DeepSeek"
    monkeypatch.setattr(main, "portfolio", True)
    assert not main.config()["live_available"]


@pytest.mark.parametrize("name", ["Jooble", "greenhouse"])
def test_reader(monkeypatch, name):
    monkeypatch.setenv("JOOBLE_API_KEY", "private")
    feeds = [f for f in discovery.feeds("Analyst", "NL", []) if f[0] == name]
    monkeypatch.setattr(discovery, "feeds", lambda *args: feeds)
    monkeypatch.setattr(discovery, "cache", discovery.OrderedDict())
    seen = []

    def respond(request):
        if request.url.host != "r.jina.ai":
            return httpx.Response(429)
        seen.append(str(request.url))
        assert "authorization" not in request.headers
        return httpx.Response(
            200,
            text='<tr><td><a href="https://job-boards.greenhouse.io/adyen/jobs/123456"><p>Data Analyst</p><p>Amsterdam</p></a></td></tr>',
        )

    client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **opts: client(**opts, transport=httpx.MockTransport(respond)),
    )
    rows, err = asyncio.run(discovery.collect("Analyst", "NL", [], False))[0]
    assert err is None and rows[0]["provider"] == "Jina Reader"
    assert rows[0]["country"] == "NL"
    assert seen == ["https://r.jina.ai/https://job-boards.greenhouse.io/adyen"]
    assert reader.limited(httpx.Response(200, json={"error": "quota exceeded"}))
