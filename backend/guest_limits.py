"""A small daily question allowance for guests (people using the demo without signing in).

Every guest question costs Gemini calls on our key, and the demo link is public.
So each visitor gets GUEST_DAILY_QUESTIONS a day, and all guests together get
GUEST_DAILY_TOTAL a day. The total is the real safety net: a script can fake
many visitors by changing its IP address, but it can't get past the total.

Counts are kept in memory, so they reset when the server restarts. That's fine
for a demo, and it means no database work on every question.
"""
import threading
from datetime import date

from fastapi import HTTPException, Request, status

import config


def client_ip(request: Request) -> str:
    """Best guess at the visitor's IP address.

    On Render, requests pass through Cloudflare first, which puts the real address
    in CF-Connecting-IP (and replaces any value the visitor sent). Locally there is
    no proxy, so we fall back to the address of the connection itself.
    """
    for header in ("cf-connecting-ip", "true-client-ip"):
        value = request.headers.get(header, "").strip()
        if value:
            return value
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class DailyAllowance:
    def __init__(self) -> None:
        self._lock = threading.Lock()   # requests can arrive at the same moment
        self._day = date.today()
        self._per_visitor: dict[str, int] = {}
        self._total = 0

    def reset(self) -> None:
        with self._lock:
            self._day = date.today()
            self._per_visitor.clear()
            self._total = 0

    def use(self, visitor: str) -> None:
        """Count one question for this visitor, or stop with 429 if the allowance is used up."""
        with self._lock:
            if date.today() != self._day:   # a new day: everyone starts again
                self._day = date.today()
                self._per_visitor.clear()
                self._total = 0

            if self._total >= config.GUEST_DAILY_TOTAL:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="The demo is very busy today. Sign in to keep asking, or come back tomorrow.",
                )
            used = self._per_visitor.get(visitor, 0)
            if used >= config.GUEST_DAILY_QUESTIONS:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=(
                        f"You've used today's {config.GUEST_DAILY_QUESTIONS} free demo questions. "
                        "Sign in to keep asking, or come back tomorrow."
                    ),
                )
            self._per_visitor[visitor] = used + 1
            self._total += 1


allowance = DailyAllowance()


def use_guest_question(request: Request) -> None:
    """Count one guest question for whoever sent this request."""
    allowance.use(client_ip(request))
