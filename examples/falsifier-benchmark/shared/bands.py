"""Error bands: does the band that a family gives of itself hold what comes next, and how wide is it?

A problem on error bands runs the function of another problem again, on Latin hypercubes of 50 and
200 points and ten training draws at each setting. One draw is not enough: at one setting, the
shares of points inside the band differ by up to 0.24 between two draws. Each family gives its
central 90 % band at 2,000 new points of every draw. A new observation is made at each: the true
value, with noise like that of the training data. A row is one family at one setting and draw.
README.md defines the columns.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

from . import inputs, streams
from .families import QUANTILE_FOREST, family_registry
from .metrics import rmse
from .scalar import ScalarProblem, Setting
from .tables import FLOOR

LEVEL = 0.9                              # the share of new observations a band is meant to hold
DRAWS = 10
QUARTER = 0.25                           # of x0, at either end

#: The noise at x0 = 0 and at x0 = 1, as shares of the range: none, the same everywhere, and nine
#: times as loud at one end as at the other, with the same mean.
NOISE = ((0.0, 0.0), (0.05, 0.05), (0.01, 0.09))

SETTINGS = tuple(Setting("lhs", n, low, noise_to=high, draw=draw)
                 for n in (50, 200) for low, high in NOISE for draw in range(DRAWS))
SHORT = tuple(s for s in SETTINGS if s.n == 50 and s.draw < 3)

DATA_ERROR = ("The true values are computed from the formula in double precision. Normal noise is added "
              "to the training values and to the new observations alike: `noise` is its standard "
              "deviation at x0 = 0 and `noise_to` that at x0 = 1, as shares of the range, with a "
              "straight line between them.")


def families(d, noisy):
    """(id, label, factory) of the families that give a band of their own. None has a configuration
    to pick."""
    for key, label, configs in (*family_registry(d, noisy), QUANTILE_FOREST):
        if key in ("S1", "S3", "S6Q"):
            (_, make), = configs
            yield key, label, make


def new_observations(problem, setting, range_ref):
    """(X, y): new points, and one new observation at each. Every family of a draw gets the same."""
    rng = streams.rng(problem.stream, streams.TEST, draw=setting.draw)
    X = rng.uniform(0, 1, size=(inputs.SIZES["n_test"], problem.d))
    noise = inputs.noise_at(setting, X) * range_ref * rng.standard_normal(len(X))
    return X, problem.value(X) + noise


def band_metrics(low, high, X, y, range_ref):
    """What a band is worth. An observation that misses it by no more than rounding is inside."""
    miss = np.maximum(np.maximum(low - y, y - high), 0.0)
    inside = miss <= FLOOR * range_ref
    # The interval score [GneitingRaftery2007]: the width, and what a miss costs at this level.
    score = (high - low) + 2.0 / (1.0 - LEVEL) * miss
    return {"coverage": float(np.mean(inside)),
            "coverage_low_x0": float(np.mean(inside[X[:, 0] < QUARTER])),
            "coverage_high_x0": float(np.mean(inside[X[:, 0] > 1.0 - QUARTER])),
            "width": float(np.mean(high - low)) / range_ref, "score": float(np.mean(score)) / range_ref}


@dataclass(frozen=True)
class BandProblem:
    """The function of a problem, with the same five answers for the runner (see scalar.py)."""

    base: ScalarProblem
    settings: tuple[Setting, ...] = SETTINGS
    short: tuple[Setting, ...] = SHORT
    platform_sensitive: tuple[tuple, ...] = ()

    @property
    def name(self):
        return self.base.name + "-bands"

    def table(self, settings, note=lambda line: None):
        base, range_ref = self.base, inputs.output_range(self.base)
        return {
            "problem": self.name, "function_of": base.name, "formula": base.formula, "d": base.d,
            "stream": base.stream, "data_error": DATA_ERROR, "level": LEVEL,
            "n_test": inputs.SIZES["n_test"], "range": range_ref,
            "families": {key: label for key, label, _ in families(base.d, False)},
            "settings": [self._described(st) for st in settings],
            "rows": self._rows(settings, range_ref, note),
        }

    def _described(self, st):
        return {"design": st.design, "n": st.n, "noise": st.noise, "noise_to": st.noise_to,
                "seed": streams.SEED + st.draw}

    def _rows(self, settings, range_ref, note):
        rows = []
        for st in settings:
            note("  %s N=%d noise=%g to %g draw=%d" % (self.name, st.n, st.noise, st.noise_to, st.draw))
            X, y = inputs.training_data(self.base, st, range_ref)
            X_new, y_new = new_observations(self.base, st, range_ref)
            for key, _, make in families(self.base.d, st.noise > 0):
                t0 = time.perf_counter()
                model = make().fit(X, y)
                low, high = model.band(X_new, LEVEL)
                error = rmse(model.predict(X_new), self.base.value(X_new)) / range_ref
                rows.append({**self._described(st), "family": key, "nrmse": error,
                             **band_metrics(low, high, X_new, y_new, range_ref),
                             "sec": round(time.perf_counter() - t0, 3)})
        return rows
