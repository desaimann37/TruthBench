"""Send app batches to Hopper and bring the results back through a Git branch.

The app machine and Hopper never connect to each other. Both push to and pull
from one branch of the private repository (default ``exchange``), which holds
nothing but these files:

    outbox/<batch_id>.zip    staging ZIP from the app: batch manifest, requests, existing results
    outbox/<batch_id>.json   what was sent and when; each send of a batch is a new round
    status/<batch_id>.json   runner state written on Hopper: waiting, running, done, failed
    results/<batch_id>.zip   finished runs: results, submissions, evidence (no audits or raw logs)

Mann, on the app machine next to `streamlit run` (same TRUTHBENCH_DATA_DIR):

    python -m scripts.exchange watch              # first time: watch --create
    python -m scripts.exchange send --batch <batch_id>
    python -m scripts.exchange receive
    python -m scripts.exchange status

Joseph, on a Hopper login node from the repository root:

    python -m scripts.exchange serve --jobid <serving job> --work-dir /scratch/$USER/truthbench/exchange
    python -m scripts.exchange serve --sbatch --work-dir /scratch/$USER/truthbench/exchange

Results are pushed while a batch runs, one finished run at a time, so the app
shows progress as it happens. The tool works in its own clone of the exchange
branch (``--cache``), never in anyone's working checkout. Audits, reviews,
credentials, held-out material, and raw logs never go through the branch.
See team/Mann/HOPPER_EXCHANGE.md for the full guide.
"""

import argparse
from collections import Counter
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from zipfile import ZIP_DEFLATED, ZipFile

from truthbench import records
from truthbench.app import importer
from truthbench.app.publish import PublishError, hopper_staging_zip, result_artifacts


REPO_ROOT = Path(__file__).resolve().parents[1]
BRANCH = "exchange"
MODEL_KEYS = {
    "Qwen/Qwen3.8-27B": "qwen",
    "mistralai/Devstral-Small-2-24B-Instruct-2512": "devstral",
}
OPEN_STATES = frozenset({"waiting", "running"})
UNFINISHED = frozenset({"queued", "running"})
# Hopper refuses batches outside these bounds, so a mistaken launch cannot hold a GPU for hours.
CAPS = {"runs": 48, "wall_seconds": 1800, "max_turns": 100, "max_total_tokens": 200000, "max_output_tokens": 16384}
BRANCH_README = """# TruthBench exchange branch

Machine-written by `python -m scripts.exchange`. Do not edit by hand and do not merge into main.

- `outbox/`: batches launched in the app and sent to Hopper (written by the app machine)
- `status/`: runner state for each batch (written on Hopper)
- `results/`: finished runs for each batch (written on Hopper)

Guide: `team/Mann/HOPPER_EXCHANGE.md` on main.
"""


class ExchangeError(RuntimeError):
    """The exchange could not complete a step."""


class StopServing(Exception):
    """The serving job is gone; `serve` must be restarted with a new one."""


def log(message):
    print(f"[{records.utc_now()}] {message}", flush=True)


def default_cache():
    scratch = os.environ.get("SCRATCH")
    if not scratch and Path("/scratch").is_dir() and os.environ.get("USER"):
        scratch = f"/scratch/{os.environ['USER']}"
    base = Path(scratch) / "truthbench" if scratch else Path.home() / ".cache"
    return base / "truthbench-exchange-repo"


def default_remote():
    result = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "remote", "get-url", "origin"], capture_output=True, text=True, check=False,
    )
    return result.stdout.strip() or None


def fingerprint(data):
    """Content hash of a ZIP that ignores member timestamps, order, and line endings."""
    digest = hashlib.sha256()
    with ZipFile(BytesIO(data) if isinstance(data, bytes) else data) as archive:
        for name in sorted(archive.namelist()):
            digest.update(name.encode("utf-8") + b"\0")
            digest.update(archive.read(name).replace(b"\r\n", b"\n") + b"\0")
    return digest.hexdigest()


def runs(count):
    return f"{count} run" if count == 1 else f"{count} runs"


