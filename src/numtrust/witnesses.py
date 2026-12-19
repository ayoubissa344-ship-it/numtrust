"""The sixteen instances of the independence theorem."""
from fractions import Fraction
from itertools import product

from .certify import Claim, Problem


def witness(S: bool, E: bool, C: bool, D: bool):
    k = "0.1" if S else "10"
    f = f"{k}*x" + ("" if D else " + 0*sqrt(2*x + 1)")
    problem = Problem.build(f, {"x": (-1, 1)}, {"x": "1/2"})
    y = Fraction(k) / 2 + (0 if E else 1)
    invariant = "y + 100" if C else "y - 100"
    return problem, Claim.build(y, "0.01", 1, [invariant])


def all_witnesses():
    for bits in product((True, False), repeat=4):
        yield bits, witness(*bits)
