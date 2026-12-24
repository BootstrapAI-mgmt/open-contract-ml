"""Directions: where the true function only rises, or only falls, with an input, does a prediction?

A problem on directions runs the function of another problem again, on Latin hypercubes and three
training draws at each setting. All eleven families get the same training data, and a configuration
is picked as in the main tables. Only S6m is also told the direction. Each prediction is then
followed along 40 fixed lines through the inputs, 20 along each, and what counts is how far it
travels against the direction of the true function. A row is one family at one setting and draw.
README.md defines the columns.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np

from . import inputs, streams
from .families import QUANTILE_FOREST, cv_select_and_fit, family_registry, monotone_trees
from .metrics import rmse
from .scalar import DATA_ERROR, ScalarProblem, Setting

DRAWS = 3
SWEEPS = {"n_sweeps": 40, "n_points": 201}


def families(d, noisy, direction):
    return [*family_registry(d, noisy), QUANTILE_FOREST, monotone_trees(direction)]


def wrong_way(model, direction, sweeps, range_ref):
    """How far a prediction travels against the direction of the true function, as shares of the
    range: the mean over the sweeps, and the worst one. 0 for one that keeps the direction."""
    along = np.linspace(0.0, 1.0, SWEEPS["n_points"])
    travel = []
    for axis, start in sweeps:
        line = np.repeat(start[None, :], along.size, 0)
        line[:, axis] = along
        steps = direction[axis] * np.diff(model.predict(line))
        travel.append(float(np.sum(np.maximum(0.0, -steps))) / range_ref)
    return float(np.mean(travel)), float(np.max(travel))


def least_slope(quadratic, direction, range_ref):
    """The smallest slope of a fitted quadratic over the whole cube, counted in the direction of the
    true function. A slope of a quadratic is linear in the inputs, so it is smallest at a corner,
    and a difference over any step gives it exactly. If it is not below 0, that proves the direction
    everywhere in the cube, not only along the sweeps."""
    d = len(direction)
    corners = np.array(list(itertools.product((0.0, 1.0), repeat=d)))
    slopes = [way * (quadratic.predict(corners + half) - quadratic.predict(corners - half))
              for way, half in zip(direction, 0.5 * np.eye(d))]
    return float(np.min(slopes)) / range_ref


@dataclass(frozen=True)
class MonotoneProblem:
    """The function of a problem, with the same five answers for the runner (see scalar.py)."""

    base: ScalarProblem
    direction: tuple[int, ...]           # of the true function with each input: 1 rises, -1 falls
    cases: tuple[tuple, ...]             # (N, noise); each is run on every training draw
    platform_sensitive: tuple[tuple, ...] = ()

    @property
    def name(self):
        return self.base.name + "-monotone"

    @property
    def settings(self):
        return tuple(Setting("lhs", n, noise, draw=draw) for n, noise in self.cases
                     for draw in range(DRAWS))

    @property
    def short(self):
        """The first draw at the smallest size, without noise and with it."""
        return tuple(s for s in self.settings if s.n == self.cases[0][0] and s.draw == 0)

    def table(self, settings, note=lambda line: None):
        base, range_ref = self.base, inputs.output_range(self.base)
        return {
            "problem": self.name, "function_of": base.name, "formula": base.formula, "d": base.d,
            "stream": base.stream, "direction": list(self.direction), "data_error": DATA_ERROR,
            "n_test": inputs.SIZES["n_test"], **SWEEPS, "range": range_ref,
            "families": {key: label for key, label, _ in families(base.d, False, self.direction)},
            "settings": [self._described(st) for st in settings],
            "rows": self._rows(settings, range_ref, note),
        }

    def _described(self, st):
        return {"design": st.design, "n": st.n, "noise": st.noise, "seed": streams.SEED + st.draw}

    def _rows(self, settings, range_ref, note):
        base = self.base
        X_test = streams.rng(base.stream, streams.TEST).uniform(
            0, 1, size=(inputs.SIZES["n_test"], base.d))
        sweeps = inputs.make_sweeps(base.d, streams.rng(base.stream, streams.LONG_SWEEPS),
                                    per_axis=SWEEPS["n_sweeps"] // base.d)
        rows = []
        for st in settings:
            X, y = inputs.training_data(base, st, range_ref)
            for key, label, configs in families(base.d, st.noise > 0, self.direction):
                note("  %s N=%d noise=%g draw=%d :: %s" % (self.name, st.n, st.noise, st.draw, label))
                model, config, _, sec = cv_select_and_fit(key, configs, X, y, range_ref, base.d,
                                                          st.noise > 0)
                mean, worst = wrong_way(model, self.direction, sweeps, range_ref)
                rows.append({
                    **self._described(st), "family": key, "config": config,
                    "nrmse": rmse(model.predict(X_test), base.value(X_test)) / range_ref,
                    "wrong_way": mean, "worst_sweep": worst,
                    "least_slope": least_slope(model, self.direction, range_ref) if key == "S1" else None,
                    "sec": round(sec, 3)})
        return rows
