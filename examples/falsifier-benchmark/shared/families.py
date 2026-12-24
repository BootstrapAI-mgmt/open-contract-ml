"""The nine families of the six problems, two more for the tables on error bands and on directions,
their configurations, and how one configuration is picked.

Every family has the same interface (fit, predict) and at most three configurations. Five-fold
cross-validation on the training set alone picks one; S3 is the exception, whose hyperparameters
come from its own marginal likelihood. README.md lists the families and what each one is.
"""

from __future__ import annotations

import os
import time
import warnings

import numpy as np
from scipy.interpolate import RBFInterpolator
from scipy.stats import norm
from scipy.stats import t as student_t
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, Matern, WhiteKernel
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.model_selection import KFold
from sklearn.neighbors import KNeighborsRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import PolynomialFeatures, SplineTransformer, StandardScaler
from sklearn.svm import SVR

from .metrics import rmse
from .streams import SEED

warnings.filterwarnings("ignore", category=ConvergenceWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)

#: The threads a forest is grown on; the runner sets the variable before anything is imported.
THREADS = int(os.environ.get("OMP_NUM_THREADS", "2"))


class PolyLS:
    def fit(self, X, y):
        self.pf = PolynomialFeatures(2, include_bias=True)
        self.terms, self.y = self.pf.fit_transform(X), y
        self.lr = LinearRegression().fit(self.terms, y)
        return self

    def predict(self, X):
        return self.lr.predict(self.pf.transform(X))

    def band(self, X, level):
        """The classical prediction interval for one new observation: Student's t times the standard
        deviation of the residuals, wider where the point has more leverage on the fit."""
        n, k = self.terms.shape
        variance = np.sum((self.y - self.lr.predict(self.terms)) ** 2) / (n - k)
        terms, inverse = self.pf.transform(X), np.linalg.pinv(self.terms.T @ self.terms)
        leverage = np.einsum("ij,jk,ik->i", terms, inverse, terms)
        half = student_t.ppf(0.5 + 0.5 * level, n - k) * np.sqrt(variance * (1.0 + leverage))
        middle = self.lr.predict(terms)
        return middle - half, middle + half


class SplineRidge:
    """SplineTransformer + Ridge. tensor=True adds pairwise products of the
    per-feature B-spline bases (a 2-way tensor-product spline, still
    linear-in-parameters + penalized LS = the S2 estimation principle)."""

    def __init__(self, n_knots, tensor, alpha):
        self.n_knots, self.tensor, self.alpha = n_knots, tensor, alpha

    def _feats(self, B):
        if not self.tensor:
            return B
        n = B.shape[0]
        d, m = self.d, self.m
        blocks = [B]
        for i in range(d):
            for j in range(i + 1, d):
                Bi = B[:, i * m:(i + 1) * m]
                Bj = B[:, j * m:(j + 1) * m]
                blocks.append((Bi[:, :, None] * Bj[:, None, :]).reshape(n, m * m))
        return np.hstack(blocks)

    def fit(self, X, y):
        self.st = SplineTransformer(n_knots=self.n_knots, degree=3,
                                    include_bias=False, extrapolation="linear")
        B = self.st.fit_transform(X)
        self.d = X.shape[1]
        self.m = B.shape[1] // self.d
        self.ridge = Ridge(alpha=self.alpha).fit(self._feats(B), y)
        return self

    def predict(self, X):
        return self.ridge.predict(self._feats(self.st.transform(X)))


class GPModel:
    def __init__(self, d, noisy, kernel=None):
        if kernel is not None:                       # fixed-kernel fold refit
            self.gp = GaussianProcessRegressor(kernel=kernel, optimizer=None,
                                               normalize_y=True, alpha=1e-10)
        else:
            k = (ConstantKernel(1.0, (1e-3, 1e3))
                 * Matern(length_scale=[0.3] * d,
                          length_scale_bounds=(1e-2, 1e2), nu=2.5))
            if noisy:
                k = k + WhiteKernel(1e-2, (1e-8, 1e1))
            self.gp = GaussianProcessRegressor(kernel=k, n_restarts_optimizer=0,
                                               normalize_y=True, alpha=1e-10,
                                               random_state=SEED)

    def fit(self, X, y):
        self.gp.fit(X, y)
        return self

    def predict(self, X):
        return self.gp.predict(X)

    def band(self, X, level):
        """The middle of its own predictive distribution. Where the kernel has a noise term, that is
        the distribution of a new observation."""
        middle, sd = self.gp.predict(X, return_std=True)
        half = norm.ppf(0.5 + 0.5 * level) * sd
        return middle - half, middle + half

    @property
    def kernel_(self):
        return self.gp.kernel_


