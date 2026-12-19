import json
from collections import defaultdict, deque
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from groq import RateLimitError
from pydantic import BaseModel, field_validator

from agent import run_agent

log = logging.getLogger("triage.api")
app = FastAPI(title="Support Triage Agent")

MAX_TEXT_LENGTH = 4000
REQUEST_LOG = Path("triage_requests.log")
RATE_LIMIT = 10
RATE_WINDOW_SECONDS = 60
_hits: dict[str, deque] = defaultdict(deque)


def check_rate_limit(client_ip: str) -> None:
    now = time.time()
    window = _hits[client_ip]
    while window and now - window[0] > RATE_WINDOW_SECONDS:
        window.popleft()
    if len(window) >= RATE_LIMIT:
        raise HTTPException(status_code=429, detail="Too many requests, slow down.")
    window.append(now)


def log_request(ticket_id: str, started: float, result: dict | None, error: str | None = None) -> None:
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "ticket_id": ticket_id,
        "category": result["category"] if result else None,
        "tools_called": result["tools_called"] if result else [],
        "guardrail": result.get("guardrail") if result else None,
        "latency_s": round(time.time() - started, 2),
        "error": error,
    }
    with REQUEST_LOG.open("a") as f:
        f.write(json.dumps(entry) + "\n")


class TicketIn(BaseModel):
    id: str = "api"
    subject: str
    body: str
    customer_email: str = "unknown"
    order_id: str | None = None

    @field_validator("subject", "body")
    @classmethod
    def must_have_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be empty")
        if len(value) > MAX_TEXT_LENGTH:
            raise ValueError(f"must be at most {MAX_TEXT_LENGTH} characters")
        return value


@app.post("/triage")
def triage(ticket: TicketIn, request: Request):
    check_rate_limit(request.client.host if request.client else "unknown")
    started = time.time()
    try:
        result = run_agent(ticket.model_dump())
    except RateLimitError:
        log_request(ticket.id, started, None, "rate_limited")
        raise HTTPException(status_code=429, detail="Model rate limit reached, try again later.")
    except Exception:
        log.exception("triage failed for ticket %s", ticket.id)
        log_request(ticket.id, started, None, "agent_failure")
        raise HTTPException(
            status_code=502,
            detail="Triage failed. Please retry or send this ticket to a human agent.",
        )
    log_request(ticket.id, started, result)
    return result
