"""Command line interface: jarproof inspect | decompile | prompt | verify | demo | mcp."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .claims import ClaimError, load
from .decompile import decompile
from .inspect_jar import as_dicts, inspect
from .javatools import JavaNotFound
from .prompt import build as build_prompt
from .report import ICONS, write_all
from .verify import ERROR, INVALID, REFUTED, VERIFIED, verify

EXAMPLES = Path(__file__).resolve().parent / "examples"


def _print_summary(report, paths) -> None:
    c = report.counts
    width = max((len(r.id) for r in report.results), default=10)
    for r in report.results:
        print(f"{ICONS[r.verdict]} {r.verdict:<8}  {r.id:<{width}}  {r.reason}")
    print()
    print(f"{c[VERIFIED]} verified · {c[REFUTED]} refuted · {c[INVALID]} invalid · {c[ERROR]} errors")
    print(f"Report: {paths['html']}  (also report.md, report.json and tests/)")


def cmd_inspect(args) -> int:
    data = as_dicts(inspect(args.jar))
    if args.json:
        print(json.dumps(data, indent=2))
        return 0
    for cls in data:
        print(cls["name"])
        for ctor in cls["constructors"]:
            print(f"    new {ctor.replace('<init>', cls['name'].rsplit('.', 1)[-1])}")
        for m in cls["methods"]:
            print(f"    {' '.join(m['modifiers'])} {m['returns']} {m['signature']}".rstrip())
    return 0


def cmd_decompile(args) -> int:
    result = decompile(args.jar, args.class_name)
    print(result.source)
    return 0


def cmd_prompt(args) -> int:
    print(build_prompt(args.jar, args.class_name))
    return 0


def _run_verify(jar, claims_path, out, timeout, jobs) -> int:
    claims = load(claims_path)
    report = verify(jar, claims, out, timeout=timeout, jobs=jobs)
    paths = write_all(report, out)
    _print_summary(report, paths)
    return 0 if report.passed else 1


def cmd_verify(args) -> int:
    code = _run_verify(args.jar, args.claims, args.out, args.timeout, args.jobs)
    return code if args.strict else 0


def cmd_demo(args) -> int:
    jar = EXAMPLES / "legacy-bank.jar"
    claims = EXAMPLES / "legacy-bank.claims.json"
    print(f"Verifying {claims.name} against {jar.name} (6 correct claims, 7 with typical AI mistakes)\n")
    _run_verify(jar, claims, args.out, args.timeout, args.jobs)
    return 0


def cmd_mcp(_args) -> int:
    from .mcp_server import main as serve

    serve()
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="jarproof",
        description="Verified reverse engineering for Java: AI proposes what a JAR does, JarProof proves or refutes it by running it.",
    )
    p.add_argument("--version", action="version", version=f"jarproof {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("inspect", help="list classes and method signatures in a JAR")
    s.add_argument("jar")
    s.add_argument("--json", action="store_true", help="print JSON")
    s.set_defaults(func=cmd_inspect)

    s = sub.add_parser("decompile", help="decompile one class (Vineflower if configured, else javap)")
    s.add_argument("jar")
    s.add_argument("class_name", metavar="class")
    s.set_defaults(func=cmd_decompile)

    s = sub.add_parser("prompt", help="print a prompt that asks any AI assistant for claims about a class")
    s.add_argument("jar")
    s.add_argument("class_name", metavar="class")
    s.set_defaults(func=cmd_prompt)

    for name, func, help_text in (
        ("verify", cmd_verify, "test every claim against the JAR and write a report"),
        ("demo", cmd_demo, "run the bundled legacy-bank example"),
    ):
        s = sub.add_parser(name, help=help_text)
        if name == "verify":
            s.add_argument("jar")
            s.add_argument("claims", help="claims JSON file (jarproof/claims@1)")
            s.add_argument("--strict", action="store_true", help="exit 1 if any claim is refuted, invalid or errored (for CI)")
        s.add_argument("--out", default="jarproof-report", help="report folder (default: jarproof-report)")
        s.add_argument("--timeout", type=float, default=30, help="seconds per claim (default: 30)")
        s.add_argument("--jobs", type=int, default=4, help="claims checked in parallel (default: 4)")
        s.set_defaults(func=func)

    s = sub.add_parser("mcp", help="run the MCP server over stdio (needs: pip install 'jarproof[mcp]')")
    s.set_defaults(func=cmd_mcp)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ClaimError, JavaNotFound, FileNotFoundError, LookupError) as exc:
        print(f"jarproof: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
