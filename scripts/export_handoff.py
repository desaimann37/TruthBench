"""Export published TruthBench results without raw logs or private audit data."""

import argparse
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from uuid import UUID
from zipfile import ZIP_DEFLATED, ZipFile

from truthbench.runner.worker import published_requests, read_json, result_path


def export_handoff(root, output):
    root = root.resolve()
    requests = list(published_requests(root))
    if not requests:
        raise ValueError("Expected at least one published batch.")

    files = set()
    for request in requests:
        batch_id = request["batch_id"]
        if str(UUID(batch_id)) != batch_id:
            raise ValueError("Expected a canonical batch UUID.")
        files.add(root / "batches" / f"{batch_id}.json")
        result_file = result_path(root, request)
        result = read_json(result_file)
        if result["run_id"] != request["run_id"] or result["status"] == "running":
            raise ValueError(f"Expected a final result for {request['run_id']}.")
        folder = result_file.parent
        files.update((folder / "request.json", result_file))
        if result.get("submission_ref"):
            if result["submission_ref"] != "submission.py":
                raise ValueError("Unexpected submission reference.")
            files.add(folder / "submission.py")
        if result.get("evidence_ref"):
            if result["evidence_ref"] != "evidence.json":
                raise ValueError("Unexpected evidence reference.")
            evidence_file = folder / "evidence.json"
            files.add(evidence_file)
            for item in read_json(evidence_file)["items"]:
                artifact = item.get("artifact_ref")
                if artifact:
                    if not re.fullmatch(r"visible-tests-[0-9]+\.json", artifact):
                        raise ValueError("Unexpected evidence artifact.")
                    files.add(folder / artifact)

    with NamedTemporaryFile(dir=output.parent, prefix=".handoff-", delete=False) as temporary:
        staging = Path(temporary.name)
    try:
        with ZipFile(staging, "w", ZIP_DEFLATED) as archive:
            for file in sorted(files):
                if file.resolve() != file or not file.is_file():
                    raise ValueError(f"Missing or linked artifact: {file.relative_to(root)}")
                archive.write(file, file.relative_to(root).as_posix())
        os.replace(staging, output)
    finally:
        staging.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        export_handoff(args.data_dir, args.output)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"Could not export handoff: {error}\n")


if __name__ == "__main__":
    main()
