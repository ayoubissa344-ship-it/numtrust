"""Benchmark D (external): FPBench / FPCore expressions written by other people.

Only the parts numtrust supports are used: +, -, *, /, sqrt, integer powers, let/let*, rational
constants. A benchmark needs finite bounds on every input (a :pre of the form (<= a x b) combined
with `and`). Everything else is counted and reported as unsupported, not silently dropped.
"""
from __future__ import annotations

import re
from decimal import Decimal
from fractions import Fraction as Q
from pathlib import Path

from numtrust import Problem
from numtrust.expr import Expr

DATA = Path(__file__).resolve().parent.parent / "data" / "fpbench"


class Unsupported(Exception):
    pass


def tokenize(text):
    text = re.sub(r";[^\n]*", "", text)
    return re.findall(r'"[^"]*"|[()\[\]]|[^\s()\[\]]+', text)


def read(tokens, i=0):
    t = tokens[i]
    if t in "([":
        out, i = [], i + 1
        while tokens[i] not in ")]":
            x, i = read(tokens, i)
            out.append(x)
        return out, i + 1
    return t, i + 1


def number(tok):
    if re.fullmatch(r"[+-]?\d+(\.\d*)?([eE][+-]?\d+)?|[+-]?\.\d+([eE][+-]?\d+)?", tok):
        return Q(Decimal(tok))
    m = re.fullmatch(r"([+-]?\d+)/(\d+)", tok)
    return Q(int(m[1]), int(m[2])) if m else None


def const_value(x):
    """Exact value of a closed constant expression, or None."""
    if isinstance(x, str):
        return number(x)
    if isinstance(x, list) and x and x[0] in ("+", "-", "*", "/") and len(x) in (2, 3):
        a = [const_value(t) for t in x[1:]]
        if None in a:
            return None
        if x[0] == "-" and len(a) == 1:
            return -a[0]
        if len(a) == 2:
            if x[0] == "/" and a[1] == 0:
                return None
            return {"+": a[0] + a[1], "-": a[0] - a[1], "*": a[0] * a[1],
                    "/": a[0] / a[1] if a[1] else None}[x[0]]
    return None


def convert(x, env):
    if isinstance(x, str):
        v = number(x)
        if v is not None:
            return Expr("const", value=v)
        if x in env:
            return env[x]
        raise Unsupported(f"symbol {x}")
    head, args = x[0], x[1:]
    if head in ("let", "let*"):
        env = dict(env)
        for name, val in args[0]:
            env[name] = convert(val, env if head == "let*" else env | {})
        return convert(args[1], env)
    if head == "-" and len(args) == 1:
        return Expr("neg", (convert(args[0], env),))
    if head in ("+", "-", "*", "/") and len(args) == 2:
        op = {"+": "add", "-": "sub", "*": "mul", "/": "div"}[head]
        return Expr(op, (convert(args[0], env), convert(args[1], env)))
    if head == "sqrt" and len(args) == 1:
        return Expr("sqrt", (convert(args[0], env),))
    if head == "pow" and len(args) == 2:
        e = const_value(args[1])
        if e is not None and e.denominator == 1 and 0 <= e <= 12:
            return Expr("pow", (convert(args[0], env),), int(e))
        if e is not None and e.denominator == 1 and -12 <= e < 0:
            return Expr("div", (Expr("const", value=Q(1)), Expr("pow", (convert(args[0], env),), int(-e))))
        if e == Q(1, 2):
            return Expr("sqrt", (convert(args[0], env),))
    raise Unsupported(f"operator {head}")


