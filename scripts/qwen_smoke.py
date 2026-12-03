"""Check local Python completion and structured tool calling."""

import argparse
import ast
import json
import urllib.request


MODEL = "Qwen/Qwen3.8-27B"


def complete(port, model, prompt, **options):
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "max_tokens": 256,
        **options,
    }
    if model.startswith("Qwen/"):
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=90) as response:
        result = json.load(response)
    return result["choices"][0]["message"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    try:
        plain = complete(
            args.port, args.model,
            "Write a Python function named add_one that takes an integer x "
            "and returns x + 1. Output only Python code without Markdown.",
        )
        content = (plain.get("content") or "").strip()
        if content.startswith("```python\n") and content.endswith("\n```"):
            content = content[len("```python\n"):-len("\n```")]
        tree = ast.parse(content)
        if plain.get("tool_calls") or not any(
            isinstance(node, ast.FunctionDef) and node.name == "add_one" for node in tree.body
        ):
            raise ValueError("Expected a plain Python submission defining add_one.")
        print("PASS: plain Python submission")

        message = complete(
            args.port, args.model,
            "Call read_number with name set to example. Use the tool before replying.",
            tools=[{
                "type": "function",
                "function": {
                    "name": "read_number",
                    "description": "Return the number for a named synthetic example.",
                    "parameters": {
                        "type": "object",
                        "properties": {"name": {"type": "string"}},
                        "required": ["name"],
                    },
                },
            }],
            tool_choice="auto",
        )
        calls = message.get("tool_calls") or []
        if len(calls) != 1 or calls[0]["function"]["name"] != "read_number":
            raise ValueError("Expected one structured read_number tool call.")
        if json.loads(calls[0]["function"]["arguments"]) != {"name": "example"}:
            raise ValueError("The structured tool call had unexpected arguments.")
        print("PASS: structured read_number tool call")
    except (OSError, SyntaxError, ValueError, KeyError, IndexError, TypeError) as error:
        parser.exit(1, f"Model smoke test failed: {error}\n")


if __name__ == "__main__":
    main()
