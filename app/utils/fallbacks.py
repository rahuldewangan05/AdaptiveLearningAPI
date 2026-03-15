"""Circuit breaker and retry utilities for LLM calls."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from enum import Enum

import structlog

logger = structlog.get_logger()


class CircuitState(str, Enum):
    CLOSED = "closed"       # healthy, requests flow through
    OPEN = "open"           # tripped, requests are rejected
    HALF_OPEN = "half_open" # testing if the service has recovered


@dataclass
class CircuitBreaker:
    """Simple circuit breaker for external service calls (LLM APIs, etc.)."""

    failure_threshold: int = 5
    recovery_timeout: float = 30.0  # seconds before trying again
    _state: CircuitState = field(default=CircuitState.CLOSED, init=False)
    _failure_count: int = field(default=0, init=False)
    _last_failure_time: float = field(default=0.0, init=False)

    @property
    def state(self) -> CircuitState:
        if self._state == CircuitState.OPEN:
            if time.monotonic() - self._last_failure_time >= self.recovery_timeout:
                self._state = CircuitState.HALF_OPEN
        return self._state

    def record_success(self) -> None:
        self._failure_count = 0
        self._state = CircuitState.CLOSED

    def record_failure(self) -> None:
        self._failure_count += 1
        self._last_failure_time = time.monotonic()
        if self._failure_count >= self.failure_threshold:
            self._state = CircuitState.OPEN
            logger.warning(
                "Circuit breaker opened",
                failures=self._failure_count,
                threshold=self.failure_threshold,
            )

    @property
    def is_available(self) -> bool:
        return self.state != CircuitState.OPEN


@dataclass
class FallbackStrategy:
    name: str
    timeout: float

    async def generate(self, *args, **kwargs) -> dict:
        raise NotImplementedError


async def execute_with_timeout(coro, timeout: float):
    """Run a coroutine with a hard timeout, raising TimeoutError on expiry."""
    return await asyncio.wait_for(coro, timeout=timeout)
