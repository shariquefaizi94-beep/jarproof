"""List the classes and method signatures inside a JAR using the JDK's javap."""
from __future__ import annotations

import re
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .javatools import run, tool

_METHOD = re.compile(
    r"^\s*(?P<mods>(?:(?:public|protected|private|static|final|synchronized|native|abstract|default|strictfp)\s+)*)"
    r"(?:<[^>]+>\s+)?(?P<ret>[\w.$\[\]<>?, ]+?)\s+(?P<name>[\w$]+)\((?P<params>[^)]*)\)"
)
_CTOR = re.compile(
    r"^\s*(?P<mods>(?:(?:public|protected|private)\s+)*)(?P<name>[\w.$]+)\((?P<params>[^)]*)\)"
)


@dataclass
class MethodInfo:
    name: str
    params: list[str]
    returns: str
    modifiers: list[str]

    @property
    def signature(self) -> str:
        return f"{self.name}({','.join(self.params)})"


@dataclass
class ClassInfo:
    name: str
    methods: list[MethodInfo] = field(default_factory=list)
    constructors: list[MethodInfo] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "constructors": [m.signature for m in self.constructors],
            "methods": [
                {"signature": m.signature, "returns": m.returns, "modifiers": m.modifiers} for m in self.methods
            ],
        }


def list_classes(jar: str | Path) -> list[str]:
    """Return fully qualified names of the top-level and nested classes in a JAR."""
    with zipfile.ZipFile(jar) as zf:
        names = [
            n[:-6].replace("/", ".")
            for n in zf.namelist()
            if n.endswith(".class") and not n.startswith("META-INF/") and n != "module-info.class"
        ]
    return sorted(names)


def _split_params(params: str) -> list[str]:
    params = re.sub(r"<[^<>]*>", "", params)  # drop generics
    return [p.strip() for p in params.split(",") if p.strip()]


def describe(jar: str | Path, class_name: str) -> ClassInfo:
    """Describe one class: constructors and methods, private ones included."""
    result = run([tool("javap"), "-p", "-cp", str(jar), class_name], timeout=60)
    if result.returncode != 0:
        raise LookupError(f"javap could not read {class_name}: {result.stderr.strip()[:300]}")
    info = ClassInfo(class_name)
    simple = class_name.rsplit(".", 1)[-1]
    for raw in result.stdout.splitlines():
        line = raw.strip().rstrip(";")
        if not line or line.startswith(("Compiled from", "}")) or line.endswith("{"):
            continue
        if "static {}" in line:
            continue
        ctor = _CTOR.match(line)
        if ctor and ctor.group("name").rsplit(".", 1)[-1] in (simple, class_name):
            info.constructors.append(
                MethodInfo("<init>", _split_params(ctor.group("params")), simple, ctor.group("mods").split())
            )
            continue
        m = _METHOD.match(line)
        if m:
            info.methods.append(
                MethodInfo(m.group("name"), _split_params(m.group("params")), m.group("ret").strip(), m.group("mods").split())
            )
    return info


def inspect(jar: str | Path) -> list[ClassInfo]:
    return [describe(jar, c) for c in list_classes(jar)]


def as_dicts(classes: list[ClassInfo]) -> list[dict]:
    return [c.to_dict() for c in classes]


def method_exists(jar: str | Path, class_name: str, name: str, params: list[str]) -> bool:
    try:
        info = describe(jar, class_name)
    except LookupError:
        return False
    return any(m.name == name and m.params == params for m in info.methods)


__all__ = ["ClassInfo", "MethodInfo", "list_classes", "describe", "inspect", "as_dicts", "method_exists", "asdict"]
