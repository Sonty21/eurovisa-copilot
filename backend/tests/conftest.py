import pytest


@pytest.fixture(autouse=True)
def isolate_credentials(monkeypatch):
    for key in (
        "GEMINI_API_KEY",
        "DEEPSEEK_API_KEY",
        "OPENAI_API_KEY",
        "OPENAI_MODEL",
        "OPENAI_BASE_URL",
        "JINA_API_KEY",
        "REED_API_KEY",
        "JOOBLE_API_KEY",
        "RAPIDAPI_KEY",
        "STACK_API_KEY",
    ):
        monkeypatch.delenv(key, raising=False)