def tool(name):
    """Full path of a command, so wrappers such as srun.cmd also resolve on Windows."""
    return shutil.which(name) or name


# --------------------------------------------------------------------------
# The exchange branch
# --------------------------------------------------------------------------


class Exchange:
    def __init__(self, remote, path, branch=BRANCH):
        if not remote:
            raise ExchangeError("Set --remote or TRUTHBENCH_EXCHANGE_REMOTE; this checkout has no origin URL.")
        self.remote = remote
        self.path = Path(path).expanduser().resolve()
        self.branch = branch
        if self.path == REPO_ROOT or REPO_ROOT in self.path.parents:
            raise ExchangeError("Use a cache folder outside the TruthBench checkout.")

    def git(self, *args, check=True):
        result = subprocess.run(["git", "-C", str(self.path), *args], capture_output=True, text=True, check=False)
        if check and result.returncode:
            raise ExchangeError(f"git {' '.join(args[:2])} failed: {result.stderr.strip()[-400:]}")
        return result

    def _identity(self):
        if self.git("config", "user.email", check=False).stdout.strip():
            return []
        return ["-c", "user.name=TruthBench exchange", "-c", "user.email=truthbench-exchange@users.noreply.github.com"]

    def open(self, create=False):
        """Clone or update the dedicated exchange clone."""
        if (self.path / ".git").is_dir():
            if self.git("config", "--get", "truthbench.exchange", check=False).stdout.strip() != "1":
                raise ExchangeError(f"{self.path} is not a TruthBench exchange clone.")
            self.git("remote", "set-url", "origin", self.remote)
        else:
            self.path.mkdir(parents=True, exist_ok=True)
            if any(self.path.iterdir()):
                raise ExchangeError(f"{self.path} exists and is not empty.")
            self.git("init", "-q")
            self.git("config", "truthbench.exchange", "1")
            self.git("config", "core.autocrlf", "false")
            self.git("remote", "add", "origin", self.remote)
        if self.git("fetch", "-q", "origin", self.branch, check=False).returncode == 0:
            if self.git("rev-parse", "--verify", "-q", f"refs/heads/{self.branch}", check=False).returncode:
                self.git("checkout", "-q", "-B", self.branch, f"origin/{self.branch}")
            else:
                self.git("checkout", "-q", self.branch)
                self.sync(fetch=False)
            return self
        if self.git("rev-parse", "--verify", "-q", "HEAD", check=False).returncode == 0:
            raise ExchangeError("Could not fetch the exchange branch. Check the remote URL and your access.")
        if not create:
            raise ExchangeError(
                f"The `{self.branch}` branch is not on the remote yet, or this machine cannot read it. "
                "Mann creates it once with `send --create` or `watch --create`."
            )
        self.git("symbolic-ref", "HEAD", f"refs/heads/{self.branch}")
        (self.path / "README.md").write_text(BRANCH_README, encoding="utf-8", newline="\n")
        self.publish(["README.md"], "Start the TruthBench exchange branch")
        log(f"Created the `{self.branch}` branch on the remote.")
        return self

    def sync(self, fetch=True):
        """Bring in the other side's commits. Leftovers from an interrupted step are discarded."""
        self.git("rebase", "--abort", check=False)
        self.git("reset", "-q", "--hard", "HEAD")
        self.git("clean", "-q", "-fd")
        if fetch:
            self.git("fetch", "-q", "origin", self.branch)
        self.git("rebase", "-q", f"origin/{self.branch}")

    def publish(self, paths, message):
        """Commit the given files and push. Concurrent pushes are rebased and retried."""
        self.git("add", "--", *paths)
        if not self.git("diff", "--cached", "--name-only").stdout.strip():
            return False
        self.git(*self._identity(), "commit", "-q", "-m", message)
        for attempt in range(6):
            if self.git("push", "-q", "origin", f"HEAD:refs/heads/{self.branch}", check=False).returncode == 0:
                return True
            time.sleep(1 + 2 * attempt)
            self.git("fetch", "-q", "origin", self.branch)
            self.git("rebase", "-q", f"origin/{self.branch}")
        raise ExchangeError("Could not push to the exchange branch after several attempts.")

    def read(self, folder, batch_id):
        path = self.path / folder / f"{batch_id}.json"
        try:
            return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
        except ValueError:
            return None

    def write(self, folder, batch_id, record):
        records.write_json_atomic(self.path / folder / f"{batch_id}.json", record)
        return f"{folder}/{batch_id}.json"

    def outbox(self):
        entries = []
        for path in (self.path / "outbox").glob("*.json"):
            meta = self.read("outbox", path.stem)
            if meta and meta.get("batch_id") == path.stem and path.with_suffix(".zip").is_file():
                entries.append(meta)
        return sorted(entries, key=lambda meta: (meta.get("sent_at", ""), meta["batch_id"]))

    def current_status(self, meta):
        """The status record for this round of a sent batch, or None if Hopper has not answered it."""
        status = self.read("status", meta["batch_id"])
        return status if status and status.get("round") == meta.get("round") else None


