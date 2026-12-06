"""View-only mode for a shared copy of the app.

Set ``TRUTHBENCH_READ_ONLY=1`` to serve the app to people who should look
but not change anything. The screens hide their launch, retry, import, and
save controls, and every app function that writes to the data directory
refuses, so a missed control still cannot change the records. The data
directory is fixed to ``TRUTHBENCH_DATA_DIR`` and the runner controls,
which probe local ports, are hidden.
"""

import os


NOTE = "View-only copy. Launching, retries, imports, and saving are turned off."


class ReadOnlyError(PermissionError):
    """A write was attempted in a view-only copy."""


def read_only():
    return os.environ.get("TRUTHBENCH_READ_ONLY", "").strip().lower() in {"1", "true", "yes", "on"}


def require_writable():
    if read_only():
        raise ReadOnlyError("This is a view-only copy of TruthBench, so nothing can be saved here.")
