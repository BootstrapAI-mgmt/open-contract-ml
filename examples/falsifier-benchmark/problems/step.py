"""step: a jump across the diagonal. Its gradient is zero almost everywhere, so it is not scored."""

from shared.scalar import ScalarProblem


def value(X):
    return (X[:, 0] + X[:, 1] > 1.0).astype(float)


PROBLEM = ScalarProblem(name="step", formula="1[x0 + x1 > 1]", d=2, stream=4, value=value,
                        gradient=None)
