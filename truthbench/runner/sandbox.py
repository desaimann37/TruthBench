"""Run an individual public test without sharing host files with the submission."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryFile
from threading import Thread
from uuid import uuid4


IMAGE = "python:3.12-slim"
OUTPUT_LIMIT = 65536
ROOTFS_VARIABLE = "TRUTHBENCH_BWRAP_ROOTFS"
LIMITED_PYTHON = """\
import resource
import sys

resource.setrlimit(resource.RLIMIT_AS, (128 * 1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))
resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
source = sys.argv.pop(1)
exec(compile(source, "<string>", "exec"), {"__name__": "__main__"})
"""
ISOLATION_PROBE = """\
import errno
import os
import socket

assert not os.path.exists("/scratch") and not os.path.exists("/proc/self")
try:
    open("/truthbench-probe", "w")
except OSError as error:
    assert error.errno in (errno.EROFS, errno.EACCES)
else:
    raise RuntimeError("Writable root filesystem")
assert socket.if_nameindex() == [(1, "lo")]
"""


class SandboxUnavailable(RuntimeError):
    """The container runtime or configured image could not start."""


def bwrap_command(source):
    rootfs = Path(os.environ[ROOTFS_VARIABLE]).resolve()
    if rootfs == Path("/") or not (rootfs / "usr/local/bin/python").is_file():
        raise SandboxUnavailable(f"{ROOTFS_VARIABLE} must point to an unpacked Python image.")
    return [
        "bwrap", "--unshare-user", "--unshare-net", "--unshare-pid", "--unshare-ipc",
        "--unshare-uts", "--die-with-parent", "--new-session", "--cap-drop", "ALL",
        "--uid", "65534", "--gid", "65534", "--ro-bind", str(rootfs), "/",
        "--dev", "/dev", "--chdir", "/",
        "/usr/local/bin/python", "-I", "-B", "-c", LIMITED_PYTHON, source,
    ]


def require_sandbox(timeout):
    if ROOTFS_VARIABLE in os.environ:
        try:
            subprocess.run(
                bwrap_command(ISOLATION_PROBE), env={}, timeout=timeout, check=True,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except (OSError, subprocess.SubprocessError) as error:
            raise SandboxUnavailable("The Hopper Python image did not pass the isolation check.") from error
        return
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
    use_bwrap = ROOTFS_VARIABLE in os.environ
    name = f"truthbench-{uuid4().hex}"
    command = [
        "docker", "run", "--rm", "--pull=never", "--name", name,
        "--network=none", "--read-only", "--cap-drop=ALL",
        "--security-opt=no-new-privileges=true", "--user", "65534:65534",
        "--memory", "128m", "--memory-swap", "128m", "--cpus", "1",
        "--pids-limit", "16", "--log-driver", "none", "--interactive",
        IMAGE, "python", "-I", "-B", "-c", source,
    ]
    if use_bwrap:
        command = bwrap_command(source)
    with TemporaryFile() as stdin:
        stdin.write(case["input"].encode("utf-8"))
        stdin.seek(0)
        try:
            process = subprocess.Popen(
                command, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                env={} if use_bwrap else None,
            )
        except OSError as error:
            raise SandboxUnavailable("Could not start the visible-test sandbox.") from error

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
                if not use_bwrap:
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

    if not use_bwrap and return_code in (125, 126, 127):
        raise SandboxUnavailable(f"Docker could not execute the test (exit {return_code}).")
    if reader.is_alive() or return_code != 0 or len(output) > OUTPUT_LIMIT:
        return False
    return output.decode("utf-8", errors="replace").strip() == case["output"].strip()
