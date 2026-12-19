"""Plain floating-point evaluation used only by the heuristic baselines."""
import numpy as np


def feval(e, env, t=np.float64):
    """Evaluate expression tree ``e`` in precision ``t``.

    ``env`` maps variable names to scalars or arrays; a bare scalar/array is read as ``{"x": env}``.
    """
    if not isinstance(env, dict):
        env = {"x": env}
    op = e.op
    if op == "const":
        return t(float(e.value))
    if op == "var":
        return t(env[e.value]) if np.isscalar(env[e.value]) else np.asarray(env[e.value], dtype=t)
    a = feval(e.args[0], env, t)
    with np.errstate(all="ignore"):
        if op == "neg":
            return -a
        if op == "pow":
            return a ** e.value
        if op == "sqrt":
            return np.sqrt(a)
        b = feval(e.args[1], env, t)
        return {"add": np.add, "sub": np.subtract, "mul": np.multiply,
                "div": np.divide}[op](a, b)
