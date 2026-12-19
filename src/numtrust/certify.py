"""Four-axis certification with three-valued verdicts and replayable certificates."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction

from .expr import Expr, enclose, evaluate, parse
from .interval import DomainViolation, Interval


class Verdict(str, Enum):
    TRUE = "true"
    FALSE = "false"
    UNKNOWN = "unknown"


@dataclass
class Problem:
    """f over the box X, with the nominal input x0 inside X."""
    f: Expr
    box: dict   # name -> (lo, hi)
    x0: dict    # name -> value

    @staticmethod
    def build(f, box, x0) -> "Problem":
        f = parse(f) if isinstance(f, str) else f
        box = {k: (Fraction(a), Fraction(b)) for k, (a, b) in box.items()}
        x0 = {k: Fraction(v) for k, v in x0.items()}
        if set(x0) != set(box) or not f.variables() <= set(box):
            raise ValueError("variables of f, box and x0 do not agree")
        if any(not box[k][0] <= x0[k] <= box[k][1] for k in box):
            raise ValueError("x0 must lie in the box")
        return Problem(f, box, x0)


@dataclass
class Claim:
    """Reported value y, tolerances tau (error) and sigma (stability), invariants.

    Each invariant is an expression in `y` and must evaluate to >= 0.
    """
    y: Fraction
    tau: Fraction
    sigma: Fraction
    invariants: tuple = ()

    @staticmethod
    def build(y, tau, sigma, invariants=()) -> "Claim":
        tau, sigma = Fraction(tau), Fraction(sigma)
        if tau < 0 or sigma < 0:
            raise ValueError("tolerances must be non-negative")
        inv = tuple(parse(i) if isinstance(i, str) else i for i in invariants)
        return Claim(Fraction(y), tau, sigma, inv)


@dataclass
class Report:
    axes: dict                       # "S","E","C","D" -> Verdict
    witnesses: dict = field(default_factory=dict)
    leaves: list = field(default_factory=list)   # bisection paths
    boxes_examined: int = 0

    @property
    def status(self) -> str:
        if all(v is Verdict.TRUE for v in self.axes.values()):
            return "CERTIFIED"
        if any(v is Verdict.FALSE for v in self.axes.values()):
            return "REFUTED"
        return "UNKNOWN"


def _split(box: dict, root: dict):
    """Deterministic bisection of the relatively widest coordinate."""
    def rel(v):
        w = root[v][1] - root[v][0]
        return box[v].width / w if w else Fraction(0)
    v = max(sorted(box), key=rel)
    m = box[v].mid
    return ({**box, v: Interval(box[v].lo, m)}, {**box, v: Interval(m, box[v].hi)})


def _point(f: Expr, p: dict):
    return evaluate(f, {k: Interval.make(v) for k, v in p.items()})


def _nominal(problem: Problem):
    try:
        return _point(problem.f, problem.x0), None
    except DomainViolation as exc:
        return None, exc


def _error_axis(F0, exc, claim: Claim) -> Verdict:
    if F0 is None:
        return Verdict.FALSE if exc.certain else Verdict.UNKNOWN
    if max(abs(claim.y - F0.lo), abs(claim.y - F0.hi)) <= claim.tau:
        return Verdict.TRUE
    if claim.y < F0.lo - claim.tau or claim.y > F0.hi + claim.tau:
        return Verdict.FALSE
    return Verdict.UNKNOWN


def _consistency_axis(claim: Claim) -> Verdict:
    result = Verdict.TRUE
    for inv in claim.invariants:
        try:
            g = evaluate(inv, {"y": Interval.make(claim.y)})
        except DomainViolation:
            return Verdict.FALSE
        if g.hi < 0:
            return Verdict.FALSE
        if g.lo < 0:
            result = Verdict.UNKNOWN
    return result


def certify(problem: Problem, claim: Claim, budget: int = 4000,
            mean_value: bool = True, monotone: bool = True) -> Report:
    """Decide the four axes. TRUE/FALSE are proofs; UNKNOWN is an abstention."""
    F0, exc = _nominal(problem)
    E = _error_axis(F0, exc, claim)
    C = _consistency_axis(claim)
    root = {k: Interval(*v) for k, v in problem.box.items()}
    queue = deque([("", root)])
    witnesses, leaves = {}, []
    s_false = d_false = False
    s_open = F0 is None
    d_open = False
    examined = 0

    while queue and examined < budget and not (d_false and (s_false or F0 is None)):
        path, box = queue.popleft()
        examined += 1
        clipped = []
        try:
            R = enclose(problem.f, box, mean_value, clipped, monotone)
        except DomainViolation as err:
            R = None
            if err.certain and not d_false:
                d_false = True
                witnesses["D"] = {k: str(v.mid) for k, v in box.items()}
            if err.certain:
                continue  # the whole box lies outside the domain
        if R is not None and F0 is not None:
            if R.lo >= F0.hi - claim.sigma and R.hi <= F0.lo + claim.sigma:
                if not clipped:
                    leaves.append(path)
                    continue
                if d_false:
                    continue  # S holds on the defined part of this box
        # look for exact counterexamples at the two extreme corners and midpoint
        for pick in ("lo", "mid", "hi"):
            p = {k: getattr(v, pick) for k, v in box.items()}
            try:
                val = _point(problem.f, p)
            except DomainViolation as err:
                if err.certain and not d_false:
                    d_false = True
                    witnesses["D"] = {k: str(v) for k, v in p.items()}
                continue
            if F0 is not None and not s_false and (
                    val.lo > F0.hi + claim.sigma or val.hi < F0.lo - claim.sigma):
                s_false = True
                witnesses["S"] = {k: str(v) for k, v in p.items()}
        if R is not None and not clipped and s_false:
            continue  # domain already proven on this box; S already decided
        if all(v.width == 0 for v in box.values()):
            s_open = True
            d_open = d_open or R is None or bool(clipped)
            continue
        a, b = _split(box, problem.box)
        queue.append((path + "0", a))
        queue.append((path + "1", b))

    if queue:  # unexplored boxes remain
        s_open = d_open = True
    S = Verdict.FALSE if s_false else Verdict.UNKNOWN if s_open else Verdict.TRUE
    D = Verdict.FALSE if d_false else Verdict.UNKNOWN if d_open else Verdict.TRUE
    axes = {"S": S, "E": E, "C": C, "D": D}
    certified = all(v is Verdict.TRUE for v in axes.values())
    return Report(axes, witnesses, leaves if certified else [], examined)


def check_certificate(problem: Problem, claim: Claim, leaves: list,
                      mean_value: bool = True, monotone: bool = True) -> bool:
    """Replay a CERTIFIED certificate without any search."""
    paths = set(leaves)
    if not paths or len(paths) != len(leaves):
        return False
    if any(p[:i] in paths for p in paths for i in range(len(p))):
        return False  # not prefix free
    if sum(Fraction(1, 2 ** len(p)) for p in paths) != 1:
        return False  # the leaves do not tile the root box
    F0, exc = _nominal(problem)
    if _error_axis(F0, exc, claim) is not Verdict.TRUE:
        return False
    if _consistency_axis(claim) is not Verdict.TRUE:
        return False
    for path in paths:
        box = {k: Interval(*v) for k, v in problem.box.items()}
        for bit in path:
            box = _split(box, problem.box)[int(bit)]
        clipped = []
        try:
            R = enclose(problem.f, box, mean_value, clipped, monotone)
        except DomainViolation:
            return False
        if clipped:
            return False
        if not (R.lo >= F0.hi - claim.sigma and R.hi <= F0.lo + claim.sigma):
            return False
    return True
