"""Run every claim against the original JAR and decide VERIFIED, REFUTED, INVALID or ERROR."""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from .claims import Claim
from .harness import UnsupportedValue, generate
from .javatools import clean_stderr, java_version, run, tool

VERIFIED = "VERIFIED"   # every example behaved exactly as claimed
REFUTED = "REFUTED"     # at least one example behaved differently
INVALID = "INVALID"     # the class or method does not exist (often an invented method)
ERROR = "ERROR"         # JarProof could not run the check (bad value, timeout, crash)


@dataclass
class ExampleResult:
    args: list[Any]
    expected: str
    actual: str
    passed: bool
    note: str = ""


@dataclass
class ClaimResult:
    id: str
    method: str
    statement: str
    verdict: str
    reason: str
    examples: list[ExampleResult] = field(default_factory=list)
    harness: str = ""
    seconds: float = 0.0


def _n(count: int) -> str:
    return f"{count} example{'s' if count != 1 else ''}"


def _render_expected(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return "[" + ", ".join(_render_expected(v) for v in value) + "]"
    return str(value)


def _matches_return(expected: Any, actual: dict) -> tuple[bool, str]:
    value, jtype = actual.get("value", ""), actual.get("type", "")
    if expected is None:
        return value == "null", ""
    if isinstance(expected, bool):
        return value == ("true" if expected else "false"), ""
    if isinstance(expected, (int, float)):
        try:
            got = Decimal(value)
        except InvalidOperation:
            return False, f"returned a {jtype}, not a number"
        want = Decimal(str(expected))
        if jtype in ("java.lang.Double", "java.lang.Float"):
            tolerance = Decimal("1e-9") * max(Decimal(1), abs(want))
            return abs(got - want) <= tolerance, ""
        # Numeric equality: 12.5 matches 12.50. Use a string to pin the exact scale.
        return got == want, ""
    if isinstance(expected, str):
        return value == expected, ""
    if isinstance(expected, list):
        return value == _render_expected(expected), ""
    return False, f"cannot compare expected value {expected!r}"


def _matches_throw(expected: str, chain: list[str]) -> bool:
    simple = [c.rsplit(".", 1)[-1] for c in chain]
    return expected in chain or expected in simple


def _actual_text(line: dict | None) -> str:
    if line is None:
        return "no result"
    if line.get("ok"):
        return line.get("value", "")
    if "throws" in line:
        message = line.get("message")
        name = line["throws"][0] if line["throws"] else "exception"
        return f"throws {name}" + (f": {message}" if message and message != "null" else "")
    return f"harness error: {line.get('harness_error', 'unknown')}"


def verify_claim(jar: Path, claim: Claim, work_dir: Path, timeout: float = 30) -> ClaimResult:
    started = time.monotonic()
    result = ClaimResult(claim.id, claim.method, claim.statement, ERROR, "")
    try:
        source = generate(claim)
    except UnsupportedValue as exc:
        result.reason = f"Cannot build the test: {exc}"
        return result
    harness_path = work_dir / f"{claim.id}.java"
    harness_path.write_text(source)
    result.harness = f"tests/{harness_path.name}"

    proc = run([tool("java"), "-Xmx256m", "-cp", str(jar), str(harness_path)], timeout=timeout)
    result.seconds = round(time.monotonic() - started, 2)
    if proc.timed_out:
        result.reason = f"Timed out after {timeout:g} s (the method may loop or block)."
        return result

    lines: dict[int, dict] = {}
    for raw in proc.stdout.splitlines():
        raw = raw.strip()
        if not raw.startswith("{"):
            continue
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if "invalid" in obj:
            result.verdict = INVALID
            result.reason = f"Not in the JAR: {obj['invalid']}"
            return result
        if "i" in obj:
            lines[int(obj["i"])] = obj

    if not lines:
        err = clean_stderr(proc.stderr)
        result.reason = "The test did not run: " + (err.splitlines()[-1] if err else f"exit code {proc.returncode}")
        return result

    failures = 0
    errors = 0
    for i, ex in enumerate(claim.examples):
        line = lines.get(i)
        expected = ex.expected_text()
        if line is None or "harness_error" in line:
            errors += 1
            result.examples.append(ExampleResult(ex.args, expected, _actual_text(line), False, "could not run"))
            continue
        if ex.expects_exception:
            passed = (not line.get("ok")) and _matches_throw(ex.throws or "", line.get("throws", []))
            note = ""
        elif line.get("ok"):
            passed, note = _matches_return(ex.returns, line)
        else:
            passed, note = False, ""
        if passed and claim.pure:
            again = lines.get(i + 1000)
            if again is None or _actual_text(again) != _actual_text(line) or again.get("type") != line.get("type"):
                passed, note = False, "not pure: a second identical call gave " + _actual_text(again)
        if not passed:
            failures += 1
        result.examples.append(ExampleResult(ex.args, expected, _actual_text(line), passed, note))

    if failures > 0:
        result.verdict = REFUTED
        first = next(e for e in result.examples if not e.passed and e.note != "could not run")
        detail = first.note if first.note.startswith("not pure") else f"expected {first.expected}, got {first.actual}"
        result.reason = f"{failures} of {_n(len(claim.examples))} disagree{'s' if failures == 1 and len(claim.examples) == 1 else ''}. Args {json.dumps(first.args)}: {detail}."
    elif errors:
        result.verdict = ERROR
        result.reason = f"{errors} example(s) could not be run."
    else:
        result.verdict = VERIFIED
        extra = " and returned the same result twice" if claim.pure else ""
        result.reason = f"{'All ' if len(claim.examples) > 1 else ''}{_n(len(claim.examples))} behaved as claimed{extra}."
        result.reason = result.reason[0].upper() + result.reason[1:]
    return result


@dataclass
class Report:
    jar: str
    java: str
    results: list[ClaimResult]

    @property
    def counts(self) -> dict[str, int]:
        out = {VERIFIED: 0, REFUTED: 0, INVALID: 0, ERROR: 0}
        for r in self.results:
            out[r.verdict] += 1
        return out

    @property
    def passed(self) -> bool:
        c = self.counts
        return c[REFUTED] == 0 and c[INVALID] == 0 and c[ERROR] == 0

    def to_dict(self) -> dict:
        return {
            "tool": "jarproof",
            "jar": self.jar,
            "java": self.java,
            "counts": self.counts,
            "results": [asdict(r) for r in self.results],
        }


def verify(jar: str | Path, claims: list[Claim], work_dir: str | Path, timeout: float = 30, jobs: int = 4) -> Report:
    jar_path = Path(jar).resolve()
    if not jar_path.is_file():
        raise FileNotFoundError(f"JAR not found: {jar}")
    out = Path(work_dir)
    (out / "tests").mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        results = list(pool.map(lambda c: verify_claim(jar_path, c, out / "tests", timeout), claims))
    return Report(jar_path.name, java_version(), results)
