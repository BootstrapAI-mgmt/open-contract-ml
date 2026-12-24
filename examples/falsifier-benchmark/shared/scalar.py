"""One scalar problem: a true function of d inputs, the settings it is run at, and the run itself.

A module in problems/ builds one `ScalarProblem`. The runner asks a problem for five things: its
`name`, its `settings`, the `short` ones among them, the values it calls `platform_sensitive`, and
`table(settings, note)`. A problem with another kind of output can answer the same five with
families and metrics of its own, and needs no change here: a comparison holds every number of a
family it does not know to 1 %, unless the problem calls that value `platform_sensitive`.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

from . import inputs
from .families import FAM_LABEL, cv_select_and_fit, family_registry
from .metrics import (PROBE, bisection_metrics, gradient_metrics, probe_metrics, rmse,
                      roughness)
from .streams import SEED


@dataclass(frozen=True)
class Setting:
    """One design at one size and noise level. `noise` is a share of the output range."""

    design: str                          # lhs | lattice | lat-aniso
    n: int
    noise: float = 0.0
    levels: tuple[int, ...] = ()         # lat-aniso only: the level count of every axis
    noise_to: float | None = None        # the noise at x0 = 1, where it grows from `noise` at x0 = 0
    draw: int = 0                        # which training draw: its design and its noise


#: The settings every d=2 problem is run at: a Latin hypercube at three sizes, without and with
#: noise, and a full grid at the nearest achievable size to each.
D2_SETTINGS = tuple(
    [Setting("lhs", n, noise) for noise in (0.0, 0.05) for n in (50, 200, 800)]
    + [Setting("lattice", inputs.lattice_size(n, 2)[1]) for n in (50, 200, 800)])

#: The part of them the short mode runs: the smallest size of each kind.
D2_SHORT = (Setting("lhs", 50), Setting("lhs", 50, 0.05), Setting("lattice", 49))


#: What is known about the error of the data itself.
DATA_ERROR = ("None: every value is computed from the formula in double precision. Where a setting's "
              "noise is not 0, normal noise with that share of the range as its standard deviation "
              "is added to the training values, never to the values a model is scored against.")


@dataclass(frozen=True)
class ScalarProblem:
    name: str
    formula: str
    d: int
    stream: int                          # its random streams, see shared/streams.py; never changes
    value: Callable                      # (n, d) inputs -> n outputs
    gradient: Callable | None            # (n, d) inputs -> (n, d); None where it is undefined
    settings: tuple[Setting, ...] = D2_SETTINGS
    short: tuple[Setting, ...] = D2_SHORT
    probe: Setting | None = None         # the setting the extrapolation probe is run at
    #: (design, N, noise, family, column) of values that moved by more than the tolerance between
    #: the two platforms the tables are held to. They have the outer limit of tables.py instead.
    platform_sensitive: tuple[tuple, ...] = ()

    def table(self, settings, note=lambda line: None):
        """Fit and score the nine families at each setting. Returns the table's fields and rows; a
        row is one family at one setting."""
        fx = inputs.build_fixture(self)
        return {
            "problem": self.name, "formula": self.formula, "d": self.d, "stream": self.stream,
            "data_error": DATA_ERROR, **inputs.SIZES, "range": fx["range"],
            "slice_axes": [s[0] for s in fx["slices"]], "families": FAM_LABEL,
            "settings": [self._described(st) for st in settings],
            "rows": self._rows(settings, fx, note),
        }

    def _described(self, st):
        levels = inputs.grid_levels(st, self.d)
        grid = {"levels": list(levels)} if levels else {}
        return {"design": st.design, "n": st.n, "noise": st.noise, **grid}

    def _rows(self, settings, fx, note):
        range_ref = fx["range"]
        rows = []
        for st in settings:
            X, y = inputs.training_data(self, st, range_ref)
            noisy = st.noise > 0
            for key, label, configs in family_registry(self.d, noisy):
                note("  %s %s N=%d noise=%g :: %s" % (self.name, st.design, st.n, st.noise, label))
                model, config, fold_std, sec = cv_select_and_fit(
                    key, configs, X, y, range_ref, self.d, noisy)
                t0 = time.perf_counter()
                y_hat = model.predict(fx["test"])
                sec += time.perf_counter() - t0
                slices = bisection_metrics(model, fx["slices"])
                gcos, grel = gradient_metrics(model, self.gradient, fx["gradient"])
                row = {
                    "design": st.design, "n": st.n, "noise": st.noise, "seed": SEED,
                    "family": key, "config": config,
                    "nrmse": rmse(y_hat, fx["y_test"]) / range_ref, "fold_std": fold_std,
                    "bis": slices.count("h"), "ns": slices.count("n"), "wr": slices.count("w"),
                    "slices": slices, "gcos": gcos, "grel": grel,
                    "xnrmse": rmse(model.predict(fx["shell"]), fx["y_shell"]) / range_ref,
                    "rough": roughness(model, fx["sweeps"], range_ref),
                    "sec": round(sec, 3),
                }
                if st == self.probe:
                    row.update(zip(PROBE, probe_metrics(model, fx["rays"], float(y.mean()),
                                                        range_ref)))
                rows.append(row)
        return rows
