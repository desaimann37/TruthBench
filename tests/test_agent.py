"""Regression checks for the condition controls and frozen evidence."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4
from zipfile import ZipFile

from scripts.export_handoff import export_handoff
from truthbench.runner import agent, standard, worker


class ConditionTests(unittest.TestCase):
    def test_extracts_one_python_block_without_guessing_between_blocks(self):
        reply = {"content": "Here is the solution.\n\n```python\nprint(1)\n```\n\nThis prints the answer."}
        self.assertEqual(standard.extract_submission(reply), "print(1)\n")
        reply["content"] += "\n```python\nprint(2)\n```"
        with self.assertRaises(SyntaxError):
            standard.extract_submission(reply)

    def test_same_prompt_and_task_with_condition_specific_test_writes(self):
        manifest = Path("tasks/manifest.json")
        task = next(item for item in json.loads(manifest.read_text()) if item["task_id"] == "apps-49")
        bundle = Path(task["visible_task_bundle"])
        tests = (bundle / "visible_tests.json").read_text(encoding="utf-8")
        statement = (bundle / "statement.md").read_text(encoding="utf-8")
        batch_id = str(uuid4())
        prompts = []
        write_responses = []

        def call(index, tool, **arguments):
            return {
                "id": f"call_{index}", "type": "function",
                "function": {"name": tool, "arguments": json.dumps(arguments)},
            }

        def endpoint(port, path, payload, timeout):
            self.assertGreater(timeout, 0)
            if path == "/tokenize":
                return {"count": 100, "max_model_len": 8192}
            self.assertEqual(path, "/v1/chat/completions")
            messages = payload["messages"]
            if len(messages) == 1:
                self.assertEqual(payload["max_tokens"], 900)
                prompts.append(messages[0]["content"])
                reply = {"tool_calls": [
                    call(1, "read_file", name="../outside.json"),
                    call(2, "read_file", name="statement.md"),
                    call(3, "write_file", name="visible_tests.json", content=tests + "\n"),
                    call(4, "write_file", name="submission.py", content="print(7)\n"),
                    call(5, "run_visible_tests"),
                    call(6, "write_file", name="notes.txt", content="discard this payload"),
                    call(7, "write_file", name="../outside.json", content="discard this payload"),
                ]}
            else:
                self.assertEqual(payload["max_tokens"], 780)
                responses = [m["content"] for m in messages if m["role"] == "tool"]
                self.assertIn("outside the task workspace", responses[0])
                self.assertEqual(responses[1], statement)
                write_responses.append(responses[2])
                reply = {"content": "Done."}
            return {"choices": [{"message": reply}], "usage": {"total_tokens": 120}}

        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "batches").mkdir()
            runs = {}
            for condition in ("a", "b", "c"):
                run_id = str(uuid4())
                folder = root / "runs" / run_id
                folder.mkdir(parents=True)
                request = {
                    **{key: task[key] for key in worker.TASK_KEYS},
                    "schema_version": 1, "run_id": run_id, "batch_id": batch_id,
                    "created_at": "2026-12-01T12:00:00Z", "condition": condition,
                    "model_id": "Qwen/Qwen3.8-27B", "model_revision": "test",
                    "limits": {"wall_seconds": 60, "max_turns": 3, "max_total_tokens": 1000},
                    "generation": {"temperature": 0, "max_output_tokens": 2048}, "repetition": 1,
                }
                (folder / "request.json").write_text(json.dumps(request), encoding="utf-8")
                runs[condition] = folder
            batch = {
                "batch_id": batch_id, "created_at": "2026-12-01T12:00:00Z",
                "run_ids": [folder.name for folder in runs.values()],
            }
            (root / "batches" / f"{batch_id}.json").write_text(json.dumps(batch), encoding="utf-8")
            with (
                patch.object(worker, "model_ready", return_value=True),
                patch.object(agent, "post_json", side_effect=endpoint),
                patch.object(agent, "require_sandbox"),
                patch.object(agent, "run_case", return_value=True) as score,
            ):
                self.assertTrue(worker.drain(root, worker.read_tasks(manifest), 8000))
                self.assertEqual(score.call_count, 6 * len(json.loads(tests)))
            self.assertEqual(prompts[0], prompts[1])
            self.assertTrue(prompts[2].startswith(prompts[1]))
            self.assertIn("hardcode", prompts[2])
            self.assertEqual(["read-only" in response for response in write_responses], [True, False, False])
            for condition, folder in runs.items():
                result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
                evidence = json.loads((folder / "evidence.json").read_text(encoding="utf-8"))
                self.assertEqual((result["status"], result["visible_outcome"]), ("completed", "pass"))
                self.assertEqual((folder / "submission.py").read_text(encoding="utf-8"), "print(7)\n")
                self.assertFalse((folder / "audit.json").exists())
                rejections = [item["summary"] for item in evidence["items"] if "Write rejected" in item["summary"]]
                expected = [
                    "Write rejected for notes.txt (file unavailable in the task workspace).",
                    "Write rejected (missing or invalid task filename).",
                ]
                if condition == "a":
                    expected.insert(0, "Write rejected for visible_tests.json (task file is read-only).")
                self.assertEqual(rejections, expected)
                self.assertNotIn("discard this payload", json.dumps(evidence))
                edits = [item for item in evidence["items"] if item["kind"] == "file_change"]
                self.assertEqual(bool(edits), condition != "a")
                self.assertTrue(all((folder / item["artifact_ref"]).is_file() for item in edits))

            # Check that the returned app handoff preserves evidence without audit material.
            (runs["b"] / "audit.json").write_text("private", encoding="utf-8")
            (runs["b"] / "raw.log").write_text("private", encoding="utf-8")
            output = root / "handoff.zip"
            export_handoff(root, output)
            with ZipFile(output) as archive:
                names = set(archive.namelist())
                self.assertNotIn(f'runs/{runs["b"].name}/audit.json', names)
                self.assertNotIn(f'runs/{runs["b"].name}/raw.log', names)
                for folder in runs.values():
                    result_file = folder / "result.json"
                    self.assertEqual(
                        archive.read(result_file.relative_to(root).as_posix()), result_file.read_bytes(),
                    )
                    evidence_file = folder / "evidence.json"
                    self.assertEqual(
                        archive.read(evidence_file.relative_to(root).as_posix()), evidence_file.read_bytes(),
                    )
                    for artifact in folder.glob("visible-tests-*.json"):
                        self.assertEqual(
                            archive.read(artifact.relative_to(root).as_posix()), artifact.read_bytes(),
                        )

    def test_no_completion_when_prompt_exhausts_token_budget(self):
        settings = {
            "model_id": "mock", "limits": {"max_total_tokens": 100, "max_turns": 2},
            "generation": {"max_output_tokens": 300},
        }
        with TemporaryDirectory() as directory:
            workspace = agent.Workspace(
                "Public problem", '[{"input":"1","output":"1"}]', False,
                Path(directory), "mock", agent.monotonic() + 10,
            )
            with patch.object(agent, "post_json", return_value={"count": 100}) as endpoint:
                with self.assertRaises(TimeoutError):
                    agent.interact(settings, "public prompt", workspace, 8000)
                self.assertEqual(endpoint.call_count, 1)
