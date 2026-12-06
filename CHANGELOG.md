# Changelog

All notable changes are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-06

### Added

- `jarproof/claims@1`: a JSON format for testable claims about Java methods.
- Test generation: one readable Java program per claim, run on the real JVM against the
  original JAR through reflection (private methods included), with timeouts and parallel runs.
- Verdicts: VERIFIED, REFUTED (with expected vs actual), INVALID (class or method not in the
  JAR) and ERROR; `"pure": true` detects hidden state by calling twice.
- Comparison rules for numbers, BigDecimal scale, strings, java.time, enums, arrays, null and
  exceptions (class or superclass).
- Reports as JSON, Markdown and a self-contained HTML page with the generated tests embedded.
- CLI: `inspect`, `decompile`, `prompt`, `verify` (with `--strict` for CI), `demo` and `mcp`.
- MCP server with `jarproof_inspect`, `jarproof_decompile` and `jarproof_verify`
  (MCP Python SDK 1.x and 2.x).
- Decompilation with Vineflower when configured, falling back to the JDK's javap.
- Demo: `legacy-bank.jar` with 6 correct and 7 typically-wrong AI claims.

[Unreleased]: https://github.com/shariquefaizi94-beep/jarproof/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/shariquefaizi94-beep/jarproof/releases/tag/v0.1.0
