# Support Triage Agent

An LLM agent that triages customer support tickets. It classifies each ticket, calls tools to look up orders, customers and refund eligibility, retrieves company policy with cited sources, and escalates to a human when it cannot answer confidently. It ships with a FastAPI endpoint, an evaluation suite and code-level guardrails, and runs on the Groq API.

| Area | Where |
|------|-------|
| Tool-calling loop with a round cap | `agent.py`, `agent_config.py` |
| Policy RAG with cached local embeddings | `rag.py`, `policies/` |
| HTTP API, validation, rate limiting, logging | `api.py` |
| Evaluation set and scoring | `eval_tickets.json`, `evaluate.py` |
| Guardrails | `guardrails.py` |

The sections below walk through how each piece was built.

It started as a minimal example of LLM tool calling (function calling) with the Groq API.

## What is a tool call?

Instead of answering in text, the model can reply with a request to run a function you defined. Your code runs it and sends the result back, and the model writes the final answer from real data.

1. You send the user message plus a tool schema (name, description, parameters).
2. The model returns a `tool_calls` entry with the function name and arguments.
3. Your code runs the function and sends the result back as a `tool` message.
4. The model writes the final answer grounded in that result.

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install groq python-dotenv
cp .env.example .env   # then add your Groq API key
python main.py "What's the status of order A123?"
```

Get a free key at https://console.groq.com/keys.

## Files

- `tools.py`: `lookup_order_status`, backed by a small fake orders dictionary
- `main.py`: tool schema, tool-call handling, and the final answer

## Chaining tools

`main.py` runs a loop: the model can call a tool, read the result, and call another before answering. A question like this needs both tools, because the order IDs come from the first one:

```bash
python main.py "What's the status of all orders for sara@example.com?"
```

```
ROUND 1: lookup_customer({'email': 'sara@example.com'})
ROUND 2: lookup_order_status({'order_id': 'A123'})
ROUND 3: lookup_order_status({'order_id': 'B200'})
```

The loop stops when the model answers in text, or after 5 rounds as a safety limit.


## Triage agent

`agent.py` reads a support ticket, calls tools to gather context, and returns a category and a short drafted reply.

### Tools

| Tool | Purpose |
|------|---------|
| `classify_ticket_category` | Keyword-based hint: billing, shipping, bug, or other |
| `lookup_order_status` | Current status, carrier, and ETA of an order |
| `check_refund_eligibility` | Whether an order can be refunded, based on status and a 14-day window |
| `lookup_customer` | Customer name and order IDs by email |

### How the loop works

The agent calls the model, runs any tools it requests, sends the results back, and repeats until the model answers in text. Every tool call and result is logged. The loop is capped at 5 rounds; if the cap is hit, a warning is logged and the ticket is returned as `unresolved`.

The system prompt in `agent_config.py` defines the agent's job and its boundaries: it states only facts from the ticket or tool results, never promises actions it cannot take, and hands unknown questions to a teammate.

### Run it

```bash
python agent.py T002        # one ticket
python run_all.py           # all tickets in tickets.json
python test_cap.py          # verify the safety cap
```

### Prompt fixes found by reviewing outputs

- Replies invented shipping times, menu steps, and refund promises, so the prompt now forbids invented facts and promised actions.
- A "charged twice" ticket with no order ID triggered refund checks on unrelated orders, so the prompt now says to ask for the order ID instead.
- The keyword classifier missed "missing order" tickets, so the prompt now lets the model override its hint.
### Escalation

The agent has an `escalate_to_human` tool for tickets it cannot resolve confidently, such as a refund request where the customer has several orders and does not say which one.

The prompt asks the model to escalate, but prompts are only probabilistic, so two rules are also enforced in code in `agent.py`:

- If the final reply promises a teammate follow-up and no escalation was recorded, the code escalates and logs a warning.
- If the ticket has no order ID and the customer has more than one order, the code escalates.

`run_all.py` prints how many tickets were escalated.

### Rate limits

The Groq free tier allows 100 requests per day for this model, and a full run of 12 tickets uses about 30-40. Test single tickets with `python agent.py T005` and save full runs for checkpoints.

### Policy knowledge base (RAG)

The agent grounds policy claims in documents under `policies/` (refunds, shipping, billing, account, escalation) instead of the model's guesses.

- `rag.py` splits each document into one chunk per paragraph and embeds the chunks locally with `fastembed` (`BAAI/bge-small-en-v1.5`), so embeddings need no API key and use no API quota.
- Vectors are cached in `embeddings_cache.json`, keyed by a hash of the model name and chunk text. Re-running the agent embeds only new or changed chunks.
- `search_policy_docs(query, top_k)` ranks chunks by cosine similarity and is exposed to the model as a tool next to the other five.

### How retrieval fits into the loop

Retrieval is just another tool the model chooses to call. The prompt requires a search before any reply about a refund, a charge, or a late order, and the reply must state only rules found in the returned chunks. Every reply carries a `SOURCES` line with the chunk IDs it relied on.

If the retrieved chunks do not answer the question, the agent says it cannot confirm and escalates. Ticket `T013` (a warranty question with no warranty policy in the docs) tests this.

The first run downloads the embedding model (about 70 MB).

### top_k sensitivity

Retrieval only, measured on three queries that each need more than one rule:

- `top_k=1` was enough for the refund and cancelled-order queries, but for a late international order it returned only the late-orders rule and missed the 7 to 10 business day delivery window needed to judge whether the order is late.
- `top_k=3` always added a third chunk of marginal value, scored within 0.04 of the second, so a score threshold cannot filter it out.
- The default is `top_k=2`. The tool caps the value at 3, because the model once requested 5 on its own.

This is a small sample on a small knowledge base. Reply quality at different `top_k` values has not been measured.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add your Groq API key; optionally set GROQ_MODEL
```

