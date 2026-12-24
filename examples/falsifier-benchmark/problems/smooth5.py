"""smooth5: the sin-exp function plus a quadratic and a bilinear term in three more inputs.

Its settings cross the training design with five inputs. The 720-point pair is the readable one:
the same size on a Latin hypercube and on a grid whose level count differs on every axis, the
6x5x4x3x2 full factorial of the thermal worked instance.
"""

import numpy as np

from shared.scalar import ScalarProblem, Setting

TWO_PI = 2.0 * np.pi


def value(X):
    return (np.sin(TWO_PI * X[:, 0]) * np.exp(X[:, 1])
            + 2.0 * (X[:, 2] - 0.5) ** 2 + X[:, 3] * X[:, 4])


def gradient(X):
    G = np.zeros_like(X)
    G[:, 0] = TWO_PI * np.cos(TWO_PI * X[:, 0]) * np.exp(X[:, 1])
    G[:, 1] = np.sin(TWO_PI * X[:, 0]) * np.exp(X[:, 1])
    G[:, 2] = 4.0 * (X[:, 2] - 0.5)
    G[:, 3] = X[:, 4]
    G[:, 4] = X[:, 3]
    return G


PROBLEM = ScalarProblem(
    name="smooth5", formula="sin(2*pi*x0)*exp(x1) + 2*(x2-0.5)^2 + x3*x4", d=5, stream=5,
    value=value, gradient=gradient,
    settings=(Setting("lhs", 200), Setting("lhs", 800),
              Setting("lattice", 243), Setting("lhs", 720), Setting("lattice", 1024),
              Setting("lat-aniso", 720, levels=(6, 5, 4, 3, 2))),
    short=(Setting("lhs", 200),),
    platform_sensitive=(("lhs", 200, 0.0, "S6a", "gcos"), ("lhs", 800, 0.0, "S6a", "gcos"),
                        ("lat-aniso", 720, 0.0, "S8", "rough")))
