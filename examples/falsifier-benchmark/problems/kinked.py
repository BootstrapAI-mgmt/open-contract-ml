"""kinked: continuous, with a crease along each axis. Its gradient exists almost everywhere."""

import numpy as np

from shared.scalar import ScalarProblem


def value(X):
    return np.abs(X[:, 0] - 0.45) + 0.5 * np.abs(X[:, 1] - 0.6)


def gradient(X):
    G = np.zeros_like(X)
    G[:, 0] = np.sign(X[:, 0] - 0.45)
    G[:, 1] = 0.5 * np.sign(X[:, 1] - 0.6)
    return G


PROBLEM = ScalarProblem(name="kinked", formula="|x0 - 0.45| + 0.5*|x1 - 0.6|", d=2, stream=3,
                        value=value, gradient=gradient)
