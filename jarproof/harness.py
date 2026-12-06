"""Generate a small, readable Java program that exercises one claim against the real JAR.

The program uses reflection, so it works for private methods too, and prints one JSON
line per call. JarProof keeps every generated program as evidence, so anyone can rerun
it with ``java -cp app.jar <file>.java``.
"""
from __future__ import annotations

import json
from typing import Any

from .claims import Claim

PRIMITIVES = {"boolean", "byte", "short", "int", "long", "float", "double", "char"}
BOXED = {
    "java.lang.Boolean": "boolean",
    "java.lang.Byte": "byte",
    "java.lang.Short": "short",
    "java.lang.Integer": "int",
    "java.lang.Long": "long",
    "java.lang.Float": "float",
    "java.lang.Double": "double",
    "java.lang.Character": "char",
}
PARSED = {"java.time.LocalDate", "java.time.LocalDateTime", "java.time.LocalTime", "java.time.Instant", "java.time.Duration"}


class UnsupportedValue(ValueError):
    pass


def _string(value: str) -> str:
    return json.dumps(value, ensure_ascii=True)


def _number(value: Any, type_name: str) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise UnsupportedValue(f"{type_name} needs a number, got {value!r}")
    text = str(value)
    try:
        float(text)
    except ValueError as exc:
        raise UnsupportedValue(f"{type_name} needs a number, got {value!r}") from exc
    if type_name in ("int", "short", "byte", "long") and ("." in text or "e" in text.lower()):
        raise UnsupportedValue(f"{type_name} needs a whole number, got {value!r}")
    return {
        "int": f"(int) {text}",
        "short": f"(short) {text}",
        "byte": f"(byte) {text}",
        "long": f"{text}L",
        "float": f"{text}f",
        "double": f"{text}d",
    }[type_name]


def literal(value: Any, type_name: str) -> str:
    """Java expression for a JSON value of the given Java type."""
    if value is None:
        if type_name in PRIMITIVES:
            raise UnsupportedValue(f"{type_name} cannot be null")
        return "null"
    if type_name in BOXED:
        return f"({type_name}) {literal(value, BOXED[type_name])}"
    if type_name == "boolean":
        if not isinstance(value, bool):
            raise UnsupportedValue(f"boolean needs true or false, got {value!r}")
        return "true" if value else "false"
    if type_name == "char":
        if not isinstance(value, str) or len(value) != 1:
            raise UnsupportedValue(f"char needs a one-character string, got {value!r}")
        return f"(char) {ord(value)}"
    if type_name in ("int", "short", "byte", "long", "float", "double"):
        return _number(value, type_name)
    if type_name in ("java.lang.String", "java.lang.CharSequence", "java.lang.Object") and isinstance(value, str):
        return _string(value)
    if type_name in ("java.math.BigDecimal", "java.math.BigInteger"):
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            raise UnsupportedValue(f"{type_name} needs a number or numeric string, got {value!r}")
        return f"new {type_name}({_string(str(value))})"
    if type_name in PARSED:
        if not isinstance(value, str):
            raise UnsupportedValue(f"{type_name} needs an ISO-8601 string, got {value!r}")
        return f"{type_name}.parse({_string(value)})"
    if type_name.endswith("[]"):
        if not isinstance(value, list):
            raise UnsupportedValue(f"{type_name} needs a list, got {value!r}")
        inner = type_name[:-2]
        return f"new {type_name}{{{', '.join(literal(v, inner) for v in value)}}}"
    if isinstance(value, str):
        # Any other reference type given as a string is treated as an enum constant.
        return f"enumOf({_string(type_name)}, {_string(value)})"
    raise UnsupportedValue(f"values of type {type_name} are not supported yet")


def _class_literal(type_name: str) -> str:
    return f"cls({_string(type_name)})"


