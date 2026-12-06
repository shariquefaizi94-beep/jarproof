"""Build a prompt that asks any AI assistant to propose claims in JarProof's format."""
from __future__ import annotations

from pathlib import Path

from .decompile import decompile
from .inspect_jar import describe

INSTRUCTIONS = """You are reverse engineering a Java class from a JAR whose source code is lost.
Read the decompiled code below and describe what each method does as JarProof claims.

Rules:
- Return only JSON in the jarproof/claims@1 format shown below.
- One claim per behaviour. State it in plain English in "statement".
- Give concrete examples that would prove the statement: boundaries, rounding, nulls,
  error cases. Use "throws" with the exception class for error cases.
- "method" must be fully.qualified.Class#name(paramType,...) using Java type names.
- Values: numbers for numeric types, strings for String/BigDecimal ("12.50" pins the scale),
  ISO-8601 strings for java.time types, enum constant names for enums, lists for arrays.
- Set "pure": true only if calling twice with the same input must give the same result.
- Do not guess about methods you cannot see. JarProof will run every example against
  the real JAR and mark each claim VERIFIED, REFUTED or INVALID.

Format:
{"schema": "jarproof/claims@1", "claims": [
  {"id": "short-kebab-id", "method": "com.example.Type#method(long)",
   "statement": "...", "examples": [{"args": [1], "returns": 2}, {"args": [-1], "throws": "IllegalArgumentException"}],
   "pure": true}
]}
"""


def build(jar: str | Path, class_name: str) -> str:
    info = describe(jar, class_name)
    dec = decompile(jar, class_name)
    sigs = "\n".join(f"  {' '.join(m.modifiers)} {m.returns} {m.signature}".rstrip() for m in info.methods)
    return (
        f"{INSTRUCTIONS}\nClass: {class_name}\nMethods:\n{sigs}\n\n"
        f"Decompiled code ({dec.engine}):\n```\n{dec.source.strip()}\n```\n"
    )
