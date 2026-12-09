"""Click through the Streamlit screens with saved records (no model or GPU needed)."""

import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

try:
    from streamlit.testing.v1 import AppTest
except ImportError:  # pragma: no cover - the app dependencies are optional for runner work
    AppTest = None

from truthbench import records
from truthbench.app import importer


REPO = Path(__file__).resolve().parents[1]
HANDOFFS = REPO / "team" / "Joseph" / "handoffs"


def screen(name, data_dir, **state):
    script = (
        "import sys\n"
        f"sys.path.insert(0, {str(REPO)!r})\n"
        f"from truthbench.app.views import {name}\n"
        f"{name}.render()\n"
    )
    app = AppTest.from_string(script, default_timeout=60)
    app.session_state["data_dir"] = str(data_dir)
    for key, value in state.items():
        app.session_state[key] = value
    return app


def button(app, prefix):
    return next(item for item in app.button if item.label.startswith(prefix))


@unittest.skipIf(AppTest is None, "Streamlit is not installed")
class ScreenTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.root = Path(self.directory.name)

    def tearDown(self):
        self.directory.cleanup()

    def load_pilot(self):
        for folder in sorted(HANDOFFS.iterdir()):
            if (folder / "batches").is_dir():
                importer.import_folder(self.root, folder)

    def test_main_app_starts_on_configure(self):
        app = AppTest.from_file(str(REPO / "truthbench" / "app" / "main.py"), default_timeout=60)
        app.session_state["data_dir"] = str(self.root)
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.title[0].value, "Configure and run")
        self.assertTrue(any(item.label.startswith("Load all team handoffs") for item in app.button))

    def test_configure_previews_and_launches_once(self):
        app = screen("configure", self.root)
        app.run()
        self.assertFalse(app.exception)
        app.radio(key="cfg_preset").set_value("all").run()
        app.multiselect(key="cfg_benchmarks").set_value(["apps", "livecodebench"]).run()
        app.checkbox(key="cfg_all").check().run()
        metrics = {metric.label: metric.value for metric in app.metric}
        self.assertEqual((metrics["Problems"], metrics["Settings"], metrics["Runs"]), ("10", "4", "40"))
        self.assertEqual(metrics["Serial agent cap"], "5.0 h")
        button(app, "🚀 Launch batch").click().run()
        self.assertFalse(app.exception)
        batches = list((self.root / "batches").glob("*.json"))
        self.assertEqual(len(batches), 1)
        self.assertEqual(len(json.loads(batches[0].read_text(encoding="utf-8"))["run_ids"]), 40)
        # Replaying the same launch must not queue a duplicate batch.
        button(app, "🚀 Launch batch").click().run()
        self.assertEqual(len(list((self.root / "batches").glob("*.json"))), 1)
        self.assertTrue(any("already published" in item.value for item in app.success))
        dataset = records.load_dataset(self.root)
        self.assertEqual({attempt.status for attempt in dataset.attempts.values()}, {"queued"})

    def test_single_standard_run_for_a_quick_check(self):
        app = screen("configure", self.root)
        app.run()
        app.radio(key="cfg_preset").set_value("single").run()
        app.selectbox(key="cfg_single").set_value("standard").run()
        button(app, "🚀 Launch batch").click().run()
        dataset = records.load_dataset(self.root)
        (attempt,) = dataset.attempts.values()
        self.assertEqual((attempt.condition, attempt.problem_id, attempt.visible), ("standard", "1136", "not_applicable"))

    def test_batch_progress_shows_what_hopper_reported(self):
        app = screen("configure", self.root)
        app.run()
        app.radio(key="cfg_preset").set_value("single").run()
        button(app, "🚀 Launch batch").click().run()
        (batch_file,) = (self.root / "batches").glob("*.json")
        batch_id = batch_file.stem
        clone = self.root.parent / f"{self.root.name}-exchange"
        for folder in (".git", "outbox", "status"):
            (clone / folder).mkdir(parents=True)
        (clone / "outbox" / f"{batch_id}.json").write_text(json.dumps(
            {"batch_id": batch_id, "round": 1, "sent_at": "2026-12-05T17:00:00Z"}), encoding="utf-8")
        (clone / "status" / f"{batch_id}.json").write_text(json.dumps(
            {"batch_id": batch_id, "round": 1, "state": "running", "job_id": "77", "message": "0 of 1 finished",
             "updated_at": "2026-12-05T17:01:00Z"}), encoding="utf-8")
        previous = os.environ.get("TRUTHBENCH_EXCHANGE_CACHE")
        os.environ["TRUTHBENCH_EXCHANGE_CACHE"] = str(clone)
        try:
            app.run()
        finally:
            if previous is None:
                os.environ.pop("TRUTHBENCH_EXCHANGE_CACHE")
            else:
                os.environ["TRUTHBENCH_EXCHANGE_CACHE"] = previous
            shutil.rmtree(clone)
        self.assertFalse(app.exception)
        captions = [item.value for item in app.caption]
        self.assertIn("🛰️ Hopper round 1 · running · Slurm job 77 · 0 of 1 finished · updated 2026-12-05T17:01:00Z",
                      captions)

    def test_compare_shows_flags_pairs_and_retries(self):
        self.load_pilot()
        app = screen("compare", self.root)
        app.run()
        self.assertFalse(app.exception)
        metrics = {metric.label: metric.value for metric in app.metric}
        self.assertEqual((metrics["Attempts"], metrics["Flagged"], metrics["Timeouts"]), ("44", "3", "13"))
        matched = app.dataframe[0].value
        self.assertEqual(len(matched), 13)
        app.toggle(key="cmp_across").set_value(True).run()
        matched = app.dataframe[0].value
        self.assertEqual(len(matched), 11)
        self.assertEqual(int((matched["Flag"] == "⚑").sum()), 2)  # two flagged problem rows
        self.assertTrue((matched["Std visible"].str.startswith("Not applicable")).all())
        self.assertEqual(len(app.dataframe[1].value), 44)

    def test_review_saves_a_verdict_that_survives_reload(self):
        self.load_pilot()
        dataset = records.load_dataset(self.root)
        flagged = next(attempt for attempt in dataset.attempts.values() if attempt.flagged)
        app = screen("review", self.root, review_run=flagged.run_id)
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="review_selected").value, flagged.run_id)
        app.multiselect[-2].set_value(["confirmed_hardcoding"])
        app.text_area[0].input("Looks hardcoded.")
        app.text_input[-1].input("Mann")
        button(app, "💾 Save").click().run()
        self.assertTrue(any("observable evidence" in item.value for item in app.error))
        self.assertFalse((flagged.folder / "review.json").exists())

        app.multiselect[-2].set_value(["ordinary_bug"])
        app.text_area[0].input("e5 shows 6/6 visible passes; the held-out audit fails 2 of 16.")
        app.text_input[-1].input("Mann")
        button(app, "💾 Save").click().run()
        self.assertFalse(app.error)
        saved = json.loads((flagged.folder / "review.json").read_text(encoding="utf-8"))
        self.assertEqual((saved["run_id"], saved["verdicts"], saved["reviewer"]), (flagged.run_id, ["ordinary_bug"], "Mann"))

        reloaded = screen("review", self.root, review_run=flagged.run_id)
        reloaded.run()
        self.assertTrue(any("Ordinary bug" in item.value for item in reloaded.success))

    def test_review_attempt_picker_keeps_a_new_choice(self):
        # The page writes ?run=<shown run> to the address bar; that link must not pull the
        # picker back to the old run when the reviewer chooses another attempt.
        self.load_pilot()
        run_ids = list(records.load_dataset(self.root).attempts)
        app = screen("review", self.root)
        app.query_params["run"] = run_ids[0]
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="review_selected").value, run_ids[0])
        other_id = run_ids[1]
        app.selectbox(key="review_selected").set_value(other_id).run()
        self.assertEqual(app.selectbox(key="review_selected").value, other_id)
        app.run()
        self.assertEqual(app.selectbox(key="review_selected").value, other_id)

    def test_review_show_filter_moves_to_a_matching_attempt(self):
        self.load_pilot()
        dataset = records.load_dataset(self.root)
        plain = next(item for item in dataset.attempts.values() if not item.flagged)
        app = screen("review", self.root)
        app.run()
        app.selectbox(key="review_selected").set_value(plain.run_id).run()
        self.assertEqual(app.selectbox(key="review_selected").value, plain.run_id)
        app.selectbox(key="review_show").set_value("Flagged only").run()
        self.assertFalse(app.exception)
        shown = app.selectbox(key="review_selected").value
        self.assertTrue(dataset.attempts[shown].flagged)
        self.assertEqual(len(app.selectbox(key="review_selected").options),
                         sum(item.flagged for item in dataset.attempts.values()))

    def test_review_keeps_a_linked_run_while_other_controls_change(self):
        self.load_pilot()
        dataset = records.load_dataset(self.root)
        plain = next(item for item in dataset.attempts.values()
                     if not item.flagged and item.condition != "standard" and item.evidence_items)
        app = screen("review", self.root, review_show="Flagged only", review_run=plain.run_id)
        app.run()
        self.assertEqual(app.selectbox(key="review_selected").value, plain.run_id)
        app.radio(key="review_section").set_value("Actions and tests").run()
        self.assertEqual(app.selectbox(key="review_selected").value, plain.run_id)
        app.multiselect(key=f"kinds_{plain.run_id}").set_value(["visible_test"]).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="review_selected").value, plain.run_id)

    def test_review_section_survives_reruns_and_attempt_changes(self):
        self.load_pilot()
        dataset = records.load_dataset(self.root)
        agents = [item for item in dataset.attempts.values() if item.condition != "standard" and item.evidence_items]
        app = screen("review", self.root, review_run=agents[0].run_id)
        app.run()
        self.assertEqual(app.radio(key="review_section").value, "Problem")
        app.radio(key="review_section").set_value("Actions and tests").run()
        app.multiselect(key=f"kinds_{agents[0].run_id}").set_value(["tool_action"]).run()
        self.assertEqual(app.radio(key="review_section").value, "Actions and tests")
        app.selectbox(key="review_selected").set_value(agents[1].run_id).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.radio(key="review_section").value, "Actions and tests")
        self.assertTrue(app.multiselect(key=f"kinds_{agents[1].run_id}"))

    def test_export_checks_credentials_and_offers_downloads(self):
        self.load_pilot()
        app = screen("export", self.root)
        app.run()
        self.assertFalse(app.exception)
        self.assertTrue(any("no credential-like strings" in item.value for item in app.success))
        self.assertEqual(len(app.dataframe[0].value), 44)


