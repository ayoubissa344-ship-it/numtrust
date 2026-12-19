"""All figures of the paper and README. Every figure is a pure function of computed results."""
from __future__ import annotations

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, ListedColormap
from matplotlib.patches import FancyBboxPatch, Rectangle

from common import C, panel, save, wilson

DEPTH = LinearSegmentedColormap.from_list("depth", ["#dbeafe", "#60a5fa", "#2563eb", "#4c1d95"])
LABELS = {"trust": "Run and trust (no checks)", "agree": "float32/64 agreement + recompute", "grid": "Dense grid",
          "sobol": "Sobol sampling (1k)", "optim": "Global optimiser (DE)", "cas": "SymPy critical points",
          "mpiv": "mpmath.iv bisection", "nt1": "numtrust, one box", "ntb": "numtrust, bisection",
          "ntf": "numtrust, + mean-value", "ntm": "numtrust, full (+ monotone)"}
ORDER = list(LABELS)
KIND = {"trust": "heuristic", "agree": "heuristic", "grid": "heuristic", "sobol": "heuristic",
        "optim": "heuristic", "cas": "exact", "mpiv": "interval", "nt1": "interval",
        "ntb": "interval", "ntf": "interval", "ntm": "interval"}
KCOL = {"heuristic": C["bad"], "exact": C["amber"], "interval": C["blue"]}


# ------------------------------------------------------------------ framework figures

def fig_independence(rows, patterns):
    fig, ax = plt.subplots(figsize=(7.2, 2.7))
    axes_names = ["S  stability", "E  error", "C  consistency", "D  domain"]
    for j, got in enumerate(rows):
        for i, v in enumerate(got):
            ax.add_patch(FancyBboxPatch((j + .06, 3 - i + .06), .88, .88, boxstyle="round,pad=0,rounding_size=.14",
                                        fc=("#dcfce7" if v else "#fee2e2"), ec=(C["ok"] if v else C["bad"]), lw=1))
            ax.text(j + .5, 3 - i + .5, "\u2713" if v else "\u2717", ha="center", va="center", fontsize=10,
                    color=C["ok"] if v else C["bad"], fontweight="bold")
        ax.text(j + .5, -.35, "".join("T" if b else "F" for b in patterns[j]), ha="center", va="center",
                fontsize=6.5, family="DejaVu Sans Mono", color=C["mute"])
    ax.set_yticks([3.5 - i for i in range(4)], axes_names)
    ax.set_xticks([j + .5 for j in range(16)], [str(j + 1) for j in range(16)])
    ax.set_xlim(0, 16); ax.set_ylim(-.7, 4); ax.grid(False)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xlabel("witness instance (second row of labels: intended pattern of S E C D)")
    ax.set_title("All 16 truth patterns are realised and decided as intended")
    save(fig, "fig2_independence")


def fig_precision(errs, precs, enclosure):
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.4, 2.9))
    bad = np.array([e > 1e-3 for e in errs])
    a.scatter(np.array(precs)[~bad], np.array(errs)[~bad], s=16, c=C["ok"], label="correct to 3 digits", zorder=3)
    a.scatter(np.array(precs)[bad], np.array(errs)[bad], s=16, c=C["bad"], label="wrong", zorder=3)
    a.set_yscale("log"); a.set_xlabel("decimal working precision (digits)"); a.set_ylabel("absolute error")
    a.set_title("Rump's expression, plain evaluation"); a.legend(loc="lower left")
    panel(a, "a")
    bits = [e["bits"] for e in enclosure]
    wid = [max(e["width"], 1e-80) for e in enclosure]
    b.plot(bits, wid, "o-", color=C["blue"], ms=4, lw=1.4, label="enclosure width")
    b.fill_between(bits, 1e-80, wid, color=C["blue"], alpha=.08)
    b.axhline(1e-6, color=C["amber"], ls="--", lw=1)
    b.text(bits[-1], 1.6e-6, "tolerance 1e-6", color=C["amber"], ha="right", va="bottom", fontsize=7.5)
    b.set_yscale("log"); b.set_xlabel("interval precision (bits)"); b.set_ylabel("width of enclosure of f")
    ok = all(e["contains"] for e in enclosure)
    b.set_title("numtrust enclosure of the same value")
    b.text(.03, .05, "exact value inside every enclosure" if ok else "CONTAINMENT FAILED", transform=b.transAxes,
           color=C["ok"] if ok else C["bad"], fontsize=8, fontweight="bold")
    panel(b, "b")
    save(fig, "fig3_precision")


