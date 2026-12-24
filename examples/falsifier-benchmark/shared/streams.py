"""The seed, and the random streams drawn from it.

Every random draw of an input is `default_rng([SEED, stream, use])`, with the number of points
appended where the draw depends on it. `stream` belongs to one problem and is written in its module;
`use` says what is drawn. The tables in results/ hold the numbers these streams gave, so neither
ever changes. The families' own randomness (bootstrap, initial weights, folds) starts from SEED.
"""

from __future__ import annotations

import numpy as np

SEED = 0

TEST, SHELL, GRADIENT, SLICES, SWEEPS, RAYS, DESIGN, NOISE, RANGE = range(1, 10)


def rng(stream, use, *n):
    return np.random.default_rng([SEED, stream, use, *n])
