"""Locate and run the JDK tools JarProof needs (java, javap)."""
from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


class JavaNotFound(RuntimeError):
    """Raised when a required JDK tool cannot be found."""


def tool(name: str) -> str:
    """Return the path of a JDK tool, preferring $JAVA_HOME/bin."""
    home = os.environ.get("JAVA_HOME")
    if home:
        candidate = Path(home) / "bin" / name
        if candidate.exists():
            return str(candidate)
    found = shutil.which(name)
    if not found:
        raise JavaNotFound(f"'{name}' was not found. Install a JDK 17+ and put it on PATH or set JAVA_HOME.")
    return found


@dataclass
class Completed:
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool = False


def run(args: list[str], *, timeout: float = 60, cwd: str | Path | None = None) -> Completed:
    """Run a command without a shell and capture its output."""
    env = dict(os.environ)
    # Keep JVM banner noise ("Picked up JAVA_TOOL_OPTIONS ...") out of the parsed output.
    try:
        proc = subprocess.run(
            args, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, check=False
        )
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode() if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return Completed(-1, out, err, timed_out=True)
    return Completed(proc.returncode, proc.stdout, proc.stderr)


def clean_stderr(text: str) -> str:
    """Drop JVM environment banners such as 'Picked up JAVA_TOOL_OPTIONS'."""
    return "\n".join(line for line in text.splitlines() if not line.startswith("Picked up ")).strip()


def java_version() -> str:
    result = run([tool("java"), "-version"], timeout=20)
    lines = clean_stderr(result.stderr or result.stdout).splitlines()
    return lines[0] if lines else "unknown"
