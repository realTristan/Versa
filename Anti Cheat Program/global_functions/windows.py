import contextlib
import re
import subprocess
import sys

COMMAND_TIMEOUT = 60  # Seconds
UUID_PATTERN = re.compile(r"\b[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}\b")


@contextlib.contextmanager
def com_initialized():
    """Initialize COM for the current thread. WMI needs this outside of the main thread"""
    import pythoncom

    pythoncom.CoInitialize()

    try:
        yield
    finally:
        pythoncom.CoUninitialize()


def get_command_encoding():
    if sys.platform == "win32":
        return "oem"

    return "utf-8"


def run_command(*args: str):
    """
    Run a command and return its output, or None if it couldn't be run.
    wmic is no longer installed by default on newer versions of Windows 11.
    """
    try:
        result = subprocess.run(
            args,
            capture_output=True,
            timeout=COMMAND_TIMEOUT,
            encoding=get_command_encoding(),
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return None

    if result.returncode != 0:
        return None

    # wmic ends its lines with \r\r\n
    output = result.stdout.replace("\r", "").strip()
    return output or None


def parse_uuid(output: str):
    """Get the uuid from the output of "wmic csproduct get uuid" """
    match = UUID_PATTERN.search(output)

    if match is None:
        return None

    return match.group(0).replace("-", "")