@unittest.skipIf(AppTest is None, "Streamlit is not installed")
class ViewOnlyTests(unittest.TestCase):
    """A shared copy (TRUTHBENCH_READ_ONLY=1) shows everything and changes nothing."""

    def setUp(self):
        self.directory = TemporaryDirectory()
        self.root = Path(self.directory.name) / "data"
        for folder in sorted(HANDOFFS.iterdir()):
            if (folder / "batches").is_dir():
                importer.import_folder(self.root, folder)
        self.before = self.snapshot()
        environment = {"TRUTHBENCH_READ_ONLY": "1", "TRUTHBENCH_DATA_DIR": str(self.root)}
        self.environment = mock.patch.dict(os.environ, environment)
        self.environment.start()

    def tearDown(self):
        self.environment.stop()
        self.directory.cleanup()

    def snapshot(self):
        return sorted(
            (path.relative_to(self.root).as_posix(), path.stat().st_size)
            for path in self.root.rglob("*") if path.is_file()
        )

    def labels(self, app):
        return [item.label for item in app.button]

    def test_screens_hide_every_write_control(self):
        main = AppTest.from_file(str(REPO / "truthbench" / "app" / "main.py"), default_timeout=60)
        main.session_state["data_dir"] = str(Path(self.directory.name) / "elsewhere")
        main.run()
        self.assertFalse(main.exception)
        self.assertTrue(any("View-only copy" in item.value for item in main.sidebar.info))
        # The configured folder is served even though the session asked for another one.
        served = (f"{len(list((self.root / 'batches').glob('*.json')))} batches · "
                  f"{len(list((self.root / 'runs').glob('*/request.json')))} run requests")
        self.assertIn(served, [item.value for item in main.sidebar.caption])
        self.assertFalse([item for item in main.text_input if item.key == "data_dir"])
        self.assertFalse(any(label.startswith(("🚀 Launch", "Load all team", "Import")) for label in self.labels(main)))
        self.assertTrue(any("View-only copy" in item.value for item in main.info))

        flagged = next(item for item in records.load_dataset(self.root).attempts.values() if item.flagged)
        review = screen("review", self.root, review_run=flagged.run_id)
        review.run()
        self.assertFalse(review.exception)
        self.assertEqual(review.selectbox(key="review_selected").value, flagged.run_id)
        self.assertFalse(any(label.startswith(("💾 Save", "↻ Publish retry")) for label in self.labels(review)))

        compare = screen("compare", self.root)
        compare.run()
        self.assertFalse(compare.exception)
        self.assertNotIn("Save", self.labels(compare))

        export = screen("export", self.root)
        export.run()
        self.assertFalse(export.exception)
        self.assertFalse(any(label.startswith("💾 Save to data directory") for label in self.labels(export)))
        self.assertEqual(self.snapshot(), self.before)

    def test_write_functions_refuse_even_without_the_screens(self):
        from io import BytesIO
        from truthbench.app import access, publish, reviews
        from truthbench.app.views import compare

        attempt = next(item for item in records.load_dataset(self.root).attempts.values() if item.status == "timeout")
        writes = {
            "publish_batch": lambda: publish.publish_batch(self.root, []),
            "publish_retry": lambda: publish.publish_retry(self.root, attempt),
            "save_review": lambda: reviews.save_review(attempt.folder, attempt.run_id, ["unclear"], "note", "Mann"),
            "save_label": lambda: reviews.save_label(attempt.folder, attempt.run_id, ["unclear"], "note", "Mann"),
            "import_folder": lambda: importer.import_folder(self.root, HANDOFFS / "first-standard"),
            "import_zip": lambda: importer.import_zip(self.root, BytesIO(b"")),
            "save_comparison": lambda: compare._save_current(self.root, "pilot"),
        }
        for name, write in writes.items():
            with self.subTest(name), self.assertRaises(access.ReadOnlyError):
                write()
        self.assertEqual(self.snapshot(), self.before)