class RBFTPS:
    """S4: EXACT thin-plate interpolant (smoothing=0). Kept exact even under
    noise - that IS the bucket's estimation principle; the R9 cell needs it."""

    def fit(self, X, y):
        self.r = RBFInterpolator(X, y, kernel="thin_plate_spline", smoothing=0.0)
        return self

    def predict(self, X):
        return self.r(X)


class SVRModel:
    def __init__(self, C, eps):
        self.C, self.eps = C, eps

    def fit(self, X, y):
        self.sx = StandardScaler().fit(X)
        self.mu, self.sd = float(np.mean(y)), float(np.std(y)) or 1.0
        self.svr = SVR(kernel="rbf", C=self.C, epsilon=self.eps, gamma="scale")
        self.svr.fit(self.sx.transform(X), (y - self.mu) / self.sd)
        return self

    def predict(self, X):
        return self.svr.predict(self.sx.transform(X)) * self.sd + self.mu


class RFModel:
    def __init__(self, leaf):
        self.leaf = leaf

    def fit(self, X, y):
        self.rf = RandomForestRegressor(n_estimators=80, min_samples_leaf=self.leaf,
                                        random_state=SEED, n_jobs=THREADS).fit(X, y)
        # One thread sums the trees in one order, so a prediction repeats to the last bit.
        self.rf.set_params(n_jobs=1)
        return self

    def predict(self, X):
        return self.rf.predict(X)


class QuantileForest(RFModel):
    """S6Q: a quantile regression forest [Meinshausen2006]. It is grown as S6a is, and keeps the
    training outputs. At a query every tree shares a weight of one equally among the outputs in the
    query's leaf, and the quantiles are those of the outputs under the mean of these weights."""

    def fit(self, X, y):
        super().fit(X, y)
        order = np.argsort(y)
        self.outputs, self.leaves = np.asarray(y)[order], self.rf.apply(X)[order]
        return self

    def quantiles(self, X, levels):
        leaves = self.rf.apply(X)
        weight = np.zeros((len(X), len(self.outputs)))
        for tree in range(leaves.shape[1]):
            shares = leaves[:, tree, None] == self.leaves[None, :, tree]
            weight += shares / shares.sum(axis=1, keepdims=True)
        up_to = np.cumsum(weight / leaves.shape[1], axis=1)
        last = len(self.outputs) - 1
        return [self.outputs[np.minimum((up_to < q - 1e-12).sum(axis=1), last)] for q in levels]

    def band(self, X, level):
        return self.quantiles(X, (0.5 - 0.5 * level, 0.5 + 0.5 * level))


class HGBModel:
    """S6b, and S6m where a direction is given: 1 for an input the prediction may only rise with, -1
    for one it may only fall with. scikit-learn then grows no tree that goes the other way."""

    def __init__(self, lr, iters, leaves, direction=None):
        self.lr, self.iters, self.leaves, self.direction = lr, iters, leaves, direction

    def fit(self, X, y):
        self.m = HistGradientBoostingRegressor(
            learning_rate=self.lr, max_iter=self.iters, max_leaf_nodes=self.leaves,
            max_bins=64, monotonic_cst=self.direction, random_state=SEED,
            early_stopping=False).fit(X, y)
        return self

    def predict(self, X):
        return self.m.predict(X)


class MLPModel:
    def __init__(self, alpha):
        self.alpha = alpha

    def fit(self, X, y):
        self.sx = StandardScaler().fit(X)
        self.mu, self.sd = float(np.mean(y)), float(np.std(y)) or 1.0
        self.mlp = MLPRegressor(hidden_layer_sizes=(64, 64), solver="lbfgs",
                                alpha=self.alpha, max_iter=150, tol=1e-6,
                                random_state=SEED)
        self.mlp.fit(self.sx.transform(X), (y - self.mu) / self.sd)
        return self

    def predict(self, X):
        return self.mlp.predict(self.sx.transform(X)) * self.sd + self.mu