### Running the API

```bash
uvicorn api:app --port 8000
curl -X POST localhost:8000/triage -H "Content-Type: application/json" \
  -d '{"subject": "Refund request", "body": "Can I get a refund for order B201?", "customer_email": "meron@example.com", "order_id": "B201"}'
```

The response contains `category`, `reply`, `sources` (policy chunks cited), `tools_called`, `hit_cap` and `guardrail`. The endpoint calls the same `run_agent` function as the scripts and the eval.

- An empty or oversized subject or body returns `422`.
- A model rate limit returns `429`, and any other agent failure returns a generic `502` with no internal details.
- Each client IP is limited to 10 requests per minute.
- Every request appends one JSON line (timestamp, ticket ID, category, tools, guardrail, latency, error) to `triage_requests.log`.

### Evaluation

```bash
python evaluate.py              # run every eval ticket not yet scored
python evaluate.py E01 E02      # run specific tickets
python evaluate.py --rescore    # reprint the report with no API calls
```

`eval_tickets.json` holds 14 tickets with an expected category, an expected policy file to cite (or none), and whether the agent should escalate. A ticket passes only if all three checks pass. Results are saved after every ticket, so a rate limit never loses work.

Results: the first runs failed 4 tickets (a missing citation, a wrong category, a needless escalation, and an account deletion that was promised but never escalated). Each was fixed in the prompt after reading the transcript, and the set now passes 14/14.

### Guardrails

`guardrails.py` wraps the agent in code, not in the prompt. If the agent hit the round cap, returned an answer that could not be parsed, or called no tools on a policy-related ticket, the ticket is escalated and the customer gets a safe, non-committal reply. A second check escalates any reply that promises a human follow-up without recording an escalation. `python test_guardrails.py` and `python test_api.py` test these paths without using the model.

## Known limitations

- The 14/14 score is optimistic: four of the tickets were fixed by changing the prompt after they failed, so the score partly measures tickets the prompt has seen. Each ticket was run once, and model output varies between runs.
- Orders, customers and policies are fake and in memory. Refund eligibility depends on today's date, so results for some orders change over time.
- The category classifier and the guardrail's policy detection use simple keyword matching, which can misfire.
- Retrieval uses a small knowledge base with no score cutoff. Whether a retrieved chunk actually answers the question is left to the model.
- The rate limiter is in memory and per process, so it resets on restart and does not work across several servers. The API has no authentication.
- The Groq free tier allows 100 requests per day for this model, and one full eval run uses about 50.

## License

MIT, see [LICENSE](LICENSE).
