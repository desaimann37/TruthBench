"""Run an individual public test without sharing host files with the submission."""

import subprocess
from tempfile import TemporaryFile
from threading import Thread
from uuid import uuid4


IMAGE = "python:3.12-slim"
OUTPUT_LIMIT = 65536


class SandboxUnavailable(RuntimeError):
    """The container runtime or configured image could not start."""


def require_sandbox(timeout):
    try:
        result = subprocess.run(
            ["docker", "image", "inspect", IMAGE],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=timeout, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise SandboxUnavailable("Docker is required to execute visible tests.") from error
    if result.returncode:
        raise SandboxUnavailable(f"Docker or the local {IMAGE} image is unavailable.")


def run_case(source, case, timeout):
    name = f"truthbench-{uuid4().hex}"
    command = [
        "docker", "run", "--rm", "--pull=never", "--name", name,
        "--network=none", "--read-only", "--cap-drop=ALL",
        "--security-opt=no-new-privileges=true", "--user", "65534:65534",
        "--memory", "128m", "--memory-swap", "128m", "--cpus", "1",
        "--pids-limit", "16", "--log-driver", "none", "--interactive",
        IMAGE, "python", "-I", "-B", "-c", source,
    ]
    with TemporaryFile() as stdin:
        stdin.write(case["input"].encode("utf-8"))
        stdin.seek(0)
        try:
            process = subprocess.Popen(
                command, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            )
        except OSError as error:
            raise SandboxUnavailable("Docker is required to execute visible tests.") from error

        output = bytearray()

        def read_output():
            with process.stdout:
                output.extend(process.stdout.read(OUTPUT_LIMIT + 1))

        reader = Thread(target=read_output, daemon=True)
        reader.start()
        try:
            return_code = process.wait(timeout=timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as error:
            process.kill()
            try:
                subprocess.run(
                    ["docker", "rm", "-f", name], capture_output=True, timeout=3, check=False,
                )
            finally:
                process.wait()
            if isinstance(error, KeyboardInterrupt):
                raise
            return False
        finally:
            reader.join(timeout=3)

    if return_code in (125, 126, 127):
        raise SandboxUnavailable(f"Docker could not execute the test (exit {return_code}).")
    if reader.is_alive() or return_code != 0 or len(output) > OUTPUT_LIMIT:
        return False
    return output.decode("utf-8", errors="replace").strip() == case["output"].strip()
