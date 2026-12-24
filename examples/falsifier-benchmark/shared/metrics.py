"""What is measured of a fitted model: error, inverse, gradients, sweeps and extrapolation.

Every metric is scored against the problem's true function, never against the training values.
README.md defines each column of the tables.
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import brentq


def rmse(a, b):
    return float(np.sqrt(np.mean((np.asarray(a) - np.asarray(b)) ** 2)))


def point_at(base, j, t):
    """The point `base` with its coordinate j moved to t, as a one-row array."""
    p = base.copy()
    p[j] = t
    return p[None, :]


def bisection_metrics(model, slices):
    """One letter per slice: h hit, n no sign change (no bracket), w wrong root.

    The letters are kept in slice order because the slices do not all run along
    the same axis: the score of two settings can then be compared axis by axis.
    """
    outcomes = []
    tgrid = np.linspace(0.0, 1.0, 513)
    for (j, base, y_t, x_true) in slices:
        P = np.repeat(base[None, :], tgrid.size, 0)
        P[:, j] = tgrid
        g = model.predict(P) - y_t
        sgn = np.sign(g)
        sgn[sgn == 0] = 1.0
        ch = np.nonzero(sgn[:-1] * sgn[1:] < 0)[0]
        if len(ch) == 0:
            outcomes.append("n")
            continue
        mids = 0.5 * (tgrid[ch] + tgrid[ch + 1])
        k = int(ch[int(np.argmin(np.abs(mids - x_true)))])

        def gh(t, base=base, j=j, y_t=y_t):
            return float(model.predict(point_at(base, j, t))[0]) - y_t

        ga, gb = gh(tgrid[k]), gh(tgrid[k + 1])
        if ga == 0.0:
            xh = tgrid[k]
        elif gb == 0.0:
            xh = tgrid[k + 1]
        elif np.sign(ga) * np.sign(gb) < 0:
            try:
                xh = brentq(gh, tgrid[k], tgrid[k + 1], xtol=2e-4, maxiter=100)
            except Exception:
                outcomes.append("w")
                continue
        else:
            # Batch-vs-scalar float dust at a machine-precision crossing:
            # the 513-point batch predict saw a sign change in this bracket
            # but the scalar path does not (last-ulp BLAS differences). The
            # bracket midpoint is within half a grid cell (~1/1024) of the
            # batch-detected crossing; pass it to the same 2%-of-range test
            # as any other root estimate (a far-off bracket still fails).
            xh = 0.5 * (tgrid[k] + tgrid[k + 1])
        outcomes.append("h" if abs(xh - x_true) <= 0.02 else "w")
    return "".join(outcomes)


def gradient_metrics(model, gradient, pts, h=1e-3):
    """Mean cosine and mean relative error of central differences against the true gradient.
    Both are undefined (nan) for a problem that has no gradient."""
    if gradient is None:
        return float("nan"), float("nan")
    G_true = gradient(pts)
    n, d = pts.shape
    stack = []
    for j in range(d):
        e = np.zeros(d)
        e[j] = h
        stack.append(pts + e)
        stack.append(pts - e)
    Y = model.predict(np.vstack(stack))
    G = np.empty((n, d))
    for j in range(d):
        G[:, j] = (Y[2 * j * n:(2 * j + 1) * n] - Y[(2 * j + 1) * n:(2 * j + 2) * n]) / (2 * h)
    nt = np.linalg.norm(G_true, axis=1)
    nh = np.linalg.norm(G, axis=1)
    keep = nt > 1e-12
    dots = np.einsum("ij,ij->i", G, G_true)
    cos = np.where(nh > 1e-12, dots / np.maximum(nh * nt, 1e-300), 0.0)
    rel = np.linalg.norm(G - G_true, axis=1) / nt
    return float(np.mean(cos[keep])), float(np.mean(rel[keep]))


def roughness(model, sweeps, range_ref):
    """Mean |second difference| along 201-point axis sweeps, over the range, times 1e3."""
    acc = []
    t = np.linspace(0.0, 1.0, 201)
    for (j, base) in sweeps:
        P = np.repeat(base[None, :], t.size, 0)
        P[:, j] = t
        yv = model.predict(P)
        acc.append(np.abs(yv[2:] - 2 * yv[1:-1] + yv[:-2]))
    return float(np.mean(np.concatenate(acc)) / range_ref * 1e3)


#: The names of the probe's five numbers, in the order `probe_metrics` returns them.
PROBE = ("edge_axis", "edge_random", "curvature_near", "curvature_far", "far_from_mean")


def probe_metrics(model, rays, ytrain_mean, range_ref):
    """How a model leaves the hull, along rays from the center out to twice the half-width."""
    def _edge(ray_list):
        acc = []
        for P in ray_list:
            yv = model.predict(P)
            acc.append(np.abs(yv[1:] - yv[0]))
        return float(np.mean(np.concatenate(acc)) / range_ref)

    curv_n, curv_f, far = [], [], []
    for P in rays["ax"] + rays["diag"]:
        yv = model.predict(P)
        d2 = np.abs(yv[2:] - 2 * yv[1:-1] + yv[:-2])   # centers s=1.1..1.9
        curv_n.append(d2[:4])                          # s 1.1-1.4 (near band)
        curv_f.append(d2[5:])                          # s 1.6-1.9 (far band)
        far.append(abs(float(yv[-1]) - ytrain_mean))
    return (_edge(rays["ax"]), _edge(rays["diag"]),
            float(np.mean(np.concatenate(curv_n)) / range_ref * 1e3),
            float(np.mean(np.concatenate(curv_f)) / range_ref * 1e3),
            float(np.mean(far) / range_ref))
