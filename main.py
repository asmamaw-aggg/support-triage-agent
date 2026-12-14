import json
import os

from dotenv import load_dotenv
from groq import Groq

from tools import lookup_order_status

load_dotenv()
client = Groq(api_key=os.environ["GROQ_API_KEY"])

MODEL = "openai/gpt-oss-120b"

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
    }
]

import sys

question = sys.argv[1] if len(sys.argv) > 1 else "What's the status of order A123?"
messages = [{"role": "user", "content": question}]

response = client.chat.completions.create(
    model=MODEL,
    messages=messages,
    tools=TOOLS,
    tool_choice="auto",
)

assistant_message = response.choices[0].message
print("STEP 1, model's tool request:")
print(assistant_message.tool_calls)

if assistant_message.tool_calls:
    messages.append(assistant_message)

    for call in assistant_message.tool_calls:
        args = json.loads(call.function.arguments)
        result = lookup_order_status(**args)
        messages.append(
            {
                "role": "tool",
                "tool_call_id": call.id,
                "content": json.dumps(result),
            }
        )

    final = client.chat.completions.create(model=MODEL, messages=messages, tools=TOOLS)
    print("\nSTEP 2, final answer:")
    print(final.choices[0].message.content)
else:
    print(assistant_message.content)