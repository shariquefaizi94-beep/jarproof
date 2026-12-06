<div align="center">

# 🔍 JarProof

### Your AI says what a legacy JAR does. JarProof runs it and checks.

**Verified reverse engineering for Java.** An AI agent reads decompiled code and proposes what each method does. JarProof turns every claim into a real test, runs it against the **original JAR**, and marks it **VERIFIED**, **REFUTED** or **INVALID**, with evidence.

[![CI](https://github.com/shariquefaizi94-beep/jarproof/actions/workflows/ci.yml/badge.svg)](https://github.com/shariquefaizi94-beep/jarproof/actions/workflows/ci.yml)
[![Stars](https://img.shields.io/github/stars/shariquefaizi94-beep/jarproof?style=social)](https://github.com/shariquefaizi94-beep/jarproof/stargazers)
[![Release](https://img.shields.io/github/v/release/shariquefaizi94-beep/jarproof?logo=github)](https://github.com/shariquefaizi94-beep/jarproof/releases/latest)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Java](https://img.shields.io/badge/Java-17%2B-ED8B00?logo=openjdk&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-server-334155)
![License](https://img.shields.io/badge/License-MIT-059669)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-159579)](CONTRIBUTING.md)

[Try it in 60 seconds](#try-it-in-60-seconds) · [How it works](#how-it-works) · [Use with your AI agent](#use-with-your-ai-agent) · [Claims format](#the-claims-format) · [Contribute](CONTRIBUTING.md)

<br>

<img src="assets/report.png" alt="JarProof report for legacy-bank.jar: 6 claims verified, 6 refuted by the JAR, 1 invalid. Each refuted claim shows the arguments, the claimed result and the actual result from the JAR, for example an account status claimed ACTIVE at 365 days that the JAR returns as DORMANT" width="100%">

<sub>The bundled demo: 13 AI-style claims about a legacy banking JAR. Six hold up. Seven contain the mistakes AI makes when reading decompiled code, and the JAR catches every one.</sub>

</div>

<br>

> [!TIP]
> If JarProof is useful or interesting to you, **[give it a ⭐](https://github.com/shariquefaizi94-beep/jarproof/stargazers)**. It helps other Java and AI engineers find it.

## Why JarProof?

Every large company has JARs nobody can explain: billing rules, interest calculations and validation logic whose source code was lost years ago. AI is now good at *reading* decompiled code, but it states guesses as facts. Research on AI decompilation keeps finding the same gap: [DecompileBench](https://arxiv.org/abs/2505.11340) reports that LLM-based decompilers produce far more readable code than traditional decompilers while being much less often functionally correct.

In a legacy migration, one wrong boundary or rounding rule becomes a production bug. JarProof never trusts the model's explanation. It treats every statement as a hypothesis and lets the bytecode decide.

| The AI said | JarProof ran the JAR | Verdict |
|---|---|---|
| "Balances up to **and including** 1,000.00 pay a 25.00 fee" | `monthlyFee(100000)` → `1000` | ❌ off-by-one boundary |
| "Interest is rounded **half-up**: 0.125 becomes 0.13" | `monthlyInterest(12.00, 12.5)` → `0.12` | ❌ it's banker's rounding |
| "Spaced account numbers are **rejected**" | `isValid("GB82 WEST …")` → `true` | ❌ spaces are stripped |
| "Retry delay is capped at **60 seconds**" | `delayMillis(20)` → `30000` | ❌ wrong constant |
| "`next()` has **no side effects**" | second call → `TX000002` | ❌ hidden counter |
| "`annualFee()` returns 12× the monthly fee" | no such method | 🚫 invented |
| "Weekdays from start (inclusive) to end (exclusive)" | 4 of 4 examples match | ✅ verified |

## Key features

- 🧪 **Claims become tests.** Each claim names a method, says what it does in plain English, and gives concrete examples. JarProof generates a small, readable Java program per claim.
- ⚖️ **The JAR is the judge.** Tests run on the real JVM against the original bytecode, using reflection, so private methods work too.
- 🧾 **Evidence, not vibes.** Every refutation shows the exact arguments, the claimed result and the actual result. The generated tests are kept so anyone can rerun them.
- 🚫 **Catches invented methods** (INVALID) and **hidden state** (`"pure": true` calls twice and compares).
- 🎯 **Precise comparison:** `"12.50"` pins a BigDecimal's scale, `12.5` compares numerically, enums by name, exceptions by class or superclass.
- 🤖 **Agent-native:** an MCP server for Claude Code, Cursor and other agents, plus a `prompt` command for any chatbot. No API key needed.
- 🔧 **Decompiles with Vineflower** when available, and falls back to the JDK's own `javap`, so a JDK is the only requirement.
- 🚦 **CI gate:** `--strict` exits non-zero when any claim is refuted, so documented behaviour can't silently drift.

## Try it in 60 seconds

No Python or Java on your machine? The container has both:

```bash
docker run --rm ghcr.io/shariquefaizi94-beep/jarproof demo
```

Needs Python 3.10+ and a JDK 17+ (`java` on your PATH).

```bash
pip install "git+https://github.com/shariquefaizi94-beep/jarproof.git"
jarproof demo
```

```text
✅ VERIFIED  fee-low-balance                All 2 examples behaved as claimed and returned the same result twice.
❌ REFUTED   fee-threshold-inclusive        1 of 2 examples disagree. Args [100000]: expected 2500, got 1000.
🚫 INVALID   fee-annual                     Not in the JAR: java.lang.NoSuchMethodException: ...FeeCalculator.annualFee(long)
❌ REFUTED   interest-rounds-half-up        1 of 1 example disagrees. Args ["12.00", "12.5"]: expected 0.13, got 0.12.
❌ REFUTED   transaction-id-stable          1 of 1 example disagrees. Args []: not pure: a second identical call gave TX000002.
...
6 verified · 6 refuted · 1 invalid · 0 errors
Report: jarproof-report/report.html  (also report.md, report.json and tests/)
```

Open `jarproof-report/report.html` for the full evidence report.

## How it works

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/diagrams/architecture-dark.svg">
    <img src="assets/diagrams/architecture-light.svg" alt="JarProof architecture: the legacy JAR feeds the inspector (signatures) and the decompiler (Vineflower or javap); the AI agent reads both and proposes a claims file; the test generator turns each claim into a Java program; the JVM runs it against the same original JAR; the evidence report shows VERIFIED, REFUTED and INVALID verdicts" width="760">
  </picture>
</p>

1. **Inspect and decompile.** JarProof lists every class and method signature, and decompiles the classes you care about.
2. **Propose.** An AI agent, or a person, writes claims: what a method does, with examples that would prove it. Boundaries, rounding, nulls and error cases are where the bugs hide.
3. **Verify.** Each claim becomes a Java program that calls the real method through reflection on a fresh JVM, with timeouts. The model never decides a verdict.
4. **Report.** JSON for machines, Markdown for pull requests, and a self-contained HTML page for people, with the generated tests embedded.

<sub>Diagram made with [Archify](https://github.com/tt-a1i/archify); every component is traced to the source lines that implement it in [`assets/diagrams/architecture.archify.json`](assets/diagrams/architecture.archify.json).</sub>

### What happens to one claim

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/diagrams/claim-workflow-dark.svg">
    <img src="assets/diagrams/claim-workflow-light.svg" alt="Workflow of one claim: the AI agent's claim is parsed, turned into a Java test, run on the original JAR, and compared. A bad value ends in ERROR, a missing method in INVALID, a mismatch in REFUTED, and only a full match in VERIFIED." width="760">
  </picture>
</p>

Only the JVM decides. A claim can end four ways, and only one of them passes; a run with any REFUTED, INVALID or ERROR exits non-zero, so it can gate CI.

<sub>Made with [Archify](https://github.com/tt-a1i/archify); each step links to the code that implements it in [`assets/diagrams/claim-workflow.archify.json`](assets/diagrams/claim-workflow.archify.json).</sub>

## Use with your AI agent

**Claude Code**

```bash
pip install "jarproof[mcp] @ git+https://github.com/shariquefaizi94-beep/jarproof.git"
claude mcp add jarproof -- jarproof mcp
```

**Cursor, Windsurf and other MCP clients** (`mcp.json`):

```json
{ "mcpServers": { "jarproof": { "command": "jarproof", "args": ["mcp"] } } }
```

Then ask: *"Use JarProof to reverse engineer `billing.jar`: explain what `FeeCalculator` does and verify every claim."*

| MCP tool | What it does |
|---|---|
| `jarproof_inspect` | Lists classes, constructors and method signatures, including private ones |
| `jarproof_decompile` | Decompiles one class |
| `jarproof_verify` | Runs claims against the JAR; returns verdicts, evidence and the report path |

**No agent?** `jarproof prompt app.jar com.example.Billing` prints a ready-to-paste prompt with the decompiled code and the claim format for any chatbot. Save its answer as `claims.json`, then run `jarproof verify app.jar claims.json`.

For Java source output instead of bytecode, download [Vineflower](https://github.com/Vineflower/vineflower/releases) and set `JARPROOF_VINEFLOWER=/path/to/vineflower.jar`.

## The claims format

```json
{
  "schema": "jarproof/claims@1",
  "claims": [
    {
      "id": "interest-two-decimals",
      "method": "com.legacybank.billing.InterestCalculator#monthlyInterest(java.math.BigDecimal,java.math.BigDecimal)",
      "statement": "Monthly interest is principal x annual rate / 1200, with exactly two decimal places.",
      "examples": [
        {"args": ["1200.00", "6"], "returns": "6.00"},
        {"args": ["-1", "6"], "throws": "IllegalArgumentException"}
      ],
      "pure": true
    }
  ]
}
```

| Java type | Write it as | Compared as |
|---|---|---|
| `int`, `long`, `double`, … and boxed types | `42`, `1.5` | number (floating point within 1e-9) |
| `java.math.BigDecimal`, `BigInteger` | `"12.50"` or `12.5` | a string pins the exact scale; a number compares the value |
| `java.lang.String`, `char` | `"text"`, `"x"` | exact text |
| `java.time.LocalDate`, `LocalDateTime`, `LocalTime`, `Instant`, `Duration` | `"2026-12-07"` (ISO-8601) | text |
| enums | `"ACTIVE"` | constant name |
| arrays such as `int[]` | `[1, 2, 3]` | element by element |
| `null` | `null` | |
| exceptions | `"throws": "IllegalArgumentException"` | class or any superclass, simple or full name |

Instance methods are called on a fresh object for every example, built with the no-argument constructor or with `"constructor": {"params": ["java.lang.String"], "args": ["EUR"]}`.

## Use it in CI

Commit your verified claims next to the JAR and gate every upgrade or rebuild on them:

```bash
jarproof verify legacy.jar docs/claims.json --strict --out jarproof-report   # exits 1 on any refuted, invalid or errored claim
```

## Command reference

| Command | Purpose |
|---|---|
| `jarproof inspect <jar> [--json]` | List classes and method signatures |
| `jarproof decompile <jar> <class>` | Decompile one class (Vineflower or javap) |
| `jarproof prompt <jar> <class>` | Print a prompt asking any AI for claims |
| `jarproof verify <jar> <claims.json> [--strict] [--out DIR] [--timeout S] [--jobs N]` | Verify claims and write the report |
| `jarproof demo` | Run the bundled legacy-bank example |
| `jarproof mcp` | Start the MCP server (stdio) |

## Safety and responsible use

> [!WARNING]
> **JarProof executes the code in the JAR you give it.** Only analyse JARs you trust, or run JarProof in an isolated container or VM. Static initialisers and the methods you claim about run with your user's permissions.

Use JarProof on software **you own, open-source software, or software you are authorised to analyse**, for example to document, test or migrate it. It is not intended for circumventing licensing, DRM or other technical protection measures. See [SECURITY.md](SECURITY.md).

## Limitations

- Claims are checked on the examples given: a VERIFIED claim is proven for those inputs, not for every input. Good claims test the boundaries.
- Arguments must be constructible from JSON (primitives, strings, BigDecimal, java.time, enums and arrays). Methods that need complex objects, databases or network services are not supported yet.
- The javap fallback shows bytecode, not Java source. Configure Vineflower for readable source.

## Roadmap

- **Decompilation fidelity check:** recompile the decompiled source and run the same claims on both, to find where a decompiler got it wrong.
- **Property claims** over generated inputs, not only examples.
- **Object arguments** built from JSON, and JUnit 5 test export.
- **Sandboxed runs** in a container with no network.
- **[TraceProof](https://github.com/shariquefaizi94-beep/traceproof) audit trail** of each verification run.

## Part of a verification-first toolkit

| | |
|---|---|
| 🛡️ [**TraceProof**](https://github.com/shariquefaizi94-beep/traceproof) | Verifies what an AI agent actually did |
| 🔬 [**AgentDelta**](https://github.com/shariquefaizi94-beep/AgentDelta) | Finds which change broke an agent |
| 🩺 [**RecoveryTwin AI**](https://github.com/shariquefaizi94-beep/RecoveryTwin-AI) | Proves an AI-suggested incident fix is safe before production |
| 🔍 **JarProof** | Proves what legacy code actually does |

## Contributing

Contributions are very welcome, especially new value types, property-based claims, the decompilation fidelity check and more demo JARs. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Maintainer

**Sharique Faizi** · Backend and applied AI engineer · [GitHub](https://github.com/shariquefaizi94-beep) · [LinkedIn](https://www.linkedin.com/in/sharique-faizi)

MIT licensed. *AI may propose. The JAR decides.*
