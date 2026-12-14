# Tool Calling Intro

A minimal example of LLM tool calling (function calling) with the Groq API.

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