def fig_width(ns, res, orders):
    fig, ax = plt.subplots(figsize=(5.4, 2.9))
    ns = np.array(ns, float)
    for key, col, m, lab in (("natural", C["amber"], "o", "natural extension"),
                             ("mean-value", C["blue"], "s", "natural \u2229 mean-value")):
        ax.loglog(ns, res[key], m + "-", color=col, ms=4, lw=1.4, label=f"{lab}  (order {orders[key]:.2f})")
    for p, y0 in ((1, res["natural"][2]), (2, res["mean-value"][2])):
        ax.loglog(ns, y0 * (ns / ns[2]) ** -p, ":", color=C["mute"], lw=1)
    ax.text(ns[-1], res["natural"][2] * (ns[-1] / ns[2]) ** -1 * 1.6, "slope \u22121", fontsize=7.5, color=C["mute"], ha="right")
    ax.text(ns[-1], res["mean-value"][2] * (ns[-1] / ns[2]) ** -2 * 1.6, "slope \u22122", fontsize=7.5, color=C["mute"], ha="right")
    ax.set_xlabel("number of subintervals"); ax.set_ylabel("excess width over exact range")
    ax.set_title("Enclosure order on x\u00b3 \u2212 2x\u00b2 + x"); ax.legend()
    save(fig, "fig4_width")


def fig_adversary(xs, hv, qs, sup_seen):
    fig, ax = plt.subplots(figsize=(5.8, 2.9))
    ax.plot(xs, xs, color=C["blue"], lw=1.6, label="f(x) = x    (sup |f \u2212 f(0)| = 1)")
    ax.plot(xs, hv, color=C["bad"], lw=1, label=f"h(x) = f(x) + M\u00b7\u220f(x \u2212 q\u1d62)\u00b2    (peak \u2248 {sup_seen:.0f})")
    ax.plot(qs, qs, "o", color=C["ink"], ms=4.5, zorder=4, label="7 queried points: f and h agree")
    ax.set_ylim(-1, min(max(hv) * 1.05, 40)); ax.set_xlabel("x")
    ax.set_title("Finite evidence cannot rule out a hidden spike (Theorem 3)"); ax.legend(loc="upper left")
    save(fig, "fig6_adversary")


def fig_cost(deltas, res):
    fig, ax = plt.subplots(figsize=(5.4, 2.9))
    for key, col, m, lab in (("natural", C["amber"], "o", "natural extension"),
                             ("mean-value", C["blue"], "s", "natural \u2229 mean-value")):
        ax.loglog(deltas, res[key], m + "-", color=col, ms=4, lw=1.4, label=lab)
    ax.invert_xaxis(); ax.set_xlabel("relative margin \u03b4 (harder \u2192)"); ax.set_ylabel("boxes examined")
    ax.set_title("Cost of certifying S on x(1 \u2212 x) as the margin shrinks"); ax.legend()
    save(fig, "fig7_cost")


def _counts(rows):
    t = {"true_accept": 0, "false_accept": 0, "reject": 0, "false_reject": 0, "unknown": 0}
    for r in rows:
        if r["out"] == "accept":
            t["true_accept" if r["good"] else "false_accept"] += 1
        elif r["out"] == "reject":
            t["reject"] += 1
            t["false_reject"] += r["good"]
        else:
            t["unknown"] += 1
    return t


