import asyncio

import httpx
import pytest

from orchestrasecai.ai import client


def provider(handler):
    instance = client.LLMClient(transport=httpx.MockTransport(handler))
    instance.mock = False
    return instance


def reply(content):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


async def test_connect_failure_retries_once():
    calls = []

    def handle(request):
        calls.append(request)
        if len(calls) == 1:
            raise httpx.ConnectTimeout("temporarily down")
        return reply('{"ok":true}')

    assert await provider(handle).complete("system", "text") == {"ok": True}
    assert len(calls) == 2


@pytest.mark.parametrize(
    "result",
    [
        httpx.Response(302, headers={"location": "https://other.example/"}),
        httpx.Response(503),
        httpx.Response(200, json={"choices": []}),
        reply("secret"),
        reply("[]"),
        reply('{"value":NaN}'),
        reply(None),
        reply("x" * client.MAX_RESPONSE_BYTES),
        httpx.ReadTimeout("secret"),
    ],
)
async def test_invalid_response_never_replayed_or_exposed(result):
    calls = []

    def handle(request):
        calls.append(request)
        if isinstance(result, Exception):
            raise result
        return result

    with pytest.raises(client.ReportUnavailable) as error:
        await provider(handle).complete("system", "text")
    assert "secret" not in str(error.value)
    assert len(calls) == 1


async def test_total_deadline(monkeypatch):
    monkeypatch.setattr(client, "DEADLINE_SECONDS", 0.01)

    async def slow(request):
        await asyncio.sleep(1)
        return reply("{}")

    with pytest.raises(client.ReportUnavailable):
        await provider(slow).complete("system", "text")
