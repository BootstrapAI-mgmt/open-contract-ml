"""sin-exp: smooth and nonlinear, one full period along x0. The extrapolation probe runs here."""

import numpy as np

from shared.scalar import ScalarProblem, Setting

TWO_PI = 2.0 * np.pi


def value(X):
    return np.sin(TWO_PI * X[:, 0]) * np.exp(X[:, 1])


def gradient(X):
    G = np.zeros_like(X)
    G[:, 0] = TWO_PI * np.cos(TWO_PI * X[:, 0]) * np.exp(X[:, 1])
    G[:, 1] = np.sin(TWO_PI * X[:, 0]) * np.exp(X[:, 1])
    return G


PROBLEM = ScalarProblem(name="sin-exp", formula="sin(2*pi*x0) * exp(x1)", d=2, stream=2,
                        value=value, gradient=gradient, probe=Setting("lhs", 200))
