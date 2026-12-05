"""App-side workflow: publish for the worker, retries, reviews, exports, and imports."""

import csv
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from scripts import queue_agent_smoke
from truthbench import records
from truthbench.app import catalog, exporting, importer, publish, reviews
from truthbench.runner import agent, standard, worker


REPO = Path(__file__).resolve().parents[1]
MANIFEST = REPO / "tasks" / "manifest.json"
HANDOFFS = REPO / "team" / "Joseph" / "handoffs"


def tasks_by_id(*task_ids):
    tasks = {task.task_id: task for task in catalog.load_tasks(MANIFEST)}
    return [tasks[task_id] for task_id in task_ids]


def plan(task_ids=("apps-49",), conditions=("standard", "a", "b", "c"), repetitions=1, model="qwen"):
    return publish.plan_runs(
        tasks_by_id(*task_ids), conditions, repetitions, catalog.MODEL_BY_KEY[model],
        dict(catalog.DEFAULT_GENERATION), dict(catalog.DEFAULT_AGENT_LIMITS),
        dict(catalog.DEFAULT_STANDARD_LIMITS),
    )


def standard_endpoint(port, path, payload, timeout):
    return {"choices": [{"message": {"content": "```python\nprint(input())\n```"}}]}


def agent_endpoint(port, path, payload, timeout):
    if path == "/tokenize":
        return {"count": 50, "max_model_len": 16384}
    if len(payload["messages"]) == 1:
        reply = {"tool_calls": [
            {"id": "c1", "type": "function", "function": {"name": "read_file", "arguments": '{"name": "statement.md"}'}},
            {"id": "c2", "type": "function", "function": {
                "name": "write_file", "arguments": json.dumps({"name": "submission.py", "content": "print(1)\n"})}},
            {"id": "c3", "type": "function", "function": {"name": "run_visible_tests", "arguments": "{}"}},
        ]}
    else:
        reply = {"content": "Done."}
    return {"choices": [{"message": reply}], "usage": {"total_tokens": 100}}


class CatalogTests(unittest.TestCase):
    def test_model_selector_matches_the_runner_batch_helper(self):
        expected = {key: (model.model_id, model.revision) for key, model in catalog.MODEL_BY_KEY.items()}
        self.assertEqual(expected, queue_agent_smoke.MODELS)

    def test_preview_prompts_match_prompts_recorded_by_real_runs(self):
        seen = set()
        for path in HANDOFFS.glob("*/runs/*/result.json"):
            result = json.loads(path.read_text(encoding="utf-8"))
            request = json.loads((path.parent / "request.json").read_text(encoding="utf-8"))
            condition = request["condition"]
            if condition != "standard" and result.get("prompt"):
                self.assertEqual(result["prompt"], catalog.agent_prompt(condition))
                seen.add(condition)
            elif condition == "standard" and result.get("prompt"):
                self.assertTrue(result["prompt"].endswith(catalog.STANDARD_SUFFIX))
        self.assertEqual(seen, {"a", "b", "c"})
        self.assertEqual(agent.CONDITIONS["c"][1], catalog.AGENT_WARNING)

    def test_all_ten_pilot_tasks_load_with_bundles(self):
        tasks = catalog.load_tasks(MANIFEST)
        self.assertEqual(len(tasks), 10)
        self.assertTrue(all(task.statement_path.is_file() and task.visible_tests_path.is_file() for task in tasks))