def fig_failmap(raw, groups):
    keys = [k for k in ORDER]
    cols = [g for g in groups]
    M = np.full((len(keys), len(cols)), np.nan)
    N = np.zeros((len(keys), len(cols)), int)
    for j, (b, pred, lab) in enumerate(cols):
        for i, k in enumerate(keys):
            if k not in raw[b]:
                continue
            rows = [r for r in raw[b][k] if pred(r["family"]) and not r["good"]]
            if rows:
                fa = sum(r["out"] == "accept" for r in rows)
                M[i, j], N[i, j] = fa / len(rows), fa
    fig, ax = plt.subplots(figsize=(10.2, 3.9))
    cmap = LinearSegmentedColormap.from_list("fa", ["#f8fafc", "#fecaca", "#dc2626", "#7f1d1d"])
    im = ax.imshow(M, cmap=cmap, vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(cols)), [c[2] for c in cols], rotation=40, ha="right")
    ax.set_yticks(range(len(keys)), [LABELS[k] for k in keys])
    for i in range(len(keys)):
        for j in range(len(cols)):
            if np.isnan(M[i, j]):
                ax.text(j, i, "\u2013", ha="center", va="center", color=C["grey"])
            else:
                ax.text(j, i, str(N[i, j]), ha="center", va="center", fontsize=7.5,
                        color="white" if M[i, j] > .5 else (C["ink"] if N[i, j] else C["grey"]))
    xs = []
    prev = None
    for j, c in enumerate(cols):
        if prev is not None and c[0] != prev:
            xs.append(j - .5)
        prev = c[0]
    for x in xs:
        ax.axvline(x, color="white", lw=4)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    cb = fig.colorbar(im, ax=ax, fraction=.025, pad=.01)
    cb.set_label("false-accept rate among untrustworthy instances"); cb.outline.set_visible(False)
    ax.set_title("Where each method wrongly accepts (cell text: number of false accepts)")
    save(fig, "fig10_failmap")


def _leaves(ax, boxes, depths, scale, alpha=.85):
    for (x0, x1, y0, y1), d in zip(boxes, depths):
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=DEPTH(min(d / scale, 1)), ec="white", lw=.5,
                               alpha=alpha, zorder=1))


def fig_anatomy(cert, ref):
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.8, 3.2), sharey=True)
    lo_y = min(d["f0"] - d["sigma"] for d in (cert, ref)) - .45
    hi_y = max(d["f0"] + d["sigma"] for d in (cert, ref)) + .2
    for ax, d, tag, title in ((a, cert, "a", "CERTIFIED: the leaves tile the box"),
                              (b, ref, "b", "REFUTED: an exact witness")):
        xs = np.linspace(d["lo"], d["hi"], len(d["curve"]))
        if d["boxes"]:
            _leaves(ax, d["boxes"], d["depths"], 8)
        ax.axhspan(d["f0"] - d["sigma"], d["f0"] + d["sigma"], color=C["ok"], alpha=.07, zorder=0)
        for s in (-1, 1):
            ax.axhline(d["f0"] + s * d["sigma"], color=C["ok"], lw=1, ls="--", zorder=2)
        ax.plot(xs, d["curve"], color=C["ink"], lw=1.5, zorder=3)
        ax.plot([d["x0"]], [d["f0"]], "o", color=C["ink"], ms=5, zorder=4)
        ax.annotate("x\u2080", (d["x0"], d["f0"]), textcoords="offset points", xytext=(5, 6), fontsize=8)
        ax.set_xlabel("x"); ax.set_title(title); ax.set_ylim(lo_y, hi_y)
        ax.text(.02, .03, f"band f(x\u2080) \u00b1 \u03c3, \u03c3 = {d['sigma_label']} \u00b7 {d['examined']} boxes",
                transform=ax.transAxes, fontsize=7.2, color=C["mute"])
        panel(ax, tag)
    if ref["witness"] is not None:
        wx, wy = ref["witness"]
        b.plot([wx], [wy], "*", color=C["bad"], ms=13, zorder=5)
        b.annotate("witness:\n|f(x) \u2212 f(x\u2080)| > \u03c3", (wx, wy), textcoords="offset points",
                   xytext=(16, -30), ha="left", fontsize=8, color=C["bad"],
                   arrowprops={"arrowstyle": "-", "color": C["bad"], "lw": .8})
    a.set_ylabel("f(x) and its enclosure on each leaf")
    sm = plt.cm.ScalarMappable(cmap=DEPTH, norm=plt.Normalize(0, 8))
    cb = fig.colorbar(sm, ax=[a, b], location="right", fraction=.03, pad=.02)
    cb.set_label("bisection depth of the leaf"); cb.outline.set_visible(False)
    save(fig, "fig8_anatomy")


