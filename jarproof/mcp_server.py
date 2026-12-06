"""MCP server so agents such as Claude Code or Cursor can use JarProof directly.

Tools:
  jarproof_inspect    list classes and method signatures in a JAR
  jarproof_decompile  decompile one class
  jarproof_verify     test claims against the JAR; returns verdicts with evidence

Run with ``jarproof mcp`` (stdio). The agent proposes; JarProof's verdicts come from
running the JAR, never from the model.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from .claims import ClaimError, parse
from .decompile import decompile
from .inspect_jar import as_dicts, inspect
from .report import write_all
from .verify import verify

try:  # MCP Python SDK 2.x
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:
    try:  # MCP Python SDK 1.x
        from mcp.server.fastmcp import FastMCP as _Server
    except ImportError as exc:  # pragma: no cover - exercised only without the extra
        raise SystemExit("The MCP server needs the 'mcp' package: pip install 'jarproof[mcp]'") from exc

server = _Server(
    "jarproof",
    instructions=(
        "JarProof checks claims about what Java code in a JAR does by running the JAR. "
        "Workflow: jarproof_inspect -> jarproof_decompile -> write claims with concrete examples -> "
        "jarproof_verify. Report verdicts as returned; a REFUTED or INVALID claim is not a fact."
    ),
)


def _jar(path: str) -> Path:
    p = Path(path).expanduser().resolve()
    if not p.is_file() or p.suffix.lower() not in (".jar", ".war", ".ear", ".zip"):
        raise ValueError(f"not a JAR file: {path}")
    return p


@server.tool()
def jarproof_inspect(jar_path: str) -> str:
    """List the classes, constructors and method signatures (including private ones) in a JAR."""
    return json.dumps(as_dicts(inspect(_jar(jar_path))), indent=2)


@server.tool()
def jarproof_decompile(jar_path: str, class_name: str) -> str:
    """Decompile one class (fully qualified name). Uses Vineflower when JARPROOF_VINEFLOWER is set, else javap bytecode."""
    result = decompile(_jar(jar_path), class_name)
    return f"// engine: {result.engine}\n{result.source}"


@server.tool()
def jarproof_verify(jar_path: str, claims_json: str, report_dir: str = "") -> str:
    """Run claims (jarproof/claims@1 JSON, as a string) against the JAR.

    Each claim gets VERIFIED, REFUTED (with expected vs actual), INVALID (class or method
    not in the JAR) or ERROR. Writes report.html/.md/.json and the generated tests to
    report_dir (a temporary folder if empty) and returns the JSON summary.
    """
    try:
        claims = parse(json.loads(claims_json))
    except (json.JSONDecodeError, ClaimError) as exc:
        return json.dumps({"error": f"invalid claims: {exc}"})
    out = Path(report_dir).expanduser() if report_dir else Path(tempfile.mkdtemp(prefix="jarproof-"))
    report = verify(_jar(jar_path), claims, out)
    paths = write_all(report, out)
    summary = report.to_dict()
    summary["report_html"] = str(paths["html"])
    return json.dumps(summary, indent=2)


def main() -> None:
    server.run()


if __name__ == "__main__":
    main()
