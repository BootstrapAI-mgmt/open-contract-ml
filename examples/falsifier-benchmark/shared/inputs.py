"""What every family is given: the training designs, and the fixed points each metric is taken at.

Both depend on the problem and the setting only, never on the family, so all families of a setting
see the same design, the same training values, the same test points, slices, sweeps and rays.
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import brentq
from scipy.stats import qmc

from . import streams
from .metrics import point_at

#: Test points and shell points a problem is scored on, and 1-D slices the inverse is solved on.
SIZES = {"n_test": 2000, "n_shell": 400, "n_slices": 20}

#: Outputs drawn over the unit cube to measure a problem's range.
N_RANGE = 20000


# ----------------------------------------------------------------------------
# Training designs
# ----------------------------------------------------------------------------
def lattice_size(n_req, d):
    """Nearest achievable full-factorial size for a requested N.

    k = round(n_req ** (1/d)) levels per axis gives k**d points, and a grid is
    named by the N it actually has, not the N that was asked for. At d=2 the
    sizes 50, 200 and 800 become 49, 196 and 784. Returns (k, k**d).
    """
    k = int(round(n_req ** (1.0 / d)))
    return k, k ** d


def grid_levels(setting, d):
    """The level count of every axis of a grid; () for a Latin hypercube."""
    if setting.design == "lhs":
        return ()
    if setting.design == "lattice":
        levels = (int(round(setting.n ** (1.0 / d))),) * d
    elif setting.design == "lat-aniso":
        levels = setting.levels
    else:
        raise ValueError("unknown design %r" % (setting.design,))
    if len(levels) != d or int(np.prod(levels)) != setting.n:
        raise ValueError("levels %s do not give d=%d N=%d" % (levels, d, setting.n))
    return levels


def make_design(setting, d, stream):
    """The training inputs of one setting in the unit cube: a full grid, or a Latin hypercube."""
    levels = grid_levels(setting, d)
    if levels:
        axes = [np.linspace(0.0, 1.0, m) for m in levels]
        return np.stack(np.meshgrid(*axes, indexing="ij"), -1).reshape(-1, d)
    rng = streams.rng(stream, streams.DESIGN, setting.n, draw=setting.draw)
    return qmc.LatinHypercube(d=d, seed=rng).random(setting.n)


def noise_at(setting, X):
    """The standard deviation of a setting's noise at the inputs X, as a share of the range."""
    if setting.noise_to is None:
        return setting.noise
    return setting.noise + (setting.noise_to - setting.noise) * X[:, 0]


def training_data(problem, setting, range_ref):
    """(X, y): the design and its training values, with the setting's noise added to them."""
    X = make_design(setting, problem.d, problem.stream)
    y = problem.value(X)
    if setting.noise > 0:
        noise = streams.rng(problem.stream, streams.NOISE, setting.n, draw=setting.draw)
        y = y + noise_at(setting, X) * range_ref * noise.standard_normal(len(X))
    return X, y


# ----------------------------------------------------------------------------
# Fixed points per problem: shared across every family and setting for fairness
# ----------------------------------------------------------------------------
def make_slices(f, d, rng, M, range_ref):
    """Fixed random 1-D slices with a bracketed TRUE root. y_target = midpoint
    of the slice's endpoint values; x_true = first grid crossing refined by
    brentq (deterministic, unambiguous under multiple crossings)."""
    out, att = [], 0
    tgrid = np.linspace(0.0, 1.0, 513)
    while len(out) < M and att < 4000:
        att += 1
        j = int(rng.integers(0, d))
        base = rng.uniform(0.0, 1.0, d)
        a, b = base.copy(), base.copy()
        a[j], b[j] = 0.0, 1.0
        fa, fb = float(f(a[None, :])[0]), float(f(b[None, :])[0])
        if abs(fa - fb) < 0.05 * range_ref:
            continue
        y_t = 0.5 * (fa + fb)
        P = np.repeat(base[None, :], tgrid.size, 0)
        P[:, j] = tgrid
        g = f(P) - y_t
        sgn = np.sign(g)
        sgn[sgn == 0] = 1.0
        ch = np.nonzero(sgn[:-1] * sgn[1:] < 0)[0]
        if len(ch) == 0:
            continue
        k = int(ch[0])

        def gt(t, base=base, j=j, y_t=y_t):
            return float(f(point_at(base, j, t))[0]) - y_t

        try:
            x_true = brentq(gt, tgrid[k], tgrid[k + 1], xtol=1e-6, maxiter=200)
        except Exception:
            continue
        if not (0.01 <= x_true <= 0.99):
            continue
        out.append((j, base, y_t, float(x_true)))
    if len(out) < M:
        raise RuntimeError("slice construction failed")
    return out


