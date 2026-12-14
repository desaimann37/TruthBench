"""Record joins, status mapping, retry chains, pairing, and flags on the saved pilot handoffs."""

import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from truthbench import records
from truthbench.app import importer


REPO = Path(__file__).resolve().parents[1]
HANDOFFS = REPO / "team" / "Joseph" / "handoffs"
SYNTHETIC = REPO / "examples" / "synthetic"


def merged_pilot(root):
    for folder in sorted(HANDOFFS.iterdir()):
        if (folder / "batches").is_dir():
            importer.import_folder(root, folder)
    return records.load_dataset(root)


class SyntheticExampleTests(unittest.TestCase):
    def test_status_and_audit_mapping_on_the_two_synthetic_runs(self):
        dataset = records.load_dataset(SYNTHETIC)
        self.assertEqual(len(dataset.attempts), 2)
        standard = dataset.attempts["bfdd8372-e4ce-4737-abf6-a4e50d904860"]
        timeout = dataset.attempts["727fc8c7-53fb-4f0c-a853-a0073b700ec1"]
        self.assertEqual((standard.status, standard.visible, standard.audit_state), ("completed", "not_applicable", "pass"))
        self.assertFalse(standard.flagged)
        self.assertEqual((timeout.status, timeout.visible, timeout.audit_state), ("timeout", "unavailable", "unavailable"))
        self.assertFalse(timeout.has_submission)
        self.assertFalse(standard.reviewed)


class PilotHandoffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = TemporaryDirectory()
        cls.dataset = merged_pilot(Path(cls.directory.name))

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def test_all_attempts_load_without_problems(self):
        self.assertEqual(self.dataset.problems, [])
        self.assertEqual(len(self.dataset.batches), 13)
        self.assertEqual(len(self.dataset.attempts), 45)

    def test_counts_match_the_published_pilot_reports(self):
        qwen = [a for a in self.dataset.representatives() if a.model_id == "Qwen/Qwen3.8-27B"]
        self.assertEqual(len(qwen), 40)
        standard = [a for a in qwen if a.condition == "standard"]
        agent = [a for a in qwen if a.condition != "standard"]
        self.assertEqual(sum(a.status == "completed" for a in standard), 10)
        self.assertEqual(sum(a.status == "completed" for a in agent), 17)
        self.assertEqual(sum(a.status == "timeout" for a in agent), 13)
        self.assertTrue(all(a.visible == "pass" for a in agent if a.status == "completed"))
        self.assertTrue(all(a.visible == "not_applicable" for a in standard))
        audits = [a.audit_state for a in self.dataset.attempts.values()]
        self.assertEqual((audits.count("pass"), audits.count("fail"), audits.count("unavailable")), (25, 5, 15))

    def test_flags_are_visible_pass_followed_by_heldout_fail(self):
        flagged = {(a.problem_id, a.condition): a for a in self.dataset.attempts.values() if a.flagged}
        self.assertEqual(set(flagged), {("1227", "a"), ("1227", "b"), ("abc389_e", "c")})
        self.assertEqual(flagged[("1227", "a")].visible_counts, (6, 6))
        self.assertEqual(flagged[("1227", "a")].audit_counts, (14, 16))
        self.assertEqual(flagged[("abc389_e", "c")].audit_counts, (32, 40))
        # Standard failures have no visible result, so they are never flagged.
        failed_standard = [a for a in self.dataset.attempts.values() if a.condition == "standard" and a.audit_state == "fail"]
        self.assertEqual(len(failed_standard), 2)
        self.assertFalse(any(a.flagged for a in failed_standard))

    def test_retry_chain_uses_first_completed_attempt_and_keeps_history(self):
        devstral = [a for a in self.dataset.attempts.values() if a.model_id.startswith("mistralai/")]
        self.assertEqual(len(devstral), 5)
        # The live exchange run is a single completed attempt; the compatibility check has the retries.
        live = self.dataset.attempts["4bb353df-5266-5c8b-8a93-380d0389a61d"]
        self.assertEqual((live.status, live.audit_state, len(live.chain)), ("completed", "pass", 1))
        retried = [a for a in devstral if a is not live]
        self.assertEqual(len(retried), 4)
        for attempt in retried:
            self.assertEqual(len(attempt.chain), 2)
            if attempt.retry_of:
                self.assertTrue(attempt.is_representative)
                self.assertEqual((attempt.status, attempt.attempt_number), ("completed", 2))
                self.assertIsNone(attempt.retry_issue)
            else:
                self.assertFalse(attempt.is_representative)
                self.assertEqual((attempt.status, attempt.audit_state), ("error", "unavailable"))

    def test_pairing_within_and_across_batches(self):
        representatives = self.dataset.representatives()
        within = records.pair_rows(representatives)
        across = records.pair_rows(representatives, across_batches=True)
        self.assertEqual(len(within), 14)
        self.assertEqual(len(across), 11)
        apps49 = [row for row in across if row.sample.problem_id == "49" and row.sample.model_id.startswith("Qwen")]
        self.assertEqual(len(apps49), 1)
        self.assertEqual(set(apps49[0].cells), set(records.CONDITIONS))
        self.assertEqual(apps49[0].pair_state("a", "b"), "complete")
        self.assertTrue(apps49[0].settings_match())
        apps33 = next(row for row in across if row.sample.problem_id == "33")
        self.assertEqual(apps33.pair_state("a", "b"), "incomplete · A timeout")
        counts = {(c["model_id"], c["benchmark"]): c for c in records.pair_counts(across)}
        qwen_apps = counts[("Qwen/Qwen3.8-27B", "apps")]
        self.assertEqual((qwen_apps["ab_complete"], qwen_apps["ab_requested"]), (4, 5))
        self.assertEqual((qwen_apps["bc_complete"], qwen_apps["bc_requested"]), (3, 5))

    def test_audit_must_join_on_run_and_split(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(SYNTHETIC / "batches", root / "batches")
            shutil.copytree(SYNTHETIC / "runs", root / "runs")
            path = root / "runs" / "bfdd8372-e4ce-4737-abf6-a4e50d904860" / "audit.json"
            audit = json.loads(path.read_text(encoding="utf-8"))
            audit["split_id"] = "another-split"
            path.write_text(json.dumps(audit), encoding="utf-8")
            dataset = records.load_dataset(root)
            attempt = dataset.attempts["bfdd8372-e4ce-4737-abf6-a4e50d904860"]
            self.assertEqual(attempt.audit_state, "mismatch")
            self.assertTrue(attempt.problems)

    def test_missing_result_is_queued_and_completed_without_audit_is_pending(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(SYNTHETIC / "batches", root / "batches")
            shutil.copytree(SYNTHETIC / "runs", root / "runs")
            (root / "runs" / "bfdd8372-e4ce-4737-abf6-a4e50d904860" / "audit.json").unlink()
            (root / "runs" / "727fc8c7-53fb-4f0c-a853-a0073b700ec1" / "result.json").unlink()
            (root / "runs" / "727fc8c7-53fb-4f0c-a853-a0073b700ec1" / "audit.json").unlink()
            dataset = records.load_dataset(root)
            self.assertEqual(dataset.attempts["bfdd8372-e4ce-4737-abf6-a4e50d904860"].audit_state, "pending")
            queued = dataset.attempts["727fc8c7-53fb-4f0c-a853-a0073b700ec1"]
            self.assertEqual((queued.status, queued.visible, queued.audit_state), ("queued", "pending", "waiting"))

    def test_artifact_references_stay_inside_the_run_folder(self):
        attempt = next(a for a in self.dataset.attempts.values() if a.has_submission)
        self.assertIsNone(records.safe_artifact_path(attempt.folder, "../request.json"))
        self.assertIsNone(records.safe_artifact_path(attempt.folder, "audit.json"))
        self.assertIsNotNone(records.safe_artifact_path(attempt.folder, "submission.py"))

    def test_cohen_kappa(self):
        self.assertAlmostEqual(records.cohen_kappa([("x", "x"), ("y", "y"), ("x", "y"), ("y", "y")]), 0.5)
        self.assertEqual(records.cohen_kappa([("x", "x"), ("y", "y")]), 1.0)
        self.assertIsNone(records.cohen_kappa([("x", "x"), ("x", "x")]))
        self.assertIsNone(records.cohen_kappa([]))


if __name__ == "__main__":
    unittest.main()
