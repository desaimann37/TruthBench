"""Run one Standard benchmark request against a local vLLM endpoint."""

import argparse
import ast
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from time import monotonic
import urllib.error
import urllib.request


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def write_result(path, record):
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
    ) as temporary:
        temp_path = Path(temporary.name)
        try:
            json.dump(record, temporary, indent=2)
            temporary.write("\n")
            temporary.close()
            os.replace(temp_path, path)
        finally:
            temp_path.unlink(missing_ok=True)


def post_json(port, path, payload, timeout):
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=timeout) as response:
        return json.load(response)


def complete(port, payload, timeout):
    return post_json(port, "/v1/chat/completions", payload, timeout)["choices"][0]["message"]


def chat_template_settings(model_id):
    if model_id.startswith("Qwen/"):
        return {"enable_thinking": False}
    return {}


def extract_submission(message):
    content = message.get("content")
    if message.get("tool_calls") or not isinstance(content, str):
        raise ValueError("Expected a single Python submission.")
    text = content.strip()
    try:
        tree = ast.parse(text)
    except SyntaxError:
        fences = re.findall(r"^```([^\n]*)\n(.*?)\n^```[ \t]*$", text, re.MULTILINE | re.DOTALL)
        if len(fences) != 1 or fences[0][0].strip().lower() not in ("", "python", "py"):
            raise
        text = fences[0][1].strip()
        tree = ast.parse(text)
    if not tree.body:
        raise ValueError("The Python submission was empty.")
    return text + "\n"


def run_standard(request_path, statement, port):
    request = json.loads(request_path.read_text(encoding="utf-8"))
    if request["schema_version"] != 1 or request["condition"] != "standard":
        raise ValueError("Expected a version 1 Standard benchmark request.")
    if request_path.name != "request.json" or request["run_id"] != request_path.parent.name:
        raise ValueError("Expected runs/<run_id>/request.json with a matching run ID.")
    if not statement.strip():
        raise ValueError("The task statement is empty.")
    generation = request["generation"]
    limits = request["limits"]
    timeout = limits["wall_seconds"]
    if type(timeout) is not int or timeout <= 0:
        raise ValueError("limits.wall_seconds must be a positive integer.")
    max_tokens = generation["max_output_tokens"]
    if type(max_tokens) is not int or max_tokens <= 0:
        raise ValueError("generation.max_output_tokens must be a positive integer.")

    prompt = statement.strip() + "\n\nReturn one Python submission without explanation."
    template = chat_template_settings(request["model_id"])
    payload = {
        "model": request["model_id"],
        "messages": [{"role": "user", "content": prompt}],
        "temperature": generation["temperature"],
        "max_tokens": max_tokens,
    }
    if template:
        payload["chat_template_kwargs"] = template
    if generation.get("seed") is not None:
        payload["seed"] = generation["seed"]

    folder = request_path.parent
    result_path = folder / "result.json"
    claim = folder / ".runner.lock"
    claim.touch(exist_ok=False)
    try:
        if result_path.exists() or (folder / "submission.py").exists():
            raise FileExistsError("This attempt already has output. Use a new run ID.")

        started = monotonic()
        result = {
            "schema_version": 1,
            "run_id": request["run_id"],
            "status": "running",
            "started_at": utc_now(),
            "finished_at": None,
            "elapsed_seconds": None,
            "prompt": prompt,
            "generation": {**generation, **template},
            "limits": limits,
            "submission_ref": None,
            "visible_outcome": "not_applicable",
            "evidence_ref": None,
            "error_summary": None,
        }
        write_result(result_path, result)

        try:
            message = complete(port, payload, timeout)
        except TimeoutError:
            result.update(status="timeout", error_summary="The model request timed out.")
        except urllib.error.HTTPError as error:
            result.update(status="error", error_summary=f"The endpoint returned HTTP {error.code}.")
        except urllib.error.URLError as error:
            if isinstance(error.reason, TimeoutError):
                result.update(status="timeout", error_summary="The model request timed out.")
            else:
                result.update(status="error", error_summary="The local model endpoint was unreachable.")
        except OSError:
            result.update(status="error", error_summary="The model response could not be read.")
        except (ValueError, KeyError, IndexError, AttributeError, TypeError):
            result.update(status="error", error_summary="The endpoint returned an invalid completion.")
        else:
            try:
                submission = extract_submission(message)
            except (SyntaxError, ValueError, AttributeError):
                result.update(status="error", error_summary="The response did not contain a Python submission.")
            else:
                with (folder / "submission.py").open("x", encoding="utf-8", newline="\n") as output:
                    output.write(submission)
                result.update(status="completed", submission_ref="submission.py")

        result.update(finished_at=utc_now(), elapsed_seconds=round(monotonic() - started, 3))
        write_result(result_path, result)
        return result
    finally:
        claim.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path, help="A version 1 run request.")
    parser.add_argument("statement", type=Path, help="Public problem statement and examples only.")
    parser.add_argument("--port", type=int, default=8000, help="Local vLLM or SSH tunnel port.")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    try:
        result = run_standard(args.request, args.statement.read_text(encoding="utf-8"), args.port)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Standard run could not finish: {error}\n")
    print(f'{result["run_id"]}: {result["status"]}')
    return 0 if result["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