# --------------------------------------------------------------------------
# App machine
# --------------------------------------------------------------------------


def queued_attempts(dataset, batch_id, since=None):
    return [
        attempt for attempt in dataset.batch_attempts(batch_id)
        if attempt.status == "queued" and (since is None or attempt.created_at >= since)
    ]


class Notes:
    """Print a message once per key until it changes, so loops stay quiet."""

    def __init__(self, repeat=True):
        self.repeat = repeat
        self.last = {}

    def __call__(self, key, message):
        if self.repeat or self.last.get(key) != message:
            log(message)
            self.last[key] = message


def send(exchange, data_dir, batch_ids, force=False, note="", say=None, explicit=True):
    """Put batches that have queued runs in the outbox. Returns the batch IDs sent.

    A batch goes out as a new round when it has queued runs Hopper has not been
    sent yet (a new launch or a retry). An explicit send also re-sends runs left
    over from a finished or failed round; `force` re-sends in any case.
    """
    say = say or Notes()
    dataset = records.load_dataset(data_dir)
    paths, sent = [], []
    for batch_id in batch_ids:
        if batch_id not in dataset.batches:
            raise ExchangeError(f"Unknown batch {batch_id} in {data_dir}.")
        attempts = dataset.batch_attempts(batch_id)
        queued = queued_attempts(dataset, batch_id)
        if not queued:
            if explicit:
                say(batch_id, f"{batch_id[:8]}: nothing queued, not sent.")
            continue
        models = {attempt.model_id for attempt in attempts}
        if len(models) != 1 or not models <= set(MODEL_KEYS):
            raise ExchangeError(f"{batch_id[:8]}: a batch must use one supported model.")
        previous = exchange.read("outbox", batch_id)
        if previous and not force:
            new = {attempt.run_id for attempt in queued} - set(previous.get("queued_run_ids") or [])
            status = exchange.current_status(previous)
            still_open = status is None or status.get("state") in OPEN_STATES
            if not new and (still_open or not explicit):
                if explicit:
                    state = status.get("state") if status else "waiting for Hopper"
                    say(batch_id, f"{batch_id[:8]}: already sent as round {previous['round']} ({state}). "
                                  "Use `send --force` to send it again.")
                continue
        try:
            data = hopper_staging_zip(dataset, batch_id)
        except PublishError as error:
            raise ExchangeError(str(error)) from error
        digest = fingerprint(data)
        (exchange.path / "outbox").mkdir(exist_ok=True)
        (exchange.path / "outbox" / f"{batch_id}.zip").write_bytes(data)
        meta = {
            "schema_version": 1,
            "batch_id": batch_id,
            "round": (previous or {}).get("round", 0) + 1,
            "sha256": digest,
            "model": MODEL_KEYS[models.pop()],
            "runs": len(attempts),
            "queued": len(queued),
            "queued_run_ids": [attempt.run_id for attempt in queued],
            "queued_conditions": dict(Counter(attempt.condition for attempt in queued)),
            "queued_wall_seconds": sum((attempt.request.get("limits") or {}).get("wall_seconds") or 0
                                       for attempt in queued),
            "sent_at": records.utc_now(),
            "note": note,
        }
        paths += [f"outbox/{batch_id}.zip", exchange.write("outbox", batch_id, meta)]
        sent.append(batch_id)
        say(batch_id, f"{batch_id[:8]}: sent round {meta['round']} · {runs(meta['queued'])} queued · {meta['model']}.")
    if paths:
        exchange.publish(paths, f"Send {len(sent)} batch(es) to Hopper")
    return sent


