# Contributing to JarProof

Thanks for your interest! JarProof is small, has no runtime dependencies besides a JDK, and is
easy to work on.

## Set up

```bash
git clone https://github.com/shariquefaizi94-beep/jarproof.git
cd jarproof
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e '.[mcp]'
python -m unittest discover -s tests -v              # needs a JDK 17+ on PATH
jarproof demo
```

Optional: download [Vineflower](https://github.com/Vineflower/vineflower/releases) and set
`JARPROOF_VINEFLOWER=/path/to/vineflower.jar` to run the decompiler test too.

## Where things live

| Path | What it does |
|---|---|
| `jarproof/claims.py` | The `jarproof/claims@1` format and its validation |
| `jarproof/harness.py` | Turns a claim into a readable Java test program |
| `jarproof/verify.py` | Runs the tests against the JAR and decides each verdict |
| `jarproof/report.py` | JSON, Markdown and HTML reports |
| `jarproof/inspect_jar.py`, `decompile.py` | Signatures (javap) and decompilation (Vineflower or javap) |
| `jarproof/cli.py`, `mcp_server.py`, `prompt.py` | CLI, MCP server and the prompt for any chatbot |
| `demo/src` | Source of the bundled `legacy-bank.jar` (rebuild with `demo/build.sh`) |

## Good first contributions

- **New value types** in `harness.literal`, for example `java.util.List`, `Optional` or simple
  objects built from JSON, with tests for both valid and invalid values.
- **More demo JARs** with realistic legacy logic and a claims file of correct and wrong claims.
- **Property claims**: generated inputs plus a rule, such as "the result is never negative".
- **Decompilation fidelity**: recompile Vineflower's output and compare it with the original JAR
  on the same claims.
- **Docs, examples and bug reports.**

## Ground rules

- The model never decides a verdict. Verdicts come only from running the JAR.
- Keep the core free of runtime dependencies beyond the Python standard library and a JDK.
- Every behaviour change needs a test; `python -m unittest discover -s tests` must pass.
- Generated Java must stay readable: people rerun it as evidence.

## Pull requests

Fork the repository, create a branch, make the change with tests, and open a pull request that
describes the problem, the change and how you tested it. For larger changes, open an
[issue](https://github.com/shariquefaizi94-beep/jarproof/issues) first.