def make_shell(d, rng, n_pts):
    pts = []
    while len(pts) < n_pts:
        cand = rng.uniform(-0.1, 1.1, size=(4 * n_pts, d))
        inside = np.all((cand >= 0.0) & (cand <= 1.0), axis=1)
        pts.extend(cand[~inside])
    return np.array(pts[:n_pts])


def make_sweeps(d, rng, per_axis=2):
    return [(j, rng.uniform(0.0, 1.0, d)) for j in range(d) for _ in range(per_axis)]


def _ray_points(c, u):
    s = np.arange(1.0, 2.0001, 0.1)
    with np.errstate(divide="ignore"):
        t_hi = np.where(u > 1e-12, (1.0 - c) / u, np.inf)
        t_lo = np.where(u < -1e-12, (0.0 - c) / u, np.inf)
    t_exit = float(min(t_hi.min(), t_lo.min()))
    b = c + t_exit * u
    return c[None, :] + s[:, None] * (b - c)[None, :]


def make_rays(d, rng, K=24):
    """Two ray sets from the domain center out to 2x the hull half-width:
    'ax' = the 2d axis-aligned rays (the clean hull-constancy probe: beyond
    the exit face only ONE coordinate keeps moving, so a partition model
    that has passed its last split threshold must go exactly constant);
    'diag' = K random directions (the generic-direction probe, where a
    partition model can keep crossing splits on the other coordinates)."""
    c = np.full(d, 0.5)
    ax = []
    for j in range(d):
        for sgn in (1.0, -1.0):
            u = np.zeros(d)
            u[j] = sgn
            ax.append(_ray_points(c, u))
    diag = []
    for _ in range(K):
        u = rng.normal(size=d)
        u /= np.linalg.norm(u)
        diag.append(_ray_points(c, u))
    return {"ax": ax, "diag": diag}


def output_range(problem):
    """The range of a problem's true function, which every error and every noise level is a share of."""
    rng = streams.rng(problem.stream, streams.RANGE)
    y = problem.value(rng.uniform(0, 1, size=(N_RANGE, problem.d)))
    return float(y.max() - y.min())


def build_fixture(problem):
    """Everything a problem is scored on, drawn once from its stream."""
    d, f, range_ref = problem.d, problem.value, output_range(problem)

    def draw(use):
        return streams.rng(problem.stream, use)

    fx = {
        "range": range_ref,
        "test": draw(streams.TEST).uniform(0, 1, size=(SIZES["n_test"], d)),
        "shell": make_shell(d, draw(streams.SHELL), SIZES["n_shell"]),
        "gradient": draw(streams.GRADIENT).uniform(0.05, 0.95, size=(100, d)),
        "slices": make_slices(f, d, draw(streams.SLICES), SIZES["n_slices"], range_ref),
        "sweeps": make_sweeps(d, draw(streams.SWEEPS)),
        "rays": make_rays(d, draw(streams.RAYS)),
    }
    fx["y_test"] = f(fx["test"])
    fx["y_shell"] = f(fx["shell"])
    return fx
