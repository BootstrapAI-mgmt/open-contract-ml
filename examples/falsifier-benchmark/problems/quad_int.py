"""quad-int: a quadratic with an interaction term, which the quadratic family represents exactly."""

import numpy as np

from shared.scalar import ScalarProblem


def value(X):
    return X[:, 0] ** 2 + 2.0 * X[:, 1] ** 2 + 1.5 * X[:, 0] * X[:, 1] + X[:, 0] - 0.5


def gradient(X):
    G = np.zeros_like(X)
    G[:, 0] = 2.0 * X[:, 0] + 1.5 * X[:, 1] + 1.0
    G[:, 1] = 4.0 * X[:, 1] + 1.5 * X[:, 0]
    return G


# On the 7x7 grid S3 comes within a part in 10^5. How close depends on where its likelihood search
# stops, and that on the last bits.
PROBLEM = ScalarProblem(name="quad-int", formula="x0^2 + 2*x1^2 + 1.5*x0*x1 + x0 - 0.5", d=2,
                        stream=1, value=value, gradient=gradient,
                        platform_sensitive=(("lattice", 49, 0.0, "S3", "nrmse"),
                                            ("lattice", 49, 0.0, "S3", "grel"),
                                            ("lattice", 49, 0.0, "S3", "xnrmse")))
