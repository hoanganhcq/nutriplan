"""Shared prerequisites and process environment for local QA."""

import os
import shutil
import socket
from pathlib import Path

_PROCESS_VARIABLES = {
    "PATH",
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "PATHEXT",
    "TMP",
    "TEMP",
    "TMPDIR",
    "USERPROFILE",
    "HOME",
    "LOCALAPPDATA",
    "APPDATA",
    "PROGRAMFILES",
    "PROGRAMFILES(X86)",
    "PROGRAMDATA",
}


def process_environment():
    return {
        key: value
        for key, value in os.environ.items()
        if key.upper() in _PROCESS_VARIABLES
    }


def mysql_binary():
    if binary := shutil.which("mysqld"):
        return binary
    if os.name == "nt" and (program_files := os.environ.get("ProgramFiles")):
        candidates = (Path(program_files) / "MySQL").glob(
            "MySQL Server */bin/mysqld.exe"
        )
        return next(
            (str(path) for path in sorted(candidates, reverse=True) if path.is_file()),
            None,
        )
    return None


def loopback_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]
