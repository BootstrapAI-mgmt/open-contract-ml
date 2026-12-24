"""linear: a plane, which the quadratic family represents exactly."""

import numpy as np

from shared.scalar import ScalarProblem


def value(X):
    return 3.0 * X[:, 0] - 2.0 * X[:, 1] + 1.0


def gradient(X):
    G = np.zeros_like(X)
    G[:, 0], G[:, 1] = 3.0, -2.0
    return G


PROBLEM = ScalarProblem(name="linear", formula="3*x0 - 2*x1 + 1", d=2, stream=0,
                        value=value, gradient=gradient)