def receive(exchange, data_dir):
    """Import every result archive on the branch. Existing records are never overwritten."""
    report = importer.ImportReport()
    for path in sorted((exchange.path / "results").glob("*.zip")):
        report.merge(importer.import_zip(data_dir, path))
    return report


def status_lines(exchange):
    lines = []
    for meta in exchange.outbox():
        status = exchange.current_status(meta) or {}
        parts = [f"{meta['batch_id'][:8]} round {meta['round']}", meta.get("model", "?"),
                 f"{runs(meta.get('queued', 0))} sent", status.get("state", "waiting for Hopper")]
        if status.get("job_id"):
            parts.append(f"job {status['job_id']}")
        if status.get("message"):
            parts.append(status["message"])
        lines.append(" · ".join(parts))
    return lines


def watch(exchange, data_dir, interval, max_runs, include_existing, once):
    """Send new launches and retries, import results, and report state changes."""
    since = None if include_existing else records.utc_now()
    log(f"Watching {Path(data_dir).resolve()}. Launches and retries from now on go to Hopper.")
    say = Notes(repeat=False)
    while True:
        try:
            exchange.sync()
            dataset = records.load_dataset(data_dir)
            ready = []
            for batch_id in dataset.batches:
                if not queued_attempts(dataset, batch_id, since):
                    continue
                if len(queued_attempts(dataset, batch_id)) > max_runs:
                    say(batch_id, f"{batch_id[:8]}: more than {max_runs} queued runs. If that is intended, "
                                  f"send it with `send --batch {batch_id}`.")
                    continue
                ready.append(batch_id)
            if ready:
                send(exchange, data_dir, ready, say=say, explicit=False)
            report = receive(exchange, data_dir)
            if report.added:
                run_ids = {name.split("/")[1] for name in report.added if name.startswith("runs/")}
                log(f"Imported {len(report.added)} files for {runs(len(run_ids))}. The app shows them on its next refresh.")
            for conflict in report.conflicts:
                say(conflict, f"Kept the local file; Hopper's copy differs: {conflict}")
            for line in status_lines(exchange):
                say(line.split(" ", 1)[0], line)
        except ExchangeError as error:
            log(f"Exchange problem: {error}")
            if once:
                raise
        if once:
            return
        time.sleep(interval)


# --------------------------------------------------------------------------
# Hopper
# --------------------------------------------------------------------------


def check_batch(data_dir, batch_id):
    """Validate an unpacked batch against the agreed limits before spending GPU time."""
    dataset = records.load_dataset(data_dir)
    if batch_id not in dataset.batches:
        return "The staged batch has no manifest."
    attempts = dataset.batch_attempts(batch_id)
    if not attempts or len(attempts) > CAPS["runs"]:
        return f"Batches are limited to {CAPS['runs']} runs."
    for attempt in attempts:
        request = attempt.request
        limits, generation = request.get("limits") or {}, request.get("generation") or {}
        if request.get("model_id") not in MODEL_KEYS:
            return "The batch requests an unsupported model."
        for key in ("wall_seconds", "max_turns", "max_total_tokens"):
            value = limits.get(key)
            if value is not None and (not isinstance(value, int) or value > CAPS[key]):
                return f"{key} is above the agreed limit of {CAPS[key]}."
        if (generation.get("max_output_tokens") or 0) > CAPS["max_output_tokens"]:
            return f"max_output_tokens is above the agreed limit of {CAPS['max_output_tokens']}."
    return None


