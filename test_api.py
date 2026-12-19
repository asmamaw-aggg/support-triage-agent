import logging
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

import api

logging.disable(logging.CRITICAL)
api.REQUEST_LOG = Path(tempfile.mkdtemp()) / "requests.log"
client = TestClient(api.app)
GOOD = {"subject": "Hello", "body": "Where is my order?"}


def fake_ok(ticket):
    return {"id": ticket["id"], "category": "shipping", "reply": "ok", "sources": [],
            "tools_called": ["classify_ticket_category"], "hit_cap": False, "guardrail": None}


def fake_fail(ticket):
    raise RuntimeError("tool exploded")


api.run_agent = fake_ok
assert client.post("/triage", json={"subject": "", "body": ""}).status_code == 422
assert client.post("/triage", json={}).status_code == 422
assert client.post("/triage", json=GOOD).status_code == 200

api.run_agent = fake_fail
response = client.post("/triage", json=GOOD)
assert response.status_code == 502 and "tool exploded" not in response.text

api.run_agent = fake_ok
api._hits.clear()
api.RATE_LIMIT = 3
codes = [client.post("/triage", json=GOOD).status_code for _ in range(4)]
assert codes == [200, 200, 200, 429], codes

print("4 API tests passed")