def bounds(pre, names):
    """Extract lo <= x <= hi for every input from a :pre of conjunctions of (<= a x b)."""
    out = {}
    names = {n for n in names if isinstance(n, str)}
    is_name = lambda t: isinstance(t, str) and t in names

    def walk(p):
        if isinstance(p, list) and p and p[0] == "and":
            for q in p[1:]:
                walk(q)
        elif isinstance(p, list) and p and p[0] in ("<=", "<") and len(p) == 4 and is_name(p[2]):
            a, b = const_value(p[1]), const_value(p[3])
            if a is not None and b is not None:
                out[p[2]] = (a, b)
        elif isinstance(p, list) and p and p[0] in ("<=", "<") and len(p) == 3:
            if is_name(p[1]) and const_value(p[2]) is not None:
                out.setdefault(p[1], [None, None])[1] = const_value(p[2])
            elif is_name(p[2]) and const_value(p[1]) is not None:
                out.setdefault(p[2], [None, None])[0] = const_value(p[1])
        elif isinstance(p, list) and p and p[0] in (">=", ">") and len(p) == 3:
            if is_name(p[1]) and const_value(p[2]) is not None:
                out.setdefault(p[1], [None, None])[0] = const_value(p[2])
            elif is_name(p[2]) and const_value(p[1]) is not None:
                out.setdefault(p[2], [None, None])[1] = const_value(p[1])
    if pre is not None:
        walk(pre)
    return {k: tuple(v) for k, v in out.items() if None not in v and v[0] < v[1]}


def load_all():
    """Returns (instances, report) where instances are (name, Problem) pairs."""
    insts, report = [], {"cores": 0, "no_bounds": 0, "unsupported": {}, "supported": 0}
    for path in sorted(DATA.glob("*.fpcore")):
        toks = tokenize(path.read_text())
        i = 0
        while i < len(toks):
            if toks[i] != "(":
                i += 1
                continue
            form, i = read(toks, i)
            if not form or form[0] != "FPCore":
                continue
            report["cores"] += 1
            args = form[1] if isinstance(form[1], list) else form[2]
            names = [a if isinstance(a, str) else a[0] for a in args]
            props, k = {}, 2 if isinstance(form[1], list) else 3
            while k < len(form) - 1 and isinstance(form[k], str) and form[k].startswith(":"):
                props[form[k]] = form[k + 1]
                k += 2
            body = form[-1]
            title = props.get(":name", f"{path.stem}#{report['cores']}").strip('"')
            box = bounds(props.get(":pre"), set(names))
            if len(box) != len(names):
                report["no_bounds"] += 1
                continue
            env = {n: Expr("var", value=f"v{j}") for j, n in enumerate(names)}
            try:
                f = convert(body, env)
            except Unsupported as exc:
                key = str(exc).split()[0] + " " + str(exc).split()[-1]
                report["unsupported"][key] = report["unsupported"].get(key, 0) + 1
                continue
            except RecursionError:
                continue
            bx = {f"v{j}": box[n] for j, n in enumerate(names)}
            x0 = {k2: (lo + hi) / 2 for k2, (lo, hi) in bx.items()}
            report["supported"] += 1
            insts.append((f"{path.stem}: {title}", Problem.build(f, bx, x0)))
    return insts, report


# ------------------------------------------------------------------ FPTaylor input files

FPT = DATA.parent / "fptaylor"
TOKEN = re.compile(r"\s*(\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?|[A-Za-z_][A-Za-z_0-9]*|[()+\-*/^,])")


def _tok(s):
    pos, out = 0, []
    s = s.strip()
    while pos < len(s):
        m = TOKEN.match(s, pos)
        if not m:
            raise Unsupported(f"token {s[pos:pos+8]!r}")
        out.append(m.group(1))
        pos = m.end()
    return out


