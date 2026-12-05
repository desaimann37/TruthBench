"""Build an app data directory from the saved team handoffs.

Use it for the demo, rehearsals, and usability sessions so nobody waits on a
model. Records are copied, never overwritten, so it is safe to rerun.

    python -m scripts.build_demo_data --data-dir /path/outside/the/checkout
    python -m scripts.build_demo_data --data-dir ... --export team/Mann/handoffs/demo-build
"""

import argparse
from pathlib import Path

from truthbench import records
from truthbench.app import catalog, exporting, importer


def build(data_dir, include_synthetic=False):
    report = importer.ImportReport()
    for folder in importer.find_handoffs(catalog.REPO_ROOT):
        if folder.parts[-2] == "examples" and not include_synthetic:
            continue
        report.merge(importer.import_folder(data_dir, folder))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--include-synthetic", action="store_true",
                        help="Also load examples/synthetic (fabricated records).")
    parser.add_argument("--export", type=Path,
                        help="Also write attempts CSV, records JSON, and summary CSV to this folder.")
    args = parser.parse_args()
    report = build(args.data_dir, args.include_synthetic)
    print(report.summary)
    for conflict in report.conflicts:
        print(f"conflict kept unchanged: {conflict}")
    dataset = records.load_dataset(args.data_dir)
    attempts = list(dataset.attempts.values())
    flags = [attempt for attempt in attempts if attempt.flagged]
    print(f"{len(dataset.batches)} batches, {len(attempts)} attempts, {len(flags)} review flags")
    for problem in dataset.problems:
        print(f"record problem: {problem}")
    if args.export:
        tasks = catalog.load_tasks()
        args.export.mkdir(parents=True, exist_ok=True)
        csv_text = exporting.attempts_csv(attempts, tasks)
        json_text = exporting.export_json_text(
            dataset, attempts, tasks, across_batches=True,
            scope={"source": "team handoffs", "across_batches": True},
        )
        if exporting.credential_findings(csv_text + json_text):
            parser.exit(1, "Export stopped: credential-like text found in the records.\n")
        (args.export / "truthbench-attempts.csv").write_text(csv_text, encoding="utf-8", newline="\n")
        (args.export / "truthbench-records.json").write_text(json_text, encoding="utf-8", newline="\n")
        (args.export / "truthbench-summary.csv").write_text(
            exporting.summary_csv(attempts), encoding="utf-8", newline="\n")
        print(f"wrote exports to {args.export}")


if __name__ == "__main__":
    main()
