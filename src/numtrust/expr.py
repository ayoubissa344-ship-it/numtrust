"""Expression trees: safe parsing, interval evaluation, forward-mode derivatives."""
from __future__ import annotations

import ast
from dataclasses import dataclass
from fractions import Fraction

from .interval import DomainViolation, Interval

_BINOPS = {ast.Add: "add", ast.Sub: "sub", ast.Mult: "mul", ast.Div: "div"}


@dataclass(frozen=True)
class Expr:
    op: str
    args: tuple = ()
    value: object = None

    def variables(self) -> set:
        if self.op == "var":
            return {self.value}
        return set().union(*(a.variables() for a in self.args)) if self.args else set()


def parse(text: str) -> Expr:
    """Parse + - * / ** (non-negative integer) and sqrt. Nothing is eval'ed."""
    def walk(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            src = ast.get_source_segment(text, n)
            return Expr("const", value=Fraction(src))  # decimal literals stay exact
        if isinstance(n, ast.Name):
            return Expr("var", value=n.id)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return Expr("neg", (walk(n.operand),))
        if isinstance(n, ast.BinOp) and type(n.op) in _BINOPS:
            return Expr(_BINOPS[type(n.op)], (walk(n.left), walk(n.right)))
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow):
            e = n.right
            if isinstance(e, ast.Constant) and type(e.value) is int and e.value >= 0:
                return Expr("pow", (walk(n.left),), e.value)
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                and n.func.id == "sqrt" and len(n.args) == 1 and not n.keywords):
            return Expr("sqrt", (walk(n.args[0]),))
        raise ValueError(f"unsupported syntax: {ast.dump(n)[:60]}")
    return walk(ast.parse(text, mode="eval").body)


def evaluate(e: Expr, box: dict, partial: list | None = None) -> Interval:
    """Natural interval extension.

    With ``partial`` given, a sqrt argument that straddles zero is clipped to its
    non-negative part and the event is recorded: the result then encloses f over
    the points of the box where f is defined.
    """
    op = e.op
    if op == "const":
        return Interval.make(e.value)
    if op == "var":
        return box[e.value]
    a = evaluate(e.args[0], box, partial)
    if op == "neg":
        return -a
    if op == "pow":
        return a.power(e.value)
    if op == "sqrt":
        if partial is not None and a.lo < 0 <= a.hi:
            partial.append(e)
            a = Interval(Fraction(0), a.hi)
        return a.sqrt()
    b = evaluate(e.args[1], box, partial)
    if op == "add":
        return a + b
    if op == "sub":
        return a - b
    if op == "mul":
        return a * b
    return a / b


def gradient(e: Expr, box: dict):
    """Return (value, {var: partial}) as intervals (forward mode)."""
    zero, names = Interval.make(0), list(box)

    def walk(e):
        op = e.op
        if op == "const":
            return Interval.make(e.value), {v: zero for v in names}
        if op == "var":
            return box[e.value], {v: Interval.make(int(v == e.value)) for v in names}
        a, da = walk(e.args[0])
        if op == "neg":
            return -a, {v: -da[v] for v in names}
        if op == "pow":
            n = e.value
            if n == 0:
                return Interval.make(1), {v: zero for v in names}
            k = Interval.make(n) * a.power(n - 1)
            return a.power(n), {v: k * da[v] for v in names}
        if op == "sqrt":
            r = a.sqrt()
            if r.lo == 0:
                raise DomainViolation("derivative of sqrt unbounded", certain=False)
            k = Interval.make(1) / (Interval.make(2) * r)
            return r, {v: k * da[v] for v in names}
        b, db = walk(e.args[1])
        if op == "add":
            return a + b, {v: da[v] + db[v] for v in names}
        if op == "sub":
            return a - b, {v: da[v] - db[v] for v in names}
        if op == "mul":
            return a * b, {v: da[v] * b + a * db[v] for v in names}
        q = a / b
        return q, {v: (da[v] - q * db[v]) / b for v in names}
    return walk(e)


def _monotone_range(e: Expr, box: dict, grad: dict, mean_value: bool):
    """Range bound from monotonicity, or None when no variable is provably monotone on ``box``.

    If the derivative enclosure of x_i is >= 0 (resp. <= 0) on the convex box, then for every point
    x in the box f(x) >= f(x with x_i at its lower (resp. upper) end), and symmetrically for the
    upper bound. Applying this to all monotone variables at once is valid because each derivative
    enclosure holds on the whole box. The two face boxes are then enclosed without further recursion.
    """
    low, high, any_monotone = {}, {}, False
    for v, x in box.items():
        g = grad[v]
        if x.width > 0 and g.lo >= 0:
            low[v], high[v], any_monotone = Interval.make(x.lo), Interval.make(x.hi), True
        elif x.width > 0 and g.hi <= 0:
            low[v], high[v], any_monotone = Interval.make(x.hi), Interval.make(x.lo), True
        else:
            low[v] = high[v] = x
    if not any_monotone:
        return None
    lo_box = enclose(e, low, mean_value, None, False)
    hi_box = enclose(e, high, mean_value, None, False)
    return Interval(lo_box.lo, hi_box.hi) if lo_box.lo <= hi_box.hi else None


def enclose(e: Expr, box: dict, mean_value: bool = True,
            partial: list | None = None, monotone: bool = False) -> Interval:
    """Natural extension, intersected with the mean-value form and, optionally, a monotonicity bound."""
    natural = evaluate(e, box, partial)
    if partial or not (mean_value or monotone) or all(x.width == 0 for x in box.values()):
        return natural
    try:
        _, grad = gradient(e, box)
        result = natural
        if mean_value:
            centre = {v: Interval.make(x.mid) for v, x in box.items()}
            mv = evaluate(e, centre)
            for v, x in box.items():
                mv = mv + grad[v] * (x - centre[v])
            result = result.intersect(mv)
        if monotone:
            m = _monotone_range(e, box, grad, mean_value)
            if m is not None:
                result = result.intersect(m)
    except DomainViolation:
        return natural
    return result
