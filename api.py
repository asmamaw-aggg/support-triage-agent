import logging

from fastapi import FastAPI, HTTPException
from groq import RateLimitError
from pydantic import BaseModel, field_validator

from agent import run_agent

log = logging.getLogger("triage.api")
app = FastAPI(title="Support Triage Agent")

MAX_TEXT_LENGTH = 4000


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
def triage(ticket: TicketIn):
    try:
        return run_agent(ticket.model_dump())
    except RateLimitError:
        raise HTTPException(status_code=429, detail="Model rate limit reached, try again later.")
    except Exception:
        log.exception("triage failed for ticket %s", ticket.id)
        raise HTTPException(
            status_code=502,
            detail="Triage failed. Please retry or send this ticket to a human agent.",
        )
