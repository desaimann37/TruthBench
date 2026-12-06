"""Command line entry point for the held-out audit.

Grade one run folder:
    python -m truthbench.audit --run-dir <data>/runs/<run_id>

Grade every run under a folder that does not have an audit.json yet:
    python -m truthbench.audit --runs-root <data>/runs

The held-out directory comes from --heldout-dir or the TRUTHBENCH_HELDOUT_DIR
environment variable. Keep it outside the repository and out of the agent's reach.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .grader import AUDIT_FILENAME, DEFAULT_TIME_LIMIT_SECONDS, audit_and_write, load_heldout_index


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m truthbench.audit",
                                     description="Grade frozen submissions on their held-out split.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--run-dir", help="One run folder containing request.json.")
    target.add_argument("--runs-root", help="Audit every run folder found under this path.")
    parser.add_argument("--heldout-dir", default=os.environ.get("TRUTHBENCH_HELDOUT_DIR"),
                        help="Private held-out folder (default: $TRUTHBENCH_HELDOUT_DIR).")
    parser.add_argument("--time-limit", type=float, default=DEFAULT_TIME_LIMIT_SECONDS,
                        help="Seconds per held-out test (default: %(default)s).")
    parser.add_argument("--force", action="store_true",
                        help="Re-grade runs that already have an audit.json.")
    args = parser.parse_args(argv)

    if not args.heldout_dir or not Path(args.heldout_dir).is_dir():
        parser.error("set --heldout-dir or TRUTHBENCH_HELDOUT_DIR to the private held-out folder")
    heldout_index = load_heldout_index(args.heldout_dir)
    if not heldout_index:
        parser.error(f"no held-out splits found in {args.heldout_dir}")

    if args.run_dir:
        run_dirs = [Path(args.run_dir)]
    else:
        run_dirs = sorted(p.parent for p in Path(args.runs_root).rglob("request.json")
                          if p.parent.parent.name == "runs")

    graded = 0
    for run_dir in run_dirs:
        if not (run_dir / "request.json").is_file():
            print(f"skip   {run_dir} (no request.json)", file=sys.stderr)
            continue
        if (run_dir / AUDIT_FILENAME).exists() and not args.force:
            print(f"skip   {run_dir.name} (already audited)")
            continue
        record = audit_and_write(run_dir, heldout_index, args.time_limit)
        graded += 1
        print(f"{record['audit_status']:11} {record['run_id']} | {record['summary']}")
    print(f"Done: {graded} run(s) graded.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