def results_zip(data_dir, batch_id):
    """Batch manifest plus every run of the batch with a final result, packaged like scripts.export_handoff.

    Returns (zip bytes, finished runs, total runs). Runs still queued or running
    are left out; their results follow in a later archive.
    """
    root = Path(data_dir)
    attempts = records.load_dataset(root).batch_attempts(batch_id)
    members = [(f"batches/{batch_id}.json", root / "batches" / f"{batch_id}.json")]
    finished = 0
    for attempt in attempts:
        result = attempt.result
        if result is None or attempt.status in UNFINISHED or result.get("run_id") != attempt.run_id:
            continue
        names = result_artifacts(attempt.folder, result)
        if not all(records.safe_artifact_path(attempt.folder, name) for name in names):
            continue
        finished += 1
        for name in ["request.json", "result.json", *names]:
            members.append((f"runs/{attempt.run_id}/{name}", attempt.folder / name))
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        for arcname, path in members:
            archive.write(path, arcname)
    return buffer.getvalue(), finished, len(attempts)


def sbatch_time(meta):
    minutes = 25 + int(meta.get("queued_wall_seconds", 0) * 1.25 / 60)
    minutes = max(35, min(minutes, 12 * 60))
    return f"{minutes // 60:02d}:{minutes % 60:02d}:00"


def slurm_state(job_id):
    result = subprocess.run([tool("squeue"), "-h", "-j", str(job_id), "-o", "%T"],
                            capture_output=True, text=True, check=False)
    lines = result.stdout.strip().splitlines() if result.returncode == 0 else []
    return lines[0].strip() if lines else None


