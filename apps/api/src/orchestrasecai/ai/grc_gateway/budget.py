"""Atomic daily budget accounting. Redis failures block inference."""

import asyncio
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Protocol
from uuid import UUID, uuid4

from redis.asyncio import Redis
from redis.exceptions import RedisError


class BudgetExceeded(RuntimeError):
    """The next provider attempt falls outside the tenant's budget."""


class BudgetUnavailable(RuntimeError):
    """Usage accounting is unreachable. No provider attempt is made."""


@dataclass(frozen=True, slots=True)
class TokenUsage:
    input_tokens: int
    output_tokens: int

    @property
    def total(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass(frozen=True, slots=True)
class Reservation:
    key: str
    field: str
    tokens: int
    cost_microusd: int


@dataclass(frozen=True, slots=True)
class DailyUsage:
    day: date
    charged_tokens: int
    charged_cost_microusd: int
    provider_attempts: int
    provider_reported_attempts: int
    provider_reported_input_tokens: int
    provider_reported_output_tokens: int


class Budget(Protocol):
    async def reserve(
        self,
        org_id: UUID,
        *,
        tokens: int,
        cost_microusd: int,
        token_limit: int,
        cost_limit_microusd: int,
    ) -> Reservation: ...

    async def settle(
        self, reservation: Reservation, *, usage: TokenUsage, cost_microusd: int
    ) -> None: ...


_RESERVE = """
local tokens = tonumber(redis.call('HGET', KEYS[1], 'charged_tokens') or '0')
local cost = tonumber(redis.call('HGET', KEYS[1], 'charged_cost_microusd') or '0')
if tokens + tonumber(ARGV[1]) > tonumber(ARGV[3])
   or cost + tonumber(ARGV[2]) > tonumber(ARGV[4]) then
    return 0
end
redis.call('HINCRBY', KEYS[1], 'charged_tokens', ARGV[1])
redis.call('HINCRBY', KEYS[1], 'charged_cost_microusd', ARGV[2])
redis.call('HINCRBY', KEYS[1], 'provider_attempts', 1)
redis.call('HSET', KEYS[1], ARGV[5], 1)
redis.call('EXPIRE', KEYS[1], 259200)
return 1
"""

_SETTLE = """
if redis.call('HDEL', KEYS[1], ARGV[1]) == 0 then
    return 0
end
redis.call('HINCRBY', KEYS[1], 'charged_tokens', ARGV[2])
redis.call('HINCRBY', KEYS[1], 'charged_cost_microusd', ARGV[3])
redis.call('HINCRBY', KEYS[1], 'provider_reported_attempts', 1)
redis.call('HINCRBY', KEYS[1], 'provider_reported_input_tokens', ARGV[4])
redis.call('HINCRBY', KEYS[1], 'provider_reported_output_tokens', ARGV[5])
return 1
"""

_REDIS_TIMEOUT_SECONDS = 2

_USAGE_FIELDS = (
    "charged_tokens",
    "charged_cost_microusd",
    "provider_attempts",
    "provider_reported_attempts",
    "provider_reported_input_tokens",
    "provider_reported_output_tokens",
)


class RedisBudget:
    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    @staticmethod
    def key(org_id: UUID, today: date) -> str:
        return f"grc:ai:budget:{org_id}:{today.isoformat()}"

    async def reserve(
        self,
        org_id: UUID,
        *,
        tokens: int,
        cost_microusd: int,
        token_limit: int,
        cost_limit_microusd: int,
    ) -> Reservation:
        key = self.key(org_id, datetime.now(UTC).date())
        reservation = Reservation(key, f"attempt:{uuid4()}", tokens, cost_microusd)
        try:
            async with asyncio.timeout(_REDIS_TIMEOUT_SECONDS):
                accepted = await self.redis.eval(
                    _RESERVE,
                    1,
                    key,
                    tokens,
                    cost_microusd,
                    token_limit,
                    cost_limit_microusd,
                    reservation.field,
                )
        except (RedisError, OSError, TimeoutError):
            raise BudgetUnavailable("AI usage accounting is unavailable") from None
        if not accepted:
            raise BudgetExceeded("The organization's daily AI budget would be exceeded")
        return reservation

    async def settle(
        self, reservation: Reservation, *, usage: TokenUsage, cost_microusd: int
    ) -> None:
        try:
            async with asyncio.timeout(_REDIS_TIMEOUT_SECONDS):
                await self.redis.eval(
                    _SETTLE,
                    1,
                    reservation.key,
                    reservation.field,
                    usage.total - reservation.tokens,
                    cost_microusd - reservation.cost_microusd,
                    usage.input_tokens,
                    usage.output_tokens,
                )
        except (RedisError, OSError, TimeoutError):
            # The existing reservation remains charged when actual usage cannot be persisted.
            raise BudgetUnavailable("AI usage accounting is unavailable") from None

    async def usage(self, org_id: UUID) -> DailyUsage:
        today = datetime.now(UTC).date()
        try:
            async with asyncio.timeout(_REDIS_TIMEOUT_SECONDS):
                values = await self.redis.hmget(self.key(org_id, today), *_USAGE_FIELDS)
        except (RedisError, OSError, TimeoutError):
            raise BudgetUnavailable("AI usage accounting is unavailable") from None
        return DailyUsage(today, *(int(value or 0) for value in values))