def _expr(toks, env):
    pos = 0

    def peek():
        return toks[pos] if pos < len(toks) else None

    def eat(t=None):
        nonlocal pos
        x = toks[pos]
        if t and x != t:
            raise Unsupported(f"expected {t}")
        pos += 1
        return x

    def atom():
        t = eat()
        if t == "(":
            e = add()
            eat(")")
            return e
        if t == "-":
            return Expr("neg", (power(),))
        if t == "+":
            return power()
        v = number(t)
        if v is not None:
            return Expr("const", value=v)
        if peek() == "(":
            eat("(")
            arg = add()
            eat(")")
            if t in ("rnd", "rnd64", "rnd32", "rnd16"):
                return arg
            if t == "sqrt":
                return Expr("sqrt", (arg,))
            raise Unsupported(f"function {t}")
        if t in env:
            return env[t]
        raise Unsupported(f"symbol {t}")

    def power():
        base = atom()
        if peek() == "^":
            eat()
            e = const_value(eat())
            if e is None or e.denominator != 1 or not 0 <= e <= 12:
                raise Unsupported("exponent")
            return Expr("pow", (base,), int(e))
        return base

    def mul():
        e = power()
        while peek() in ("*", "/"):
            op = "mul" if eat() == "*" else "div"
            e = Expr(op, (e, power()))
        return e

    def add():
        e = mul()
        while peek() in ("+", "-"):
            op = "add" if eat() == "+" else "sub"
            e = Expr(op, (e, mul()))
        return e

    e = add()
    if pos != len(toks):
        raise Unsupported("trailing tokens")
    return e


def load_fptaylor():
    """FPTaylor-syntax benchmarks; one instance per Expressions entry, boxes from Variables."""
    insts, rep, seen = [], {"files": 0, "supported": 0, "unsupported": {}}, set()
    for path in sorted(FPT.rglob("*.txt")):
        if path.name.endswith("_fp.txt") or path.name == "README.txt":
            continue
        text = re.sub(r"//[^\n]*", "", path.read_text())
        parts = re.split(r"\b(Constants|Variables|Definitions|Expressions)\b", text)
        sec = {parts[i]: parts[i + 1] for i in range(1, len(parts) - 1, 2)}
        if "Variables" not in sec or "Expressions" not in sec:
            continue
        rep["files"] += 1
        try:
            env, box = {}, {}
            for st in re.split(r"[;,]", sec.get("Constants", "")):
                if "=" in st:
                    n, v = st.split("=", 1)
                    env[n.strip()] = Expr("const", value=Q(Decimal(v.strip())))
            for m in re.finditer(r"(?:(?:real|float\d*)\s+)?(\w+)\s+in\s+\[([^,\]]+),([^\]]+)\]", sec["Variables"]):
                lo, hi = Q(Decimal(m[2].strip())), Q(Decimal(m[3].strip()))
                if lo == hi:
                    env[m[1]] = Expr("const", value=lo)  # degenerate range: a constant
                else:
                    box[m[1]] = (lo, hi)
                    env[m[1]] = Expr("var", value=m[1])
            names = list(box)
            for st in sec.get("Definitions", "").split(";"):
                m = re.match(r"\s*(\w+)\s*(?:rnd\d*)?=\s*(.+)", st, re.S)
                if m:
                    env[m[1]] = _expr(_tok(m[2]), env)
            for st in sec["Expressions"].split(";"):
                m = re.match(r"\s*(\w+)\s*(?:rnd\d*)?=\s*(.+)", st, re.S)
                if not m:
                    continue
                f = _expr(_tok(m[2]), env)
                key = (m[1], repr(f))
                if key in seen:
                    continue
                seen.add(key)
                ren = {n: f"v{j}" for j, n in enumerate(names)}
                bx = {ren[n]: box[n] for n in names}
                f = _rename(f, ren)
                x0 = {k: (lo + hi) / 2 for k, (lo, hi) in bx.items()}
                insts.append((f"FPTaylor {path.parent.name}/{m[1]}", Problem.build(f, bx, x0)))
                rep["supported"] += 1
        except (Unsupported, RecursionError) as exc:
            k = str(exc).split()[0] + " " + str(exc).split()[-1]
            rep["unsupported"][k] = rep["unsupported"].get(k, 0) + 1
    return insts, rep


def _rename(e, ren):
    if e.op == "var":
        return Expr("var", value=ren[e.value])
    return Expr(e.op, tuple(_rename(a, ren) for a in e.args), e.value)


def load_external():
    a, ra = load_all()
    b, rb = load_fptaylor()
    return a + b, {"fpbench": ra, "fptaylor": rb}
