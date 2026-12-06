"""Merge saved handoffs (folders or ZIP archives) into an app data directory.

Imports never overwrite a record. Identical files are skipped, and a file that
differs from the one already present is reported as a conflict and left alone.
Run files are copied before batch manifests so a running worker never sees a
batch whose requests are missing.
"""

from dataclasses import dataclass, field
import json
import os
from pathlib import Path, PurePosixPath
import re
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZipFile

from truthbench.app.access import require_writable
from truthbench.records import is_canonical_uuid


RUN_FILE = re.compile(
    r"(request|result|audit|review|evidence)\.json|submission\.py|visible-tests-[0-9]+\.json"
)
LABEL_FILE = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}\.json")
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_TOTAL_BYTES = 64 * 1024 * 1024


@dataclass
class ImportReport:
    added: list = field(default_factory=list)
    identical: list = field(default_factory=list)
    conflicts: list = field(default_factory=list)
    rejected: list = field(default_factory=list)

    def merge(self, other):
        for name in ("added", "identical", "conflicts", "rejected"):
            getattr(self, name).extend(getattr(other, name))
        return self

    @property
    def summary(self):
        return (
            f"{len(self.added)} added, {len(self.identical)} already present, "
            f"{len(self.conflicts)} conflicts left unchanged, {len(self.rejected)} skipped"
        )


def classify(relative):
    """Return 'run' or 'batch' for an importable record path, otherwise None."""
    parts = PurePosixPath(relative).parts
    if len(parts) == 2 and parts[0] == "batches" and parts[1].endswith(".json"):
        return "batch" if is_canonical_uuid(parts[1][:-5]) else None
    if len(parts) == 3 and parts[0] == "runs" and is_canonical_uuid(parts[1]):
        return "run" if RUN_FILE.fullmatch(parts[2]) else None
    if (len(parts) == 4 and parts[0] == "runs" and is_canonical_uuid(parts[1])
            and parts[2] == "labels" and LABEL_FILE.fullmatch(parts[3])):
        return "run"
    return None


def _members_from_folder(folder):
    folder = Path(folder)
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(folder).as_posix()
        if relative.startswith(("batches/", "runs/")):
            yield relative, path.read_bytes() if path.stat().st_size <= MAX_FILE_BYTES else None


def _members_from_zip(data):
    try:
        archive = ZipFile(data)
    except BadZipFile as error:
        raise ValueError("The upload is not a ZIP archive.") from error
    with archive:
        total = 0
        for info in archive.infolist():
            if info.is_dir():
                continue
            name = info.filename
            # Accept archives that wrap the records in one top-level folder.
            parts = PurePosixPath(name).parts
            if "batches" not in parts and "runs" not in parts:
                continue
            start = min(parts.index(part) for part in ("batches", "runs") if part in parts)
            relative = "/".join(parts[start:])
            if "\\" in name or name.startswith("/") or ".." in parts:
                yield name, None
                continue
            if info.file_size > MAX_FILE_BYTES:
                yield relative, None
                continue
            total += info.file_size
            if total > MAX_TOTAL_BYTES:
                raise ValueError("The archive is larger than the import limit.")
            yield relative, archive.read(info)


def _write_bytes_atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False, prefix=".tmp-") as temporary:
        temp_path = Path(temporary.name)
        try:
            temporary.write(content)
            temporary.close()
            os.replace(temp_path, path)
        finally:
            temp_path.unlink(missing_ok=True)


def _import_members(root, members):
    root = Path(root)
    report = ImportReport()
    accepted = {"run": [], "batch": []}
    for relative, content in members:
        kind = classify(relative)
        if kind is None or content is None:
            report.rejected.append(relative)
            continue
        if relative.endswith(".json"):
            try:
                record = json.loads(content.decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                report.rejected.append(relative)
                continue
            parts = PurePosixPath(relative).parts
            expected = parts[1][:-5] if kind == "batch" else parts[1]
            key = "batch_id" if kind == "batch" else "run_id"
            if not isinstance(record, dict) or record.get(key) != expected:
                report.rejected.append(relative)
                continue
        accepted[kind].append((relative, content))

    for kind in ("run", "batch"):
        for relative, content in accepted[kind]:
            target = root / relative
            if target.is_file():
                if target.read_bytes().replace(b"\r\n", b"\n") == content.replace(b"\r\n", b"\n"):
                    report.identical.append(relative)
                else:
                    report.conflicts.append(relative)
                continue
            _write_bytes_atomic(target, content)
            report.added.append(relative)
    return report


def import_folder(root, folder):
    require_writable()
    folder = Path(folder)
    if not (folder / "batches").is_dir() and not (folder / "runs").is_dir():
        raise ValueError("The folder has no batches/ or runs/ directory.")
    return _import_members(root, _members_from_folder(folder))


def import_zip(root, data):
    """Import from a ZIP path or file-like object."""
    require_writable()
    return _import_members(root, list(_members_from_zip(data)))


def find_handoffs(repo_root):
    """Saved record folders in the repository: team handoffs and synthetic examples."""
    repo_root = Path(repo_root)
    found = []
    for pattern in ("team/*/handoffs/*", "examples/*"):
        for folder in sorted(repo_root.glob(pattern)):
            if (folder / "batches").is_dir() and (folder / "runs").is_dir():
                found.append(folder)
    return found