HELPERS = r'''
    static Class<?> cls(String n) throws Exception {
        switch (n) {
            case "boolean": return boolean.class; case "byte": return byte.class;
            case "short": return short.class;     case "int": return int.class;
            case "long": return long.class;       case "float": return float.class;
            case "double": return double.class;   case "char": return char.class;
            default:
                if (n.endsWith("[]")) return Array.newInstance(cls(n.substring(0, n.length() - 2)), 0).getClass();
                return Class.forName(n);
        }
    }

    static Object enumOf(String type, String name) throws Exception {
        Class<?> k = Class.forName(type);
        if (!k.isEnum()) throw new IllegalArgumentException(type + " is not an enum; JarProof cannot build it from a string");
        for (Object c : k.getEnumConstants()) if (((Enum<?>) c).name().equals(name)) return c;
        throw new IllegalArgumentException("no constant " + name + " in " + type);
    }

    static String q(String s) {
        StringBuilder b = new StringBuilder("\"");
        for (char c : s.toCharArray()) {
            if (c == '"' || c == '\\') b.append('\\').append(c);
            else if (c < 0x20 || c > 0x7e) b.append(String.format("\\u%04x", (int) c));
            else b.append(c);
        }
        return b.append('"').toString();
    }

    static String render(Object v) {
        if (v == null) return "null";
        if (v instanceof java.math.BigDecimal) return ((java.math.BigDecimal) v).toString();
        if (v.getClass().isArray()) {
            StringBuilder b = new StringBuilder("[");
            for (int i = 0; i < Array.getLength(v); i++) { if (i > 0) b.append(", "); b.append(render(Array.get(v, i))); }
            return b.append(']').toString();
        }
        if (v instanceof Enum) return ((Enum<?>) v).name();
        return String.valueOf(v);
    }

    static String chain(Throwable t) {
        StringBuilder b = new StringBuilder("[");
        for (Class<?> k = t.getClass(); k != null && k != Object.class; k = k.getSuperclass()) {
            if (b.length() > 1) b.append(',');
            b.append(q(k.getName()));
        }
        return b.append(']').toString();
    }

    interface Call { Object call() throws Throwable; }

    static void emit(int i, Call c) {
        try {
            Object r = c.call();
            String type = r == null ? "null" : r.getClass().getName();
            System.out.println("{\"i\":" + i + ",\"ok\":true,\"type\":" + q(type) + ",\"value\":" + q(render(r)) + "}");
        } catch (InvocationTargetException e) {
            Throwable t = e.getCause() == null ? e : e.getCause();
            System.out.println("{\"i\":" + i + ",\"ok\":false,\"throws\":" + chain(t) + ",\"message\":" + q(String.valueOf(t.getMessage())) + "}");
        } catch (Throwable t) {
            System.out.println("{\"i\":" + i + ",\"harness_error\":" + q(t.toString()) + "}");
        }
    }
'''


def generate(claim: Claim) -> str:
    """Return the Java source of the test program for one claim."""
    param_classes = ", ".join(_class_literal(p) for p in claim.params)
    ctor_classes = ", ".join(_class_literal(p) for p in claim.constructor.params)
    ctor_args = ", ".join(literal(v, t) for v, t in zip(claim.constructor.args, claim.constructor.params))
    calls: list[str] = []
    repeats = 2 if claim.pure else 1
    for i, ex in enumerate(claim.examples):
        args = ", ".join(literal(v, t) for v, t in zip(ex.args, claim.params))
        for r in range(repeats):
            calls.append(f"        emit({i + r * 1000}, () -> m.invoke(target(), new Object[]{{{args}}}));")
    statement = claim.statement.replace("*/", "* /")
    return f'''// JarProof claim test: {claim.id}
// Claim: {statement}
// Method: {claim.method}
// Rerun:  java -cp <your.jar> {claim.id}.java
import java.lang.reflect.*;

public class JarProofClaim {{
{HELPERS}
    static Method m;
    static Constructor<?> ctor;

    static Object target() throws Exception {{
        if (Modifier.isStatic(m.getModifiers())) return null;
        return ctor.newInstance(new Object[]{{{ctor_args}}});
    }}

    public static void main(String[] argv) throws Exception {{
        Class<?> k;
        try {{
            k = Class.forName({_string(claim.class_name)});
            m = k.getDeclaredMethod({_string(claim.method_name)}{", " + param_classes if param_classes else ""});
        }} catch (ClassNotFoundException | NoSuchMethodException e) {{
            System.out.println("{{\\"invalid\\":" + q(e.toString()) + "}}");
            return;
        }}
        m.setAccessible(true);
        if (!Modifier.isStatic(m.getModifiers())) {{
            ctor = k.getDeclaredConstructor({ctor_classes});
            ctor.setAccessible(true);
        }}
{chr(10).join(calls)}
    }}
}}
'''
