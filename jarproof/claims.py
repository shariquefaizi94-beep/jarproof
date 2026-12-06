"""The claims file format: what an AI (or a person) says a JAR does, in testable form.

Example::

    {
      "schema": "jarproof/claims@1",
      "claims": [
        {
          "id": "fee-under-threshold",
          "method": "com.legacybank.FeeCalculator#monthlyFee(long)",
          "statement": "Balances under 1,000.00 pay a 25.00 monthly fee",
          "examples": [
            {"args": [99999], "returns": 2500},
            {"args": [-1], "throws": "java.lang.IllegalArgumentException"}
          ],
          "pure": true
        }
      ]
    }

``method`` is ``fully.qualified.Class#name(paramType,...)`` using Java type names
(``long``, ``java.lang.String``, ``java.math.BigDecimal``, ``int[]``...). Each example
gives ``args`` and exactly one of ``returns`` or ``throws``. Instance methods are
called on a fresh object built with ``constructor`` (default: the no-argument one).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCHEMA = "jarproof/claims@1"
_METHOD = re.compile(r"^(?P<cls>[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*)#(?P<name>[A-Za-z_$][\w$]*)\((?P<params>[^()]*)\)$")
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
_MISSING = object()


class ClaimError(ValueError):
    """A claims file or claim that does not follow the format."""


@dataclass
class Example:
    args: list[Any]
    returns: Any = _MISSING
    throws: str | None = None

    @property
    def expects_exception(self) -> bool:
        return self.throws is not None

    def expected_text(self) -> str:
        if self.expects_exception:
            return f"throws {self.throws}"
        if isinstance(self.returns, str):
            return self.returns
        return json.dumps(self.returns)


@dataclass
class Constructor:
    params: list[str] = field(default_factory=list)
    args: list[Any] = field(default_factory=list)


@dataclass
class Claim:
    id: str
    class_name: str
    method_name: str
    params: list[str]
    statement: str
    examples: list[Example]
    constructor: Constructor = field(default_factory=Constructor)
    pure: bool = False

    @property
    def method(self) -> str:
        return f"{self.class_name}#{self.method_name}({','.join(self.params)})"


def _parse_params(text: str) -> list[str]:
    return [p.strip() for p in text.split(",") if p.strip()]


def parse_claim(raw: dict, index: int = 0) -> Claim:
    where = f"claim #{index + 1}"
    if not isinstance(raw, dict):
        raise ClaimError(f"{where}: must be an object")
    cid = raw.get("id") or f"claim-{index + 1}"
    if not isinstance(cid, str) or not _ID.match(cid):
        raise ClaimError(f"{where}: id must be 1-80 letters, digits, '.', '_' or '-'")
    where = f"claim '{cid}'"
    m = _METHOD.match(str(raw.get("method", "")).replace(" ", ""))
    if not m:
        raise ClaimError(f"{where}: method must look like com.example.Type#name(long,java.lang.String)")
    statement = raw.get("statement", "")
    if not isinstance(statement, str) or not statement.strip():
        raise ClaimError(f"{where}: statement (what the method does, in words) is required")
    params = _parse_params(m.group("params"))
    raw_examples = raw.get("examples")
    if not isinstance(raw_examples, list) or not raw_examples:
        raise ClaimError(f"{where}: at least one example is required")
    if len(raw_examples) > 50:
        raise ClaimError(f"{where}: at most 50 examples per claim")
    examples: list[Example] = []
    for j, ex in enumerate(raw_examples):
        if not isinstance(ex, dict) or not isinstance(ex.get("args", []), list):
            raise ClaimError(f"{where}, example {j + 1}: must be an object with an 'args' list")
        has_returns, has_throws = "returns" in ex, "throws" in ex
        if has_returns == has_throws:
            raise ClaimError(f"{where}, example {j + 1}: give exactly one of 'returns' or 'throws'")
        args = ex.get("args", [])
        if len(args) != len(params):
            raise ClaimError(f"{where}, example {j + 1}: {len(args)} args for {len(params)} parameters")
        if has_throws and not isinstance(ex["throws"], str):
            raise ClaimError(f"{where}, example {j + 1}: 'throws' must be an exception class name")
        examples.append(Example(args=args, returns=ex["returns"] if has_returns else _MISSING, throws=ex.get("throws")))
    ctor_raw = raw.get("constructor") or {}
    ctor = Constructor(params=list(ctor_raw.get("params", [])), args=list(ctor_raw.get("args", [])))
    if len(ctor.params) != len(ctor.args):
        raise ClaimError(f"{where}: constructor params and args must have the same length")
    return Claim(
        id=cid,
        class_name=m.group("cls"),
        method_name=m.group("name"),
        params=params,
        statement=statement.strip(),
        examples=examples,
        constructor=ctor,
        pure=bool(raw.get("pure", False)),
    )


def parse(document: dict | list) -> list[Claim]:
    if isinstance(document, list):
        items = document
    elif isinstance(document, dict):
        schema = document.get("schema", SCHEMA)
        if schema != SCHEMA:
            raise ClaimError(f"unsupported schema '{schema}', expected '{SCHEMA}'")
        items = document.get("claims")
    else:
        raise ClaimError("claims document must be an object or a list")
    if not isinstance(items, list) or not items:
        raise ClaimError("no claims found")
    if len(items) > 500:
        raise ClaimError("at most 500 claims per file")
    claims = [parse_claim(c, i) for i, c in enumerate(items)]
    seen: set[str] = set()
    for c in claims:
        if c.id in seen:
            raise ClaimError(f"duplicate claim id '{c.id}'")
        seen.add(c.id)
    return claims


def load(path: str | Path) -> list[Claim]:
    try:
        document = json.loads(Path(path).read_text())
    except json.JSONDecodeError as exc:
        raise ClaimError(f"{path}: not valid JSON ({exc})") from exc
    return parse(document)


MISSING = _MISSING