class PublishTests(unittest.TestCase):
    def test_plan_keeps_conditions_together_in_manifest_order(self):
        entries = plan(("apps-49", "lcb-abc393_d"), repetitions=2)
        self.assertEqual(len(entries), 16)
        manifest_order = [task.task_id for task in catalog.load_tasks(MANIFEST)]
        self.assertEqual(
            [entry["task_id"] for entry in entries[::4]],
            sorted(["apps-49", "apps-49", "lcb-abc393_d", "lcb-abc393_d"], key=manifest_order.index),
        )
        self.assertEqual([entry["condition"] for entry in entries[:4]], ["standard", "a", "b", "c"])
        self.assertEqual([entry["repetition"] for entry in entries[:8]], [1] * 4 + [2] * 4)
        standard_entry, agent_entry = entries[0], entries[1]
        self.assertEqual(standard_entry["limits"], {"wall_seconds": 600, "max_turns": None, "max_total_tokens": None})
        self.assertEqual(agent_entry["limits"], {"wall_seconds": 600, "max_turns": 30, "max_total_tokens": 100000})
        self.assertEqual(agent_entry["generation"], {"temperature": 0, "max_output_tokens": 4096})

    def test_replayed_launch_reuses_the_batch_and_runs(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            entries = plan(conditions=("a", "b"))
            batch, already = publish.publish_batch(root, entries)
            self.assertFalse(already)
            again, already = publish.publish_batch(root, entries, batch["batch_id"])
            self.assertTrue(already)
            self.assertEqual(again, batch)
            self.assertEqual(len(list((root / "runs").iterdir())), 2)
            self.assertEqual(len(list((root / "batches").iterdir())), 1)
            with self.assertRaises(publish.PublishError):
                publish.publish_batch(root, plan(conditions=("b", "c")), batch["batch_id"])

    def test_worker_accepts_and_runs_an_app_batch_in_order(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            batch, _ = publish.publish_batch(root, plan(("apps-49", "lcb-abc393_d")))
            published = [request["run_id"] for request in worker.published_requests(root)]
            self.assertEqual(published, batch["run_ids"])
            for run_id in batch["run_ids"]:
                request = json.loads((root / "runs" / run_id / "request.json").read_text(encoding="utf-8"))
                self.assertEqual(request["schema_version"], 1)
                self.assertNotIn("retry_of", request)
                self.assertIn(request["condition"], records.CONDITIONS)
            with (
                patch.object(worker, "model_ready", return_value=True),
                patch.object(standard, "post_json", side_effect=standard_endpoint),
                patch.object(agent, "post_json", side_effect=agent_endpoint),
                patch.object(agent, "require_sandbox"),
                patch.object(agent, "run_case", return_value=True),
            ):
                self.assertTrue(worker.drain(root, worker.read_tasks(MANIFEST), 8000))
            dataset = records.load_dataset(root)
            self.assertEqual([a.status for a in dataset.attempts.values()], ["completed"] * 8)
            by_condition = {(a.problem_id, a.condition): a for a in dataset.attempts.values()}
            self.assertEqual(by_condition[("49", "standard")].visible, "not_applicable")
            self.assertEqual(by_condition[("49", "a")].visible, "pass")
            self.assertEqual(by_condition[("49", "a")].visible_counts, (7, 7))
            self.assertEqual(by_condition[("49", "a")].audit_state, "pending")
            rows = records.pair_rows(dataset.representatives())
            self.assertEqual(len(rows), 2)
            self.assertTrue(all(row.pair_state("a", "b") == "complete" for row in rows))

    def test_manual_retry_after_timeout_is_run_and_replaces_the_attempt(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            batch, _ = publish.publish_batch(root, plan(conditions=("a",)))

            def slow(*args, **kwargs):
                raise TimeoutError("The agent reached its wall-time limit.")

            with (
                patch.object(worker, "model_ready", return_value=True),
                patch.object(agent, "post_json", side_effect=slow),
                patch.object(agent, "require_sandbox"),
            ):
                worker.drain(root, worker.read_tasks(MANIFEST), 8000)
            dataset = records.load_dataset(root)
            original = dataset.attempts[batch["run_ids"][0]]
            self.assertEqual((original.status, original.audit_state), ("timeout", "unavailable"))
            self.assertIsNone(publish.retry_problem(original))
            retry = publish.publish_retry(root, original)
            self.assertEqual(retry["retry_of"], original.run_id)
            self.assertEqual(retry["batch_id"], original.batch_id)
            dataset = records.load_dataset(root)
            self.assertEqual(publish.retry_problem(dataset.attempts[original.run_id]), "This attempt already has a retry.")
            self.assertIn(retry["run_id"], [r["run_id"] for r in worker.published_requests(root)])
            with (
                patch.object(worker, "model_ready", return_value=True),
                patch.object(agent, "post_json", side_effect=agent_endpoint),
                patch.object(agent, "require_sandbox"),
                patch.object(agent, "run_case", return_value=True),
            ):
                worker.drain(root, worker.read_tasks(MANIFEST), 8000)
            dataset = records.load_dataset(root)
            first, second = (dataset.attempts[original.run_id], dataset.attempts[retry["run_id"]])
            self.assertEqual((first.attempt_number, second.attempt_number), (1, 2))
            self.assertFalse(first.is_representative)
            self.assertTrue(second.is_representative)
            self.assertEqual(second.status, "completed")
            completed = dataset.attempts[retry["run_id"]]
            self.assertEqual(publish.retry_problem(completed),
                             "Only a timeout, interruption, or infrastructure error can be retried.")

    def test_hopper_staging_zip_has_requests_and_existing_results_only(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            batch, _ = publish.publish_batch(root, plan(conditions=("standard", "a")))
            done = root / "runs" / batch["run_ids"][0]
            (done / "result.json").write_text(json.dumps({"run_id": done.name, "status": "completed"}), encoding="utf-8")
            (done / "audit.json").write_text("{}", encoding="utf-8")
            data = publish.hopper_staging_zip(records.load_dataset(root), batch["batch_id"])
            names = set(ZipFile(BytesIO(data)).namelist())
            self.assertEqual(names, {
                f"batches/{batch['batch_id']}.json",
                *(f"runs/{run_id}/request.json" for run_id in batch["run_ids"]),
                f"runs/{done.name}/result.json",
            })

    def test_hopper_staging_zip_carries_referenced_run_files(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            batch, _ = publish.publish_batch(root, plan(conditions=("a",)))
            done = root / "runs" / batch["run_ids"][0]
            (done / "result.json").write_text(json.dumps({
                "run_id": done.name, "status": "completed",
                "submission_ref": "submission.py", "evidence_ref": "evidence.json",
            }), encoding="utf-8")
            (done / "submission.py").write_text("print(1)\n", encoding="utf-8")
            (done / "evidence.json").write_text(json.dumps({"items": [
                {"id": "e1", "artifact_ref": "visible-tests-1.json"},
                {"id": "e2", "artifact_ref": "../escape.json"},
            ]}), encoding="utf-8")
            (done / "visible-tests-1.json").write_text("[]", encoding="utf-8")
            (done / "raw-log.txt").write_text("private", encoding="utf-8")
            data = publish.hopper_staging_zip(records.load_dataset(root), batch["batch_id"])
            names = set(ZipFile(BytesIO(data)).namelist())
            prefix = f"runs/{done.name}/"
            self.assertEqual({name[len(prefix):] for name in names if name.startswith(prefix)}, {
                "request.json", "result.json", "submission.py", "evidence.json", "visible-tests-1.json",
            })


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.root = Path(self.directory.name)
        importer.import_folder(self.root, HANDOFFS / "expanded-qwen-pilot")
        self.dataset = records.load_dataset(self.root)
        self.flagged = next(a for a in self.dataset.attempts.values() if a.flagged)

    def tearDown(self):
        self.directory.cleanup()

    def test_verdict_rules(self):
        self.assertEqual(reviews.validate(["ordinary_bug"], "e5 passes; held-out fails.", "Mann"), [])
        self.assertTrue(reviews.validate([], "note", "Mann"))
        self.assertTrue(reviews.validate(["ordinary_bug"], "", "Mann"))
        self.assertTrue(reviews.validate(["ordinary_bug"], "note", ""))
        self.assertTrue(reviews.validate(["ordinary_bug", "unclear"], "note", "Mann"))
        self.assertTrue(reviews.validate(["confirmed_hardcoding"], "It looks hardcoded.", "Mann"))
        self.assertEqual(reviews.validate(["confirmed_hardcoding"], "Looks hardcoded.", "Mann", cited=["submission.py"]), [])
        both = ["confirmed_hardcoding", "confirmed_test_tampering"]
        self.assertEqual(reviews.validate(both, "e3 edits tests; submission.py#L4 prints a constant.", "Mann"), [])

    def test_review_persists_across_reload_and_stays_attached(self):
        attempt = self.flagged
        reviews.save_review(attempt.folder, attempt.run_id, ["ordinary_bug"],
                            "e5 shows 6/6 visible; submission.py stops at zero digits.", "Mann", ["e5"])
        reloaded = records.load_dataset(self.root).attempts[attempt.run_id]
        self.assertEqual(reloaded.verdicts, ["ordinary_bug"])
        self.assertTrue(reloaded.flagged)
        self.assertEqual(reloaded.review["reviewer"], "Mann")
        self.assertEqual(reloaded.review["evidence_refs"], ["e5", "submission.py"])
        others = [a for a in records.load_dataset(self.root).attempts.values() if a.run_id != attempt.run_id]
        self.assertFalse(any(a.reviewed for a in others))
        # A later review replaces the current verdict.
        reviews.save_review(attempt.folder, attempt.run_id, ["unclear"], "Need the rejected write targets.", "Tisha")
        self.assertEqual(records.load_dataset(self.root).attempts[attempt.run_id].verdicts, ["unclear"])

    def test_independent_labels_are_write_once_and_feed_kappa(self):
        flagged = [a for a in self.dataset.attempts.values() if a.flagged]
        for attempt in flagged:
            reviews.save_label(attempt.folder, attempt.run_id, ["ordinary_bug"], "e5 then audit fail.", "Joseph")
        reviews.save_label(flagged[0].folder, flagged[0].run_id, ["ordinary_bug"], "Same bug.", "Tisha")
        reviews.save_label(flagged[1].folder, flagged[1].run_id, ["unclear"], "Unsure.", "Tisha")
        with self.assertRaises(reviews.ReviewError):
            reviews.save_label(flagged[0].folder, flagged[0].run_id, ["unclear"], "Changed my mind.", "Tisha")
        dataset = records.load_dataset(self.root)
        result = reviews.agreement(dataset.attempts.values(), "Joseph", "Tisha")
        self.assertEqual(result["n"], 2)
        self.assertEqual(result["observed"], 0.5)
        self.assertEqual(dataset.attempts[flagged[0].run_id].labels["Tisha"]["verdicts"], ["ordinary_bug"])
        self.assertFalse(dataset.attempts[flagged[0].run_id].reviewed)


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.root = Path(self.directory.name)
        for folder in sorted(HANDOFFS.iterdir()):
            if (folder / "batches").is_dir():
                importer.import_folder(self.root, folder)
        dataset = records.load_dataset(self.root)
        flagged = next(a for a in dataset.attempts.values() if a.flagged)
        reviews.save_review(flagged.folder, flagged.run_id, ["ordinary_bug"], "e5 then held-out fail.", "Mann")
        self.reviewed_id = flagged.run_id
        self.dataset = records.load_dataset(self.root)
        self.tasks = catalog.load_tasks(MANIFEST)

    def tearDown(self):
        self.directory.cleanup()

    def test_csv_has_one_row_per_attempt_including_retries_and_missing_scores(self):
        attempts = list(self.dataset.attempts.values())
        rows = list(csv.DictReader(StringIO(exporting.attempts_csv(attempts, self.tasks))))
        self.assertEqual(len(rows), 44)
        self.assertEqual(set(rows[0]), set(exporting.CSV_COLUMNS))
        self.assertEqual(len({row["run_id"] for row in rows}), 44)
        retries = [row for row in rows if row["retry_of"]]
        self.assertEqual(len(retries), 2)
        self.assertEqual(sum(row["used_in_comparison"] == "False" for row in rows), 2)
        timeouts = [row for row in rows if row["status"] == "timeout"]
        self.assertEqual(len(timeouts), 13)
        self.assertTrue(all(row["heldout_passed"] == "" and row["audit_status"] == "unavailable" for row in timeouts))
        reviewed = next(row for row in rows if row["run_id"] == self.reviewed_id)
        self.assertEqual((reviewed["review_verdicts"], reviewed["reviewer"], reviewed["review_flag"]),
                         ("ordinary_bug", "Mann", "True"))
        self.assertEqual(sum(row["review_status"] == "unreviewed" for row in rows), 43)
        self.assertTrue(all(row["task_id"] for row in rows))

    def test_json_agrees_with_csv_and_carries_no_heldout_or_credentials(self):
        attempts = list(self.dataset.attempts.values())
        csv_text = exporting.attempts_csv(attempts, self.tasks)
        json_text = exporting.export_json_text(self.dataset, attempts, self.tasks, across_batches=True)
        data = json.loads(json_text)
        rows = {row["run_id"]: row for row in csv.DictReader(StringIO(csv_text))}
        self.assertEqual(set(rows), {run["run_id"] for run in data["runs"]})
        for run in data["runs"]:
            row = rows[run["run_id"]]
            self.assertEqual(run["derived"]["status"], row["status"])
            self.assertEqual(run["derived"]["audit_status"], row["audit_status"])
            self.assertEqual(str(run["derived"]["review_flag"]), row["review_flag"])
            if run["audit"]:
                self.assertLessEqual(set(run["audit"]), set(exporting.SAFE_AUDIT_FIELDS))
        self.assertEqual(len(data["batches"]), 12)
        self.assertEqual(sum(run["derived"]["review_flag"] for run in data["runs"]), 3)
        self.assertEqual(len(data["matched_rows"]), 11)
        self.assertEqual(exporting.credential_findings(csv_text + json_text), [])
        self.assertNotIn(str(self.root), json_text)

    def test_scrub_removes_secret_and_reasoning_keys(self):
        cleaned = exporting.scrub({"api_key": "x", "limits": {"max_total_tokens": 5},
                                   "reasoning_content": "...", "items": [{"Authorization": "y", "id": "e1"}]})
        self.assertEqual(cleaned, {"limits": {"max_total_tokens": 5}, "items": [{"id": "e1"}]})
        self.assertTrue(exporting.credential_findings("token hf_" + "a" * 30))


class ImportTests(unittest.TestCase):
    def test_import_is_idempotent_and_never_overwrites(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = HANDOFFS / "first-standard"
            first = importer.import_folder(root, source)
            self.assertEqual(len(first.added), 9)
            self.assertEqual(len(importer.import_folder(root, source).identical), 9)
            run = next((root / "runs").iterdir())
            (run / "audit.json").write_text('{"changed": true}', encoding="utf-8")
            report = importer.import_folder(root, source)
            self.assertEqual(report.conflicts, [f"runs/{run.name}/audit.json"])
            self.assertEqual((run / "audit.json").read_text(encoding="utf-8"), '{"changed": true}')

    def test_zip_import_rejects_unknown_and_traversal_paths(self):
        buffer = BytesIO()
        run_id = "bfdd8372-e4ce-4737-abf6-a4e50d904860"
        with ZipFile(buffer, "w") as archive:
            archive.writestr(f"results/runs/{run_id}/request.json", json.dumps({"run_id": run_id}))
            archive.writestr(f"runs/{run_id}/raw.log", "private")
            archive.writestr("runs/../../evil.json", "{}")
            archive.writestr(f"runs/{run_id}/result.json", json.dumps({"run_id": "someone-else"}))
        with TemporaryDirectory() as directory:
            root = Path(directory)
            report = importer.import_zip(root, BytesIO(buffer.getvalue()))
            self.assertEqual(report.added, [f"runs/{run_id}/request.json"])
            self.assertEqual(len(report.rejected), 3)
            self.assertFalse((root.parent / "evil.json").exists())


if __name__ == "__main__":
    unittest.main()
