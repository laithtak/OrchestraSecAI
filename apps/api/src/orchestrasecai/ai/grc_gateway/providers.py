"""Bounded provider wire adapters. Endpoints and secrets come from deployment policy."""

import asyncio
import json
import os
from dataclasses import dataclass
from typing import Any

import httpx

from .budget import TokenUsage
from .policy import ProviderConfig, ProviderKind

MAX_PROVIDER_RESPONSE_BYTES = 256_000
MAX_REPORTED_TOKENS = 5_000_000
RETRY_STATUS_CODES = {429, 502, 503, 504}


class ProviderUnavailable(RuntimeError):
    """Provider was unavailable without returning an acceptable completion."""

    def __init__(self, *, retryable: bool = False) -> None:
        super().__init__("Configured AI provider is unavailable")
        self.retryable = retryable


class InvalidProviderOutput(RuntimeError):
    """The provider returned unsupported or invalid structured content."""


@dataclass(frozen=True, slots=True)
class ProviderResult:
    text: str
    usage: TokenUsage | None
    reported_model: str | None = None


@dataclass(frozen=True, slots=True)
class InferenceRequest:
    system: str
    user: str
    max_output_tokens: int


def _reported_usage(usage: Any, input_field: str, output_field: str) -> TokenUsage | None:
    if not isinstance(usage, dict):
        return None
    input_tokens, output_tokens = usage.get(input_field), usage.get(output_field)
    if (
        type(input_tokens) is not int
        or type(output_tokens) is not int
        or not 0 <= input_tokens <= MAX_REPORTED_TOKENS
        or not 0 <= output_tokens <= MAX_REPORTED_TOKENS
        or not input_tokens + output_tokens
    ):
        return None
    return TokenUsage(input_tokens, output_tokens)


def _reported_model(payload: dict) -> str | None:
    model = payload.get("model")
    if isinstance(model, str) and 0 < len(model) <= 160 and model.isprintable():
        return model
    return None


def _decode_response(kind: ProviderKind, payload: dict) -> ProviderResult:
    try:
        if kind is ProviderKind.ANTHROPIC:
            if payload["stop_reason"] != "end_turn":
                raise InvalidProviderOutput("Provider completion did not finish normally")
            blocks = payload["content"]
            if not isinstance(blocks, list) or not all(block["type"] == "text" for block in blocks):
                raise InvalidProviderOutput("Provider completion must contain only text")
            output = "".join(block["text"] for block in blocks)
            usage = _reported_usage(payload.get("usage"), "input_tokens", "output_tokens")
            if usage is not None:
                reported = payload["usage"]
                creation = reported.get("cache_creation_input_tokens", 0)
                read = reported.get("cache_read_input_tokens", 0)
                if (
                    type(creation) is int
                    and 0 <= creation <= MAX_REPORTED_TOKENS
                    and type(read) is int
                    and 0 <= read <= MAX_REPORTED_TOKENS
                ):
                    usage = TokenUsage(usage.input_tokens + creation + read, usage.output_tokens)
                else:
                    usage = None
        else:
            (choice,) = payload["choices"]
            if choice["finish_reason"] != "stop":
                raise InvalidProviderOutput("Provider completion did not finish normally")
            message = choice["message"]
            if (
                message.get("role", "assistant") != "assistant"
                or message.get("tool_calls") is not None
                or message.get("refusal") is not None
            ):
                raise InvalidProviderOutput("Provider completion must contain only text")
            output = message["content"]
            usage = _reported_usage(payload.get("usage"), "prompt_tokens", "completion_tokens")
    except (AttributeError, KeyError, TypeError, ValueError):
        raise InvalidProviderOutput("Provider completion has an invalid envelope") from None

    if not isinstance(output, str) or not output:
        raise InvalidProviderOutput("Provider completion must contain nonempty text")
    return ProviderResult(output, usage, _reported_model(payload))


class HttpProviders:
    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.transport = transport

    @staticmethod
    def _headers(config: ProviderConfig) -> dict[str, str]:
        headers = {"accept": "application/json", "accept-encoding": "identity"}
        if config.secret_env:
            value = os.environ.get(config.secret_env)
            if (
                not value
                or len(value) > 8192
                or not value.isascii()
                or any(not 33 <= ord(char) <= 126 for char in value)
            ):
                raise ProviderUnavailable()
            if config.kind is ProviderKind.ANTHROPIC:
                headers["x-api-key"] = value
                headers["anthropic-version"] = "2023-06-01"
            else:
                headers["authorization"] = f"Bearer {value}"
        return headers

    @staticmethod
    def _endpoint(config: ProviderConfig, resource: str) -> str:
        if config.base_url is None:
            raise ProviderUnavailable()
        return f"{config.base_url.rstrip('/')}/{resource}"

    def _client(self, timeout: float) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=self.transport,
            trust_env=False,
            follow_redirects=False,
            timeout=httpx.Timeout(timeout, connect=min(3.0, timeout)),
        )

    async def generate(self, config: ProviderConfig, request: InferenceRequest) -> ProviderResult:
        messages = [{"role": "user", "content": request.user}]
        if config.kind is ProviderKind.ANTHROPIC:
            endpoint = self._endpoint(config, "messages")
            payload = {
                "model": config.model,
                "system": request.system,
                "messages": messages,
                "max_tokens": request.max_output_tokens,
            }
        else:
            endpoint = self._endpoint(config, "chat/completions")
            messages.insert(0, {"role": "system", "content": request.system})
            payload = {
                "model": config.model,
                "messages": messages,
                "max_tokens": request.max_output_tokens,
                "response_format": {"type": "json_object"},
                "stream": False,
            }
        try:
            async with (
                asyncio.timeout(12),
                self._client(12) as client,
                client.stream(
                    "POST", endpoint, json=payload, headers=self._headers(config)
                ) as response,
            ):
                if response.status_code != 200:
                    raise ProviderUnavailable(retryable=response.status_code in RETRY_STATUS_CODES)
                if response.headers.get("content-encoding", "identity").lower() != "identity":
                    raise InvalidProviderOutput("Unsupported provider response encoding")
                data = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=16384):
                    if len(data) + len(chunk) > MAX_PROVIDER_RESPONSE_BYTES:
                        raise InvalidProviderOutput("Provider response exceeded the byte limit")
                    data.extend(chunk)
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout):
            raise ProviderUnavailable(retryable=True) from None
        except (httpx.HTTPError, OSError):
            # A request may have been accepted on a read timeout. Keep its reservation and
            # avoid a same-provider retry in this case.
            raise ProviderUnavailable() from None
        try:
            envelope = json.loads(data)
        except (ValueError, RecursionError):
            raise InvalidProviderOutput("Provider response is not valid JSON") from None
        if not isinstance(envelope, dict):
            raise InvalidProviderOutput("Provider response must be a JSON object")
        return _decode_response(config.kind, envelope)

    async def is_healthy(self, config: ProviderConfig) -> bool:
        if config.kind is ProviderKind.MOCK:
            return True
        endpoint = self._endpoint(config, "models")
        params = {"limit": 1} if config.kind is ProviderKind.ANTHROPIC else None
        try:
            async with (
                asyncio.timeout(3),
                self._client(3) as client,
                client.stream(
                    "GET", endpoint, headers=self._headers(config), params=params
                ) as response,
            ):
                return response.status_code == 200
        except (ProviderUnavailable, httpx.HTTPError, OSError):
            return False
