import json
import os
import sys

from dotenv import load_dotenv
from groq import Groq

from tools import lookup_customer, lookup_order_status

load_dotenv()
client = Groq(api_key=os.environ["GROQ_API_KEY"])

MODEL = "openai/gpt-oss-120b"
MAX_ROUNDS = 5

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "lookup_order_status",
            "description": "Look up the current shipping status of an order by its ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "The order ID, for example A123.",
                    }
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_customer",
            "description": "Look up a customer by email address and return their name and order IDs.",
            "parameters": {
                "type": "object",
                "properties": {
                    "email": {
                        "type": "string",
                        "description": "The customer's email address.",
                    }
                },
                "required": ["email"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "escalate_to_human",
            "description": "Hand the ticket to a human agent when you cannot resolve it confidently with the other tools.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "description": "One short sentence explaining why a human is needed.",
                    }
                },
                "required": ["reason"],
            },
        },
    },
]

FUNCTIONS = {
    "lookup_order_status": lookup_order_status,
    "lookup_customer": lookup_customer,
    "escalate_to_human": escalate_to_human,
}

question = sys.argv[1] if len(sys.argv) > 1 else "What's the status of order A123?"
messages = [{"role": "user", "content": question}]

for round_number in range(1, MAX_ROUNDS + 1):
    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        tools=TOOLS,
        tool_choice="auto",
    )
    message = response.choices[0].message

    if not message.tool_calls:
        print("\nFINAL ANSWER:")
        print(message.content)
        break

    messages.append(message)
    for call in message.tool_calls:
        args = json.loads(call.function.arguments)
        print(f"ROUND {round_number}: {call.function.name}({args})")
        function = FUNCTIONS.get(call.function.name)
        if function is None:
            result = {"error": f"Unknown tool: {call.function.name}"}
        else:
            result = function(**args)
        messages.append(
            {
                "role": "tool",
                "tool_call_id": call.id,
                "content": json.dumps(result),
            }
        )
else:
    print("Stopped: too many tool rounds.")