class KNNModel:
    def __init__(self, w):
        self.w = w

    def fit(self, X, y):
        self.m = KNeighborsRegressor(n_neighbors=5, weights=self.w).fit(X, y)
        return self

    def predict(self, X):
        return self.m.predict(X)


def family_registry(d, noisy):
    """(key, label, [(config_label, factory)]) - <=3 configs per family."""
    return [
        ("S1", "S1 poly2", [("deg2", lambda: PolyLS())]),
        ("S2", "S2 spline", [("add-k10", lambda: SplineRidge(10, False, 1e-4)),
                             ("ten-k6", lambda: SplineRidge(6, True, 1e-4)),
                             ("ten-k6-st", lambda: SplineRidge(6, True, 1e-2))]),
        ("S3", "S3 GP-Mat52", [("mle+nug" if noisy else "mle",
                                lambda: GPModel(d, noisy))]),
        ("S4", "S4 RBF-TPS", [("tps-exact", lambda: RBFTPS())]),
        ("S5", "S5 SVR-RBF", [("C1", lambda: SVRModel(1.0, 0.05)),
                              ("C10", lambda: SVRModel(10.0, 0.05)),
                              ("C100", lambda: SVRModel(100.0, 0.01))]),
        ("S6a", "S6a RF", [("leaf1", lambda: RFModel(1)),
                           ("leaf3", lambda: RFModel(3))]),
        ("S6b", "S6b HGB", [("lr.1", lambda: HGBModel(0.1, 200, 31)),
                            ("lr.05", lambda: HGBModel(0.05, 250, 31))]),
        ("S7", "S7 MLP-2x64", [("a1e-4", lambda: MLPModel(1e-4)),
                               ("a1e-2", lambda: MLPModel(1e-2))]),
        ("S8", "S8 kNN-5", [("unif", lambda: KNNModel("uniform")),
                            ("dist", lambda: KNNModel("distance"))]),
    ]


FAM_LABEL = {k: lbl for k, lbl, _ in family_registry(2, False)}

#: Two more, in the tables on error bands and on directions alone.
QUANTILE_FOREST = ("S6Q", "S6Q quantile RF", [("leaf5", lambda: QuantileForest(5))])


def monotone_trees(direction):
    """S6b's two configurations, held to a direction along every input."""
    direction = list(direction)
    return ("S6m", "S6m monotone HGB", [("lr.1", lambda: HGBModel(0.1, 200, 31, direction)),
                                        ("lr.05", lambda: HGBModel(0.05, 250, 31, direction))])


def cv_select_and_fit(fam_key, configs, X, y, range_ref, d, noisy):
    """<=3 configs, 5-fold CV pick on TRAIN only. Returns (model, cfg_label,
    fold_nrmse_std_of_chosen, sec). S3 special case: hyperparams by MLE (the
    family's native selection); fold-std at the fixed MLE kernel."""
    t0 = time.perf_counter()
    kf = KFold(5, shuffle=True, random_state=SEED)
    folds = list(kf.split(X))
    if fam_key == "S3":
        # Declared budget remediation (GP at N=800 is the budget risk;
        # subsample or declare): N>400 trains on a seeded
        # 400-point subsample of the SAME design.
        if len(X) > 400:
            idx = np.random.default_rng([SEED, 42, len(X)]).choice(
                len(X), 400, replace=False)
            Xg, yg = X[idx], y[idx]
            sub = "-sub400"
        else:
            Xg, yg, sub = X, y, ""
        folds_g = list(KFold(5, shuffle=True, random_state=SEED).split(Xg))
        model = configs[0][1]().fit(Xg, yg)
        cfg_label = configs[0][0] + sub
        fold_nrmse = []
        for tr, va in folds_g:
            m = GPModel(d, noisy, kernel=model.kernel_).fit(Xg[tr], yg[tr])
            fold_nrmse.append(rmse(m.predict(Xg[va]), yg[va]) / range_ref)
    else:
        best = None
        for label, fac in configs:
            fn = []
            for tr, va in folds:
                m = fac().fit(X[tr], y[tr])
                fn.append(rmse(m.predict(X[va]), y[va]) / range_ref)
            score = float(np.mean(fn))
            if best is None or score < best[0]:
                best = (score, label, fac, fn)
        _, cfg_label, fac, fold_nrmse = best
        model = fac().fit(X, y)
    return model, cfg_label, float(np.std(fold_nrmse)), time.perf_counter() - t0
