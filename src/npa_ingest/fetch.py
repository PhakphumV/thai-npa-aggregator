"""Polite HTTP: one identifiable User-Agent, one request per second per host."""
from __future__ import annotations

import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable, Protocol
from urllib.parse import urlsplit

USER_AGENT = (
    "thai-npa-aggregator/0.1 "
    "(+https://github.com/PhakphumV/thai-npa-aggregator; "
    "contact: phakphum.visetnut@gmail.com)"
)

MIN_INTERVAL_SECONDS = 1.0


class Throttle:
    """Minimum spacing between requests to the same host.

    Spacing is per host, so two sources never wait on each other. The clock and
    sleep function are injectable so tests can assert the spacing without waiting.
    """

    def __init__(
        self,
        min_interval: float = MIN_INTERVAL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if min_interval <= 0:
            raise ValueError("min_interval must be positive")
        self.min_interval = float(min_interval)
        self._clock = clock
        self._sleep = sleep
        self._last: dict[str, float] = {}

    def wait(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            elapsed = self._clock() - last
            if elapsed < self.min_interval:
                self._sleep(self.min_interval - elapsed)
        self._last[host] = self._clock()


@dataclass(frozen=True)
class HttpResponse:
    status: int
    text: str
    url: str


class Transport(Protocol):
    """Anything that can GET a URL and hand back text."""

    def get(self, url: str) -> HttpResponse: ...


class HttpClient:
    """Default transport: throttled, identifiable, no retries of its own.

    Retry and circuit breaking belong to the runner (PRD S-3), not here.
    """

    def __init__(
        self,
        throttle: Throttle | None = None,
        user_agent: str = USER_AGENT,
        timeout: float = 30.0,
    ) -> None:
        if throttle is None:
            raise ValueError("an HTTP client must be given a throttle; unthrottled collection is not allowed")
        self.throttle = throttle
        self.user_agent = user_agent
        self.timeout = timeout

    def get(self, url: str) -> HttpResponse:
        self.throttle.wait(urlsplit(url).hostname or "")
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": self.user_agent,
                "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "th-TH,th;q=0.9,en;q=0.8",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:  # noqa: S310 - scheme is fixed by adapters
                return HttpResponse(status=response.status, text=response.read().decode("utf-8", "replace"), url=url)
        except urllib.error.HTTPError as exc:
            raise TransportError(f"HTTP {exc.code} for {url}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise TransportError(f"transport failure for {url}: {exc}") from exc


class TransportError(RuntimeError):
    """A page could not be fetched; the caller decides whether that is fatal."""
