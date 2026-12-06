"""Decompile a class from a JAR.

Uses Vineflower when it is available (set JARPROOF_VINEFLOWER to the path of a
vineflower.jar), and otherwise falls back to the JDK's javap bytecode listing so
that JarProof works with nothing but a JDK installed.
"""
from __future__ import annotations

import os
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

from .javatools import run, tool


@dataclass
class Decompiled:
    class_name: str
    engine: str
    source: str


def vineflower_path() -> str | None:
    path = os.environ.get("JARPROOF_VINEFLOWER")
    return path if path and Path(path).is_file() else None


def decompile(jar: str | Path, class_name: str) -> Decompiled:
    vf = vineflower_path()
    if vf:
        return _vineflower(Path(jar), class_name, vf)
    return _javap(Path(jar), class_name)


def _javap(jar: Path, class_name: str) -> Decompiled:
    result = run([tool("javap"), "-p", "-c", "-constants", "-cp", str(jar), class_name], timeout=60)
    if result.returncode != 0:
        raise LookupError(f"javap could not read {class_name}: {result.stderr.strip()[:300]}")
    note = (
        "// JarProof: Vineflower not configured, showing JDK javap bytecode instead.\n"
        "// Set JARPROOF_VINEFLOWER=/path/to/vineflower.jar for Java source output.\n"
    )
    return Decompiled(class_name, "javap", note + result.stdout)


def _vineflower(jar: Path, class_name: str, vf: str) -> Decompiled:
    entry = class_name.replace(".", "/") + ".class"
    with tempfile.TemporaryDirectory(prefix="jarproof-") as tmp:
        tmp_path = Path(tmp)
        with zipfile.ZipFile(jar) as zf:
            members = [n for n in zf.namelist() if n == entry or n.startswith(entry[:-6] + "$")]
            if not members:
                raise LookupError(f"{class_name} is not in {jar.name}")
            for name in members:
                zf.extract(name, tmp_path / "in")
        out = tmp_path / "out"
        out.mkdir()
        result = run(
            [tool("java"), "-jar", vf, "-dgs=1", "-e=" + str(jar), str(tmp_path / "in" / entry), str(out)],
            timeout=120,
        )
        produced = list(out.rglob(class_name.rsplit(".", 1)[-1] + ".java"))
        if result.returncode != 0 or not produced:
            raise RuntimeError(f"Vineflower failed for {class_name}: {result.stderr.strip()[:300]}")
        return Decompiled(class_name, "vineflower", produced[0].read_text())
