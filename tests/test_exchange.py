import json
from io import BytesIO
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from zipfile import ZipFile


REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts import exchange  # noqa: E402
from truthbench import records  # noqa: E402
from truthbench.app import catalog, publish  # noqa: E402

MANIFEST = REPO / "tasks" / "manifest.json"


def plan(task_ids=("apps-49",), conditions=("standard", "a"), model="qwen"):
    tasks = {task.task_id: task for task in catalog.load_tasks(MANIFEST)}
    return publish.plan_runs(
        [tasks[task_id] for task_id in task_ids], conditions, 1, catalog.MODEL_BY_KEY[model],
        dict(catalog.DEFAULT_GENERATION), dict(catalog.DEFAULT_AGENT_LIMITS), dict(catalog.DEFAULT_STANDARD_LIMITS),
    )


def write_result(root, run_id, status, **extra):
    folder = Path(root) / "runs" / run_id
    (folder / "result.json").write_text(
        json.dumps({"schema_version": 1, "run_id": run_id, "status": status, **extra}), encoding="utf-8",
    )
    return folder


@unittest.skipUnless(shutil.which("git"), "git is required for the exchange tests")
class ExchangeTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.base = Path(self.directory.name)
        self.remote = self.base / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(self.remote)], check=True)
        self.data = self.base / "app-data"
        self.app = exchange.Exchange(str(self.remote), self.base / "app-cache")
        self.hopper = exchange.Exchange(str(self.remote), self.base / "hopper-cache")

    def tearDown(self):
        self.directory.cleanup()

    def launch(self, **kwargs):
        batch, _ = publish.publish_batch(self.data, plan(**kwargs))
        return batch

    def test_branch_must_be_created_explicitly(self):
        with self.assertRaises(exchange.ExchangeError):
            self.app.open()
        self.app.open(create=True)
        self.hopper.open()
        self.assertTrue((self.hopper.path / "README.md").is_file())

    def test_send_rounds_follow_new_runs_only(self):
        batch = self.launch()
        self.app.open(create=True)
        quiet = exchange.Notes(repeat=False)
        self.assertEqual(exchange.send(self.app, self.data, [batch["batch_id"]], say=quiet), [batch["batch_id"]])
        meta = self.app.read("outbox", batch["batch_id"])
        self.assertEqual((meta["round"], meta["queued"], meta["model"]), (1, 2, "qwen"))
        self.assertEqual(meta["queued_run_ids"], batch["run_ids"])
        # Nothing new: neither the watcher nor an explicit send makes a second round while Hopper has not answered.
        self.assertEqual(exchange.send(self.app, self.data, [batch["batch_id"]], say=quiet, explicit=False), [])
        self.assertEqual(exchange.send(self.app, self.data, [batch["batch_id"]], say=quiet), [])

        standard, agent = batch["run_ids"]
        write_result(self.data, standard, "completed")
        write_result(self.data, agent, "error")
        retry = publish.publish_retry(self.data, records.load_dataset(self.data).attempts[agent])
        self.assertEqual(exchange.send(self.app, self.data, [batch["batch_id"]], say=quiet, explicit=False),
                         [batch["batch_id"]])
        meta = self.app.read("outbox", batch["batch_id"])
        self.assertEqual((meta["round"], meta["queued_run_ids"]), (2, [retry["run_id"]]))
        names = set(ZipFile(self.app.path / "outbox" / f"{batch['batch_id']}.zip").namelist())
        self.assertIn(f"runs/{retry['run_id']}/request.json", names)
        self.assertIn(f"runs/{agent}/result.json", names)

    def test_results_archive_holds_finished_runs_with_their_files(self):
        batch = self.launch(conditions=("standard", "a", "b"))
        standard, agent, running = batch["run_ids"]
        write_result(self.data, standard, "completed", submission_ref="submission.py")
        (self.data / "runs" / standard / "submission.py").write_text("print(1)\n", encoding="utf-8")
        folder = write_result(self.data, agent, "completed", submission_ref="submission.py", evidence_ref="evidence.json")
        (folder / "submission.py").write_text("print(2)\n", encoding="utf-8")
        (folder / "evidence.json").write_text(json.dumps({"items": [{"id": "e1", "artifact_ref": "visible-tests-1.json"}]}),
                                              encoding="utf-8")
        write_result(self.data, running, "running")
        # The visible-test snapshot is still missing, so the agent run is not packaged yet.
        content, finished, total = exchange.results_zip(self.data, batch["batch_id"])
        self.assertEqual((finished, total), (1, 3))
        (folder / "visible-tests-1.json").write_text("[]", encoding="utf-8")
        content, finished, total = exchange.results_zip(self.data, batch["batch_id"])
        self.assertEqual((finished, total), (2, 3))
        names = set(ZipFile(BytesIO(content)).namelist())
        self.assertEqual(names, {
            f"batches/{batch['batch_id']}.json",
            *(f"runs/{standard}/{name}" for name in ("request.json", "result.json", "submission.py")),
            *(f"runs/{agent}/{name}" for name in (
                "request.json", "result.json", "submission.py", "evidence.json", "visible-tests-1.json")),
        })

    def test_receive_imports_results_and_keeps_local_files(self):
        batch = self.launch(conditions=("standard",))
        (run_id,) = batch["run_ids"]
        hopper_data = self.base / "hopper-data"
        shutil.copytree(self.data, hopper_data)
        write_result(hopper_data, run_id, "completed")
        self.app.open(create=True)
        content, _, _ = exchange.results_zip(hopper_data, batch["batch_id"])
        (self.app.path / "results").mkdir()
        (self.app.path / "results" / f"{batch['batch_id']}.zip").write_bytes(content)
        report = exchange.receive(self.app, self.data)
        self.assertEqual(report.added, [f"runs/{run_id}/result.json"])
        self.assertEqual(records.load_dataset(self.data).attempts[run_id].status, "completed")
        self.assertEqual(exchange.receive(self.app, self.data).added, [])

    def test_hopper_refuses_batches_over_the_agreed_limits(self):
        batch = self.launch(conditions=("a",))
        self.assertIsNone(exchange.check_batch(self.data, batch["batch_id"]))
        request_file = self.data / "runs" / batch["run_ids"][0] / "request.json"
        request = json.loads(request_file.read_text(encoding="utf-8"))
        request["limits"]["wall_seconds"] = 7200
        request_file.write_text(json.dumps(request), encoding="utf-8")
        self.assertIn("wall_seconds", exchange.check_batch(self.data, batch["batch_id"]))

    def test_serve_without_an_endpoint_leaves_the_batch_waiting(self):
        batch = self.launch(conditions=("standard",))
        self.app.open(create=True)
        exchange.send(self.app, self.data, [batch["batch_id"]], say=exchange.Notes(repeat=False))
        self.hopper.open()
        args = SimpleNamespace(sbatch=False, jobid=None, work_dir=self.base / "work", model="qwen", port=9,
                               python=sys.executable, sbatch_arg=[], interval=1, once=True)
        exchange.Server(self.hopper, args).run()
        self.app.sync()
        status = self.app.read("status", batch["batch_id"])
        self.assertEqual((status["round"], status["state"]), (1, "waiting"))
        self.assertIn("not answering", status["message"])
        self.assertTrue((self.base / "work" / batch["batch_id"] / "data" / "batches" /
                         f"{batch['batch_id']}.json").is_file())


if __name__ == "__main__":
    unittest.main()