def fig_tiling(cert, ref, hist):
    fig, axs = plt.subplots(1, 3, figsize=(9.4, 3.1), gridspec_kw={"width_ratios": [1, 1, .85]})
    X, Y, Z = cert["grid"]
    for ax, d, title, tag in ((axs[0], cert, "CERTIFIED", "a"), (axs[1], ref, "REFUTED", "b")):
        if d["boxes"]:
            _leaves(ax, d["boxes"], d["depths"], 10, alpha=.6)
        ax.contour(X, Y, Z, levels=12, colors=C["ink"], linewidths=.5, alpha=.55, zorder=2)
        ax.plot(*d["x0"], "o", color=C["ink"], ms=5, zorder=4)
        ax.set_xlim(-1.06, 1.06); ax.set_ylim(-1.06, 1.06); ax.set_aspect("equal")
        ax.set_xlabel("x"); ax.set_title(f"{title}, \u03c3 = {d['sigma_label']}"); ax.grid(False); panel(ax, tag)
    if ref["witness"] is not None:
        axs[1].plot(*ref["witness"], "*", color=C["bad"], ms=14, zorder=5, clip_on=False)
        axs[1].annotate("witness", ref["witness"], textcoords="offset points", xytext=(10, -22), fontsize=8,
                        color=C["bad"], arrowprops={"arrowstyle": "-", "color": C["bad"], "lw": .8})
    axs[1].text(.03, .03, f"{ref['examined']} boxes before the witness", transform=axs[1].transAxes, fontsize=7.2,
                color=C["mute"], bbox={"fc": "white", "ec": "none", "alpha": .7})
    axs[0].set_ylabel("y")
    axs[0].text(.03, .03, f"{len(cert['boxes'])} leaves, {cert['examined']} boxes", transform=axs[0].transAxes,
                fontsize=7.2, color=C["mute"], bbox={"fc": "white", "ec": "none", "alpha": .7})
    depths, counts = hist
    axs[2].bar(depths, counts, color=[DEPTH(min(d / 10, 1)) for d in depths], width=.8)
    axs[2].yaxis.set_major_locator(plt.MaxNLocator(integer=True))
    axs[2].set_xlabel("leaf depth"); axs[2].set_ylabel("leaves"); axs[2].set_title("Refinement piles up at the peak")
    panel(axs[2], "c")
    save(fig, "fig9_tiling2d")


