import asyncio
import json
from pathlib import Path
from typing import Any

import httpx
import yaml

from orchestrasecai.config import get_settings

MAX_RESPONSE_BYTES = 1_048_576
DEADLINE_SECONDS = 120


class ReportUnavailable(RuntimeError):
    """The caller can retain deterministic results without storing provider output."""


def _reject_constant(_: str):
    raise ValueError("Non-finite JSON number")


settings = get_settings()
PROMPTS_DIR = Path(__file__).parent / "prompts"


def load_prompt(name: str, version: str = "v1") -> dict:
    path = PROMPTS_DIR / name / f"{version}.yaml"
    with open(path) as f:
        return yaml.safe_load(f)


class LLMClient:
    def __init__(self, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.transport = transport
        self.base_url = settings.vllm_base_url.rstrip("/")
        self.model = settings.vllm_model
        self.mock = settings.mock_ai

    async def complete(self, system: str, user: str) -> dict[str, Any]:
        if self.mock:
            return self._mock_response(user)
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.2,
        }
        try:
            async with (
                asyncio.timeout(DEADLINE_SECONDS),
                httpx.AsyncClient(
                    transport=self.transport,
                    timeout=httpx.Timeout(90, connect=5),
                    trust_env=False,
                    follow_redirects=False,
                    headers={"Accept-Encoding": "identity"},
                ) as client,
            ):
                # Only retry connection establishment. Never replay a submitted request.
                try:
                    return await self._request(client, payload)
                except (httpx.ConnectError, httpx.ConnectTimeout):
                    await asyncio.sleep(0.25)
                    return await self._request(client, payload)
        except (
            httpx.HTTPError,
            TimeoutError,
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            RecursionError,
        ):
            raise ReportUnavailable("Report provider unavailable or invalid") from None

    async def _request(self, client: httpx.AsyncClient, payload: dict) -> dict:
        body = bytearray()
        async with client.stream(
            "POST", f"{self.base_url}/chat/completions", json=payload
        ) as response:
            if (
                response.status_code != 200
                or response.headers.get("content-encoding", "identity").lower() != "identity"
            ):
                raise ValueError
            async for chunk in response.aiter_bytes(chunk_size=8192):
                if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
                    raise ValueError
                body.extend(chunk)
        content = json.loads(body)["choices"][0]["message"]["content"]
        if not isinstance(content, str):
            raise TypeError
        result = json.loads(content, parse_constant=_reject_constant)
        if not isinstance(result, dict):
            raise TypeError
        return result

    def _mock_response(self, user: str) -> dict[str, Any]:
        if "prioritize" in user.lower() or "rank" in user.lower():
            return {"ranked_ids": [], "summary": "Mock prioritization complete."}
        if "executive" in user.lower():
            return {
                "executive_summary": "Mock executive summary: passive scan completed with findings requiring review.",
                "key_risks": ["Missing security headers", "Cookie configuration issues"],
            }
        if "technical" in user.lower():
            return {
                "technical_report": "Mock technical report with remediation steps based on evidence only.",
                "remediation_plan": [
                    "Review security headers",
                    "Harden cookie flags",
                    "Renew TLS certificates",
                ],
            }
        return {
            "explanations": [
                {
                    "risk_summary": "Mock AI explanation based on passive evidence.",
                    "remediation": ["Apply recommended security header", "Review configuration"],
                }
            ]
        }
