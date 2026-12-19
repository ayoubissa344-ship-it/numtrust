"""Interval arithmetic with exact rational endpoints and outward dyadic rounding.

Every operation returns a superset of the exact image. No property of the host
floating-point unit is used.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import isqrt

PRECISION = 120  # significant bits kept in each endpoint


class DomainViolation(Exception):
    """An operation is not provably defined on its argument interval."""

    def __init__(self, reason: str, certain: bool):
        super().__init__(reason)
        self.certain = certain  # True: undefined for EVERY point of the input


def _round(q: Fraction, up: bool) -> Fraction:
    """Round q outward to about PRECISION significant bits."""
    if q == 0:
        return q
    shift = PRECISION - (abs(q.numerator).bit_length() - q.denominator.bit_length())
    num = q.numerator << shift if shift > 0 else q.numerator
    den = q.denominator << -shift if shift < 0 else q.denominator
    n = -((-num) // den) if up else num // den
    return Fraction(n, 1 << shift) if shift >= 0 else Fraction(n << -shift)


def _sqrt_bound(q: Fraction, up: bool) -> Fraction:
    scale = 1 << PRECISION
    scaled = q.numerator * scale * scale
    r = isqrt(scaled // q.denominator)
    if up and r * r * q.denominator != scaled:
        r += 1
    return Fraction(r, scale)


@dataclass(frozen=True)
class Interval:
    lo: Fraction
    hi: Fraction

    @staticmethod
    def make(lo, hi=None) -> "Interval":
        lo = Fraction(lo)
        hi = lo if hi is None else Fraction(hi)
        if lo > hi:
            raise ValueError("empty interval")
        return Interval(lo, hi)

    @staticmethod
    def _out(lo: Fraction, hi: Fraction) -> "Interval":
        return Interval(_round(lo, False), _round(hi, True))

    @property
    def width(self) -> Fraction:
        return self.hi - self.lo

    @property
    def mid(self) -> Fraction:
        return (self.lo + self.hi) / 2

    def __add__(self, o):
        return self._out(self.lo + o.lo, self.hi + o.hi)

    def __sub__(self, o):
        return self._out(self.lo - o.hi, self.hi - o.lo)

    def __neg__(self):
        return Interval(-self.hi, -self.lo)

    def __mul__(self, o):
        p = (self.lo * o.lo, self.lo * o.hi, self.hi * o.lo, self.hi * o.hi)
        return self._out(min(p), max(p))

    def __truediv__(self, o):
        if o.lo <= 0 <= o.hi:
            raise DomainViolation("division by zero", certain=(o.lo == 0 == o.hi))
        return self * self._out(1 / o.hi, 1 / o.lo)

    def power(self, n: int):
        if n == 0:
            return Interval.make(1)
        a, b = self.lo ** n, self.hi ** n
        if n % 2 == 1:
            return self._out(a, b)
        if self.lo <= 0 <= self.hi:
            return self._out(Fraction(0), max(a, b))
        return self._out(min(a, b), max(a, b))

    def sqrt(self):
        if self.lo < 0:
            raise DomainViolation("sqrt of a negative number", certain=self.hi < 0)
        return Interval(_sqrt_bound(self.lo, False), _sqrt_bound(self.hi, True))

    def intersect(self, o):
        return Interval(max(self.lo, o.lo), min(self.hi, o.hi))
