"""Write a verification report as JSON, Markdown and a self-contained HTML page."""
from __future__ import annotations

import html
import json
from pathlib import Path

from .verify import ERROR, INVALID, REFUTED, VERIFIED, Report

ICONS = {VERIFIED: "✅", REFUTED: "❌", INVALID: "🚫", ERROR: "⚠️"}
ORDER = {REFUTED: 0, INVALID: 1, ERROR: 2, VERIFIED: 3}


def to_json(report: Report) -> str:
    return json.dumps(report.to_dict(), indent=2) + "\n"


def to_markdown(report: Report) -> str:
    c = report.counts
    total = sum(c.values())
    lines = [
        f"# JarProof report: `{report.jar}`",
        "",
        f"**{c[VERIFIED]} of {total} claims verified** · {c[REFUTED]} refuted · {c[INVALID]} invalid · {c[ERROR]} errors  ",
        f"Every claim was tested by running the original JAR on {report.java}.",
        "",
        "| | Claim | Method | Result |",
        "|---|---|---|---|",
    ]
    for r in sorted(report.results, key=lambda r: (ORDER[r.verdict], r.id)):
        method = r.method.split("#", 1)
        short = method[0].rsplit(".", 1)[-1] + "#" + method[1] if len(method) == 2 else r.method
        lines.append(
            f"| {ICONS[r.verdict]} {r.verdict} | **{r.id}**: {r.statement} | `{short}` | {r.reason} |".replace("\n", " ")
        )
    lines += ["", "Generated tests are in `tests/`; rerun any of them with `java -cp <jar> tests/<claim>.java`.", ""]
    return "\n".join(lines)


_CSS = """
:root{--bg:#0b1220;--panel:#111a2e;--line:#22304d;--text:#e6edf7;--muted:#93a4c3;--ok:#3fd69a;--bad:#ff6b7d;--warn:#ffc561;--inv:#c39bff}
*{box-sizing:border-box}body{margin:0;font:15px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--text)}
main{max-width:1100px;margin:auto;padding:2.2rem 1.2rem 3rem}h1{margin:0 0 .3rem;font-size:1.9rem;letter-spacing:-.02em}
.sub{color:var(--muted);margin:0 0 1.6rem}code{font:13px ui-monospace,SFMono-Regular,Menlo,monospace;background:#0a1222;padding:.1rem .35rem;border-radius:5px}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:.8rem;margin-bottom:1.6rem}.tile{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:1rem}
.tile b{display:block;font-size:2rem;line-height:1.1}.tile span{color:var(--muted);font-size:.85rem}
.VERIFIED b{color:var(--ok)}.REFUTED b{color:var(--bad)}.INVALID b{color:var(--inv)}.ERROR b{color:var(--warn)}
.bar{display:flex;height:10px;border-radius:99px;overflow:hidden;margin:-.6rem 0 1.8rem;background:var(--line)}
.bar i{display:block}.claim{background:var(--panel);border:1px solid var(--line);border-left:4px solid var(--line);border-radius:12px;padding:1rem 1.1rem;margin:.8rem 0}
.claim.VERIFIED{border-left-color:var(--ok)}.claim.REFUTED{border-left-color:var(--bad)}.claim.INVALID{border-left-color:var(--inv)}.claim.ERROR{border-left-color:var(--warn)}
.head{display:flex;justify-content:space-between;gap:1rem;align-items:baseline;flex-wrap:wrap}.badge{font-weight:700;font-size:.78rem;letter-spacing:.06em}
.badge.VERIFIED{color:var(--ok)}.badge.REFUTED{color:var(--bad)}.badge.INVALID{color:var(--inv)}.badge.ERROR{color:var(--warn)}
.statement{margin:.35rem 0}.reason{color:var(--muted);margin:.2rem 0 .5rem}table{width:100%;border-collapse:collapse;font-size:.88rem}
td,th{text-align:left;padding:.35rem .5rem;border-top:1px solid var(--line);vertical-align:top}th{color:var(--muted);font-weight:600}
td.pass{color:var(--ok)}td.fail{color:var(--bad)}details{margin-top:.5rem}summary{cursor:pointer;color:var(--muted)}
pre{white-space:pre-wrap;overflow-x:auto;background:#0a1222;border-radius:8px;padding:.8rem;font-size:12px}
footer{color:var(--muted);font-size:.85rem;margin-top:2rem}@media(max-width:700px){.tiles{grid-template-columns:repeat(2,1fr)}}
"""


def to_html(report: Report, base_dir: str | Path = ".", embed_tests: bool = True) -> str:
    c = report.counts
    total = max(1, sum(c.values()))
    esc = html.escape
    colors = {VERIFIED: "var(--ok)", REFUTED: "var(--bad)", INVALID: "var(--inv)", ERROR: "var(--warn)"}
    bar = "".join(
        f'<i style="width:{100 * c[k] / total:.2f}%;background:{colors[k]}" title="{k}: {c[k]}"></i>'
        for k in (VERIFIED, REFUTED, INVALID, ERROR) if c[k]
    )
    tiles = "".join(
        f'<div class="tile {k}"><b>{c[k]}</b><span>{label}</span></div>'
        for k, label in (
            (VERIFIED, "verified"), (REFUTED, "refuted by the JAR"), (INVALID, "invalid (not in the JAR)"), (ERROR, "could not be checked"),
        )
    )
    cards = []
    for r in sorted(report.results, key=lambda r: (ORDER[r.verdict], r.id)):
        rows = "".join(
            f'<tr><td><code>{esc(json.dumps(e.args))}</code></td><td>{esc(e.expected)}</td>'
            f'<td class="{"pass" if e.passed else "fail"}">{esc(e.actual)}{(" — " + esc(e.note)) if e.note else ""}</td>'
            f'<td class="{"pass" if e.passed else "fail"}">{"✓" if e.passed else "✗"}</td></tr>'
            for e in r.examples
        )
        table = f"<table><tr><th>Args</th><th>Claimed</th><th>Actual (from the JAR)</th><th></th></tr>{rows}</table>" if rows else ""
        test = ""
        harness = Path(base_dir) / r.harness if r.harness else None
        if embed_tests and harness and harness.is_file():
            test = f"<details><summary>Generated test ({esc(harness.name)})</summary><pre>{esc(harness.read_text())}</pre></details>"
        cards.append(
            f'<section class="claim {r.verdict}"><div class="head"><strong>{esc(r.id)}</strong>'
            f'<span class="badge {r.verdict}">{ICONS[r.verdict]} {r.verdict}</span></div>'
            f'<div><code>{esc(r.method)}</code></div><p class="statement">“{esc(r.statement)}”</p>'
            f'<p class="reason">{esc(r.reason)}</p>{table}{test}</section>'
        )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>JarProof report: {esc(report.jar)}</title><style>{_CSS}</style></head>
<body><main>
<h1>JarProof report</h1>
<p class="sub"><code>{esc(report.jar)}</code> · every claim was tested by running the original JAR on {esc(report.java)}</p>
<div class="tiles">{tiles}</div><div class="bar">{bar}</div>
{''.join(cards)}
<footer>Made with <a href="https://github.com/shariquefaizi94-beep/jarproof" style="color:inherit">JarProof</a>: AI proposes what the code does, the JAR decides.</footer>
</main></body></html>
"""


def write_all(report: Report, out_dir: str | Path) -> dict[str, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = {"json": out / "report.json", "markdown": out / "report.md", "html": out / "report.html"}
    paths["json"].write_text(to_json(report))
    paths["markdown"].write_text(to_markdown(report))
    paths["html"].write_text(to_html(report, out))
    return paths