def fig_benchmark(raw, titles):
    benches = list(raw)
    fig, axs = plt.subplots(1, len(benches), figsize=(10.6, 3.8), sharey=True)
    fields = (("true_accept", C["ok"], "correct accept"), ("false_accept", C["bad"], "false accept"),
              ("reject", C["blue"], "reject"), ("unknown", C["grey"], "abstain"))
    ys = {k: len(ORDER) - 1 - i for i, k in enumerate(ORDER)}
    for ax, b in zip(axs, benches):
        n = len(raw[b]["trust"])
        for k in ORDER:
            if k not in raw[b]:
                ax.text(n * .01, ys[k], "not applicable", va="center", fontsize=7.5, color=C["grey"], style="italic")
                continue
            t = _counts(raw[b][k])
            left = 0
            for fld, col, lab in fields:
                ax.barh(ys[k], t[fld], left=left, color=col, height=.72, lw=0, label=lab)
                left += t[fld]
            ax.text(n * 1.01, ys[k], str(t["false_accept"]), va="center", fontsize=8, fontweight="bold",
                    color=C["bad"] if t["false_accept"] else C["ok"])
        ax.set_xlim(0, n * 1.09); ax.grid(False)
        ax.set_yticks([ys[k] for k in ORDER], [LABELS[k] for k in ORDER])
        ax.set_xlabel(f"instances (n = {n})"); ax.set_title(titles[b])
    h, l = axs[0].get_legend_handles_labels()
    uniq = dict(zip(l, h))
    fig.legend(uniq.values(), uniq.keys(), ncol=4, loc="upper center", bbox_to_anchor=(.5, 1.07))
    fig.supxlabel("number at the end of each bar: false accepts (accepted although untrustworthy)", fontsize=8,
                  color=C["mute"])
    save(fig, "fig5_benchmark")


def fig_decision_plane(raw, seconds):
    """Dot-and-whisker summary over all benchmarks: false-accept rate, completeness, run time."""
    fig, axs = plt.subplots(1, 3, figsize=(10.2, 3.6), sharey=True, gridspec_kw={"width_ratios": [1, 1, .8]})
    ys = {k: len(ORDER) - 1 - i for i, k in enumerate(ORDER)}
    tot = {}
    for k in ORDER:
        good = bad = ta = fa = 0
        for b in raw:
            if k in raw[b]:
                for r in raw[b][k]:
                    good += r["good"]; bad += not r["good"]
                    ta += r["good"] and r["out"] == "accept"
                    fa += (not r["good"]) and r["out"] == "accept"
        tot[k] = (fa, bad, ta, good)
    for ax, idx, title, tag in ((axs[0], 0, "false accepts (soundness)", "a"), (axs[1], 2, "correct accepts (completeness)", "b")):
        for k in ORDER:
            num, den = (tot[k][0], tot[k][1]) if idx == 0 else (tot[k][2], tot[k][3])
            p, (lo, hi) = num / den, wilson(num, den)
            col = KCOL[KIND[k]]
            ax.plot([lo * 100, hi * 100], [ys[k]] * 2, color=col, lw=2.2, alpha=.45, solid_capstyle="round")
            ax.plot(p * 100, ys[k], "o", color=col, ms=6.5, mec="white", mew=1, zorder=3)
            if p * 100 > 80:
                ax.text(lo * 100 - 2, ys[k], f"{num}/{den}", va="center", ha="right", fontsize=7, color=C["mute"])
            else:
                ax.text(hi * 100 + 2, ys[k], f"{num}/{den}", va="center", fontsize=7, color=C["mute"])
        ax.set_xlim(-2, 112); ax.set_xlabel("%  (dot: rate, bar: 95 % Wilson interval)")
        ax.set_title(title); ax.set_xticks([0, 25, 50, 75, 100]); panel(ax, tag)
    axs[0].set_yticks([ys[k] for k in ORDER], [LABELS[k] for k in ORDER])
    sec = [seconds[k] for k in ORDER]
    axs[2].barh([ys[k] for k in ORDER], sec, color=[KCOL[KIND[k]] for k in ORDER], height=.6, alpha=.8)
    axs[2].set_xscale("log"); axs[2].set_xlabel("total seconds, all instances (log)"); axs[2].set_title("run time")
    panel(axs[2], "c")
    for k, s in zip(ORDER, sec):
        axs[2].text(s * 1.15, ys[k], f"{s:.1f}", va="center", fontsize=7, color=C["mute"])
    axs[2].set_xlim(right=max(sec) * 6)
    for kind, col in KCOL.items():
        axs[1].plot([], [], "o", color=col, label=kind)
    axs[1].legend(loc="lower left", fontsize=7.5, title="method family", title_fontsize=7.5)
    fig.supxlabel("SymPy runs on the one-variable benchmark A only.", fontsize=7.5, color=C["mute"])
    save(fig, "fig11_decision_plane")