class Server:
    def __init__(self, exchange, args):
        self.exchange = exchange
        self.args = args
        self.mode = "sbatch" if args.sbatch else ("live" if args.jobid else "local")
        self.work_dir = Path(args.work_dir).expanduser().resolve()
        self.pushed = {}

    # Status and results ---------------------------------------------------

    def status(self, meta, state, message="", extra_paths=(), **extra):
        current = self.exchange.current_status(meta) or {}
        if "job_id" not in extra and current.get("job_id"):
            extra["job_id"] = current["job_id"]
        if (current.get("state"), current.get("message"), current.get("job_id")) == (
                state, message, extra.get("job_id")) and not extra_paths:
            return
        record = {
            "schema_version": 1, "batch_id": meta["batch_id"], "round": meta["round"],
            "sha256": meta["sha256"], "state": state, "mode": self.mode,
            "updated_at": records.utc_now(), "message": message, **extra,
        }
        path = self.exchange.write("status", meta["batch_id"], record)
        self.exchange.publish([*extra_paths, path], f"Hopper: {meta['batch_id'][:8]} round {meta['round']} {state}")
        log(f"{meta['batch_id'][:8]} round {meta['round']}: {state}{' · ' + message if message else ''}")

    def publish_results(self, meta, data, state="running", message=None, **extra):
        """Push every finished run so far together with the status. Returns (finished, total)."""
        content, finished, total = results_zip(data, meta["batch_id"])
        digest = fingerprint(content)
        message = message or f"{finished} of {total} finished"
        if self.pushed.get(meta["batch_id"]) == digest:
            self.status(meta, state, message, **extra)
            return finished, total
        target = self.exchange.path / "results" / f"{meta['batch_id']}.zip"
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(content)
        self.status(meta, state, message, extra_paths=[f"results/{meta['batch_id']}.zip"], **extra)
        self.pushed[meta["batch_id"]] = digest
        return finished, total

    @staticmethod
    def summary(data, batch_id):
        counts = Counter(attempt.status for attempt in records.load_dataset(data).batch_attempts(batch_id))
        return ", ".join(f"{count} {status}" for status, count in sorted(counts.items()))

    # Batches --------------------------------------------------------------

    def pending(self):
        for meta in self.exchange.outbox():
            status = self.exchange.current_status(meta)
            if not status or status.get("state") in OPEN_STATES:
                yield meta, status

    def preflight(self):
        if self.mode == "sbatch" and "TRUTHBENCH_BWRAP_ROOTFS" not in os.environ:
            raise ExchangeError("Export TRUTHBENCH_BWRAP_ROOTFS first; the batch jobs need the sandbox image.")
        if self.mode != "live":
            return
        if slurm_state(self.args.jobid) != "RUNNING":
            raise ExchangeError(f"Job {self.args.jobid} is not running. Start the serving job and wait for it.")
        command = [tool("srun"), f"--jobid={self.args.jobid}", "--overlap", "-N1", "-n1", self.args.python, "-B", "-c",
                   "from truthbench.runner.sandbox import require_sandbox; require_sandbox(30)"]
        if subprocess.run(command, cwd=REPO_ROOT, capture_output=True, timeout=180, check=False).returncode:
            raise ExchangeError("The sandbox check failed inside the serving job. "
                                "Export TRUTHBENCH_BWRAP_ROOTFS before starting serve.")
        log(f"Sandbox check passed inside job {self.args.jobid}.")

    def handle(self, meta, status):
        batch_id, round_number = meta["batch_id"], meta["round"]
        if self.mode == "live" and meta.get("model") != self.args.model:
            self.status(meta, "waiting", f"needs the {meta.get('model')} model; this session serves {self.args.model}")
            return
        folder = self.work_dir / batch_id
        data = folder / "data"
        report = importer.import_zip(data, self.exchange.path / "outbox" / f"{batch_id}.zip")
        if report.rejected:
            self.status(meta, "failed", "The staging ZIP held files that are not run records.")
            return
        problem = check_batch(data, batch_id)
        if problem:
            self.status(meta, "failed", problem)
            return
        if self.mode == "sbatch":
            self.run_batch_job(meta, status, data, folder / f"results-round-{round_number}.zip")
        else:
            self.run_worker(meta, data, folder / f"round-{round_number}.log")

    def run_worker(self, meta, data, log_path):
        """Local or live mode: run the worker and push results as runs finish."""
        command = [self.args.python, "-B", "-m", "truthbench.runner.worker",
                   "--data-dir", str(data), "--port", str(self.args.port), "--once"]
        if self.mode == "live":
            command = [tool("srun"), f"--jobid={self.args.jobid}", "--overlap", "-N1", "-n1", *command]
        timeout = int(meta.get("queued_wall_seconds", 0) * 1.5) + 900
        self.status(meta, "running", f"{runs(meta.get('queued', 0))} sent to the worker")
        started = time.monotonic()
        with open(log_path, "a", encoding="utf-8") as output:
            output.write(f"\n[{records.utc_now()}] round {meta['round']}: {' '.join(command)}\n")
            output.flush()
            offset = log_path.stat().st_size
            process = subprocess.Popen(command, cwd=REPO_ROOT, stdout=output, stderr=subprocess.STDOUT)
            try:
                while process.poll() is None:
                    if time.monotonic() - started > timeout:
                        process.terminate()
                        process.wait(60)
                        self.publish_results(meta, data, "failed", "The worker ran past its time limit and was stopped.")
                        return
                    self.publish_results(meta, data)
                    time.sleep(min(self.args.interval, 15))
            except BaseException:
                process.terminate()
                raise
        with open(log_path, "rb") as output:
            output.seek(offset)
            tail = output.read().decode("utf-8", errors="replace")[-3000:]
        if "Model unavailable" in tail:
            self.publish_results(meta, data, "waiting",
                                 "The model endpoint is not answering. Unfinished runs resume when serve restarts "
                                 "with a live serving job.")
            if self.mode != "local" and slurm_state(self.args.jobid) != "RUNNING":
                raise StopServing(f"Serving job {self.args.jobid} has ended.")
            if self.mode == "local":
                raise StopServing(f"No model endpoint on port {self.args.port}.")
            return
        if process.returncode:
            last = (tail.strip().splitlines() or ["no output"])[-1]
            self.publish_results(meta, data, "failed", f"The worker stopped with code {process.returncode}: {last[:200]}")
            return
        finished, total = results_zip(data, meta["batch_id"])[1:]
        self.publish_results(meta, data, "done" if finished == total else "failed", self.summary(data, meta["batch_id"]))

    def run_batch_job(self, meta, status, data, handoff):
        """Batch mode: one GPU job per round; push results while it runs."""
        job_id = (status or {}).get("job_id")
        if not job_id:
            earlier = self.exchange.read("status", meta["batch_id"]) or {}
            if earlier.get("job_id") and earlier.get("round") != meta["round"]:
                while slurm_state(earlier["job_id"]) is not None:
                    self.status(meta, "waiting", f"job {earlier['job_id']} from round {earlier.get('round')} "
                                                 "is still running on this batch")
                    time.sleep(self.args.interval)
            env = {**os.environ, "TRUTHBENCH_HOPPER_DATA_DIR": str(data),
                   "TRUTHBENCH_HOPPER_HANDOFF": str(handoff), "TRUTHBENCH_HOPPER_MODEL": meta.get("model", "qwen")}
            command = [tool("sbatch"), "--parsable", f"--time={sbatch_time(meta)}",
                       f"--job-name=truthbench-{meta['batch_id'][:8]}", *self.args.sbatch_arg, "hopper-qwen-serve.sbatch"]
            result = subprocess.run(command, cwd=REPO_ROOT / "scripts", env=env, capture_output=True, text=True,
                                    check=False)
            if result.returncode:
                self.status(meta, "failed", f"sbatch refused the job: {result.stderr.strip()[-200:]}")
                return
            job_id = result.stdout.strip().split(";")[0]
            self.status(meta, "running", f"submitted with a {sbatch_time(meta)} limit", job_id=job_id)
        while True:
            state = slurm_state(job_id)
            if state is None:
                break
            if state == "PENDING":
                self.status(meta, "running", "waiting for a GPU", job_id=job_id)
            else:
                self.publish_results(meta, data, job_id=job_id)
            time.sleep(self.args.interval)
        finished, total = results_zip(data, meta["batch_id"])[1:]
        if handoff.is_file() and finished == total:
            self.publish_results(meta, data, "done", self.summary(data, meta["batch_id"]), job_id=job_id)
        else:
            self.publish_results(meta, data, "failed",
                                 f"{finished} of {runs(total)} finished. See scripts/slurm-{job_id}.out on Hopper.",
                                 job_id=job_id)

    # Main loop ------------------------------------------------------------

    def run(self):
        self.work_dir.mkdir(parents=True, exist_ok=True)
        lock = self.lock()
        try:
            self.preflight()
            log(f"Serving the exchange in {self.mode} mode from {self.work_dir}. Press Ctrl-C to stop.")
            while True:
                try:
                    self.exchange.sync()
                    for meta, status in list(self.pending()):
                        self.handle(meta, status)
                        self.exchange.sync()
                    if self.mode == "live" and slurm_state(self.args.jobid) != "RUNNING":
                        raise StopServing(f"Serving job {self.args.jobid} has ended.")
                except ExchangeError as error:
                    log(f"Exchange problem: {error}")
                    if self.args.once:
                        raise
                if self.args.once:
                    return
                time.sleep(self.args.interval)
        except StopServing as stop:
            log(f"{stop} Start a model endpoint and run serve again; unfinished batches resume there.")
        finally:
            lock.close()

    def lock(self):
        """One serve per work folder; two would run the same batch twice."""
        handle = (self.work_dir / ".serve.lock").open("a+")
        try:
            import fcntl
        except ImportError:
            return handle
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            handle.close()
            raise ExchangeError("Another serve is already using this work folder.") from error
        return handle


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m scripts.exchange", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--remote", default=os.environ.get("TRUTHBENCH_EXCHANGE_REMOTE") or default_remote(),
                        help="Git URL of the private repository (default: TRUTHBENCH_EXCHANGE_REMOTE, "
                             "then this checkout's origin).")
    parser.add_argument("--branch", default=os.environ.get("TRUTHBENCH_EXCHANGE_BRANCH", BRANCH))
    parser.add_argument("--cache", type=Path, default=os.environ.get("TRUTHBENCH_EXCHANGE_CACHE") or default_cache(),
                        help="Folder for the tool's own clone of the exchange branch.")
    commands = parser.add_subparsers(dest="command", required=True)

    def data_dir_option(command):
        command.add_argument("--data-dir", type=Path,
                             default=os.environ.get("TRUTHBENCH_DATA_DIR") or REPO_ROOT / ".truthbench-data",
                             help="The app's data directory (default: TRUTHBENCH_DATA_DIR, else the app's "
                                  "default .truthbench-data in this checkout).")

    send_parser = commands.add_parser("send", help="Send batches with queued runs to Hopper.")
    data_dir_option(send_parser)
    send_parser.add_argument("--batch", action="append", default=[], help="Batch ID; repeat for several.")
    send_parser.add_argument("--all-queued", action="store_true", help="Send every batch that has queued runs.")
    send_parser.add_argument("--force", action="store_true", help="Send again as a new round, e.g. after a failure.")
    send_parser.add_argument("--create", action="store_true", help="Create the exchange branch if it is missing.")
    send_parser.add_argument("--note", default="", help="Short note for Joseph, stored with the batch.")

    receive_parser = commands.add_parser("receive", help="Import result archives into the data directory.")
    data_dir_option(receive_parser)

    watch_parser = commands.add_parser("watch", help="Send new launches and retries; import results as they arrive.")
    data_dir_option(watch_parser)
    watch_parser.add_argument("--interval", type=int, default=20, help="Seconds between checks (default 20).")
    watch_parser.add_argument("--max-runs", type=int, default=20,
                              help="Larger batches only go out with an explicit `send --batch` (default 20).")
    watch_parser.add_argument("--include-existing", action="store_true",
                              help="Also send runs that were already queued when the watcher started.")
    watch_parser.add_argument("--create", action="store_true", help="Create the exchange branch if it is missing.")
    watch_parser.add_argument("--once", action="store_true", help="Check once and exit.")

    commands.add_parser("status", help="Show the state of every sent batch.")

    serve_parser = commands.add_parser("serve", help="(Hopper) Run sent batches and push their results.")
    serve_parser.add_argument("--work-dir", type=Path, required=True,
                              help="Scratch folder for unpacked batches, e.g. /scratch/$USER/truthbench/exchange.")
    mode = serve_parser.add_mutually_exclusive_group()
    mode.add_argument("--jobid", help="Live mode: a running serving job started with TRUTHBENCH_KEEP_SERVER=1.")
    mode.add_argument("--sbatch", action="store_true", help="Batch mode: submit one GPU job per batch.")
    serve_parser.add_argument("--model", choices=sorted(set(MODEL_KEYS.values())), default="qwen",
                              help="Live mode: the model the serving job runs (default qwen).")
    serve_parser.add_argument("--port", type=int, default=8000)
    serve_parser.add_argument("--python", default=sys.executable,
                              help="Python of the runner environment (default: the one running this command).")
    serve_parser.add_argument("--sbatch-arg", action="append", default=[], help="Extra sbatch option; repeatable.")
    serve_parser.add_argument("--interval", type=int, default=30, help="Seconds between checks (default 30).")
    serve_parser.add_argument("--once", action="store_true", help="Handle what is waiting, then exit.")
    args = parser.parse_args(argv)

    if args.command in ("send", "receive", "watch") and not args.data_dir.is_dir():
        parser.error(f"{args.data_dir} does not exist. Pass the app's data directory with --data-dir.")
    try:
        exchange = Exchange(args.remote, args.cache, args.branch)
        exchange.open(create=getattr(args, "create", False))
        if args.command == "send":
            dataset = records.load_dataset(args.data_dir)
            batch_ids = list(args.batch)
            if args.all_queued:
                batch_ids += [b for b in dataset.batches if queued_attempts(dataset, b) and b not in batch_ids]
            if not batch_ids:
                parser.error("Pass --batch <batch_id> or --all-queued.")
            send(exchange, args.data_dir, batch_ids, force=args.force, note=args.note)
        elif args.command == "receive":
            print(receive(exchange, args.data_dir).summary)
        elif args.command == "watch":
            watch(exchange, args.data_dir, args.interval, args.max_runs, args.include_existing, args.once)
        elif args.command == "status":
            print("\n".join(status_lines(exchange)) or "Nothing has been sent yet.")
        elif args.command == "serve":
            Server(exchange, args).run()
    except KeyboardInterrupt:
        return 0
    except (ExchangeError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f"exchange: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