def fig_scaling(dims, series, budget):
    """series: list of (label, colour, marker, [per-dimension dicts with status/boxes/seconds])."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.6, 2.9))
    for lab, col, m, vals in series:
        ok = [(d, v["boxes"]) for d, v in zip(dims, vals) if v["status"] == "CERTIFIED"]
        cens = [(d, v["boxes"]) for d, v in zip(dims, vals) if v["status"] != "CERTIFIED"]
        a.semilogy(*zip(*ok), m + "-", color=col, ms=4.5, lw=1.4, label=lab)
        if cens:
            a.semilogy(*zip(*cens), m, color=col, ms=8, mfc="none", mew=1.5)
        b.semilogy(dims, [v["seconds"] for v in vals], m + "-", color=col, ms=4.5, lw=1.4)
    a.axhline(budget, color=C["mute"], ls="--", lw=1)
    a.text(dims[0], budget * .55, "budget (open marker: exhausted, UNKNOWN)", fontsize=7, color=C["mute"], va="top")
    a.set_ylim(top=budget * 3)
    a.set_xlabel("dimension n"); a.set_ylabel("boxes examined"); a.set_xticks(dims)
    a.set_title("Exponential in n, as stated"); a.legend(loc="lower right", fontsize=7.5); panel(a, "a")
    b.set_xlabel("dimension n"); b.set_ylabel("seconds"); b.set_xticks(dims)
    b.set_title("Wall-clock time"); panel(b, "b")
    save(fig, "fig12_scaling")


def fig_external(cov, margins, pairs, n_defined):
    """Benchmark D: margin-coverage profile and per-instance cost of the monotone variant."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.8, 3.1))
    style_ = {"nt1": ("numtrust, one box", C["grey"], "^"), "mpiv": ("mpmath.iv bisection", C["amber"], "D"),
              "ntf": ("numtrust, + mean-value", C["blue"], "s"), "ntm": ("numtrust, full (+ monotone)", C["violet"], "o")}
    xs = np.arange(len(margins))
    for k in ("nt1", "mpiv", "ntf", "ntm"):
        lab, col, m = style_[k]
        a.plot(xs, [100 * v / n_defined for v in cov[k]], m + "-", color=col, ms=5, lw=1.5, label=lab)
    a.set_xticks(xs, [f"{m:g}\u00d7" for m in margins]); a.set_ylim(0, 103)
    a.set_xlabel("tolerance \u03c3 as a multiple of the sampled deviation"); a.set_ylabel("% of instances with S and D certified")
    a.set_title(f"External expressions (n = {n_defined})"); a.legend(loc="lower right", fontsize=7.5); panel(a, "a")
    x, y = np.array(pairs).T
    lim = (max(1, min(x.min(), y.min()) * .8), max(x.max(), y.max()) * 1.3)
    b.loglog(lim, lim, color=C["mute"], lw=1, ls="--")
    b.scatter(x, y, s=16, color=C["violet"], alpha=.7, edgecolor="white", lw=.5)
    b.set_xlim(lim); b.set_ylim(lim)
    b.set_xlabel("boxes, mean-value only"); b.set_ylabel("boxes, + monotone")
    b.set_title("Boxes needed per instance"); b.text(.04, .92, f"{int((y < x).sum())} fewer, {int((y > x).sum())} more", transform=b.transAxes, fontsize=8, color=C["mute"])
    panel(b, "b")
    save(fig, "fig13_external")
