"""quad-int-monotone: the function of quad-int rises with both inputs. Do the predictions?

Its slope along x1 is 0 at the corner where both inputs are 0, so there a small error is enough to
turn a prediction the wrong way.
"""

from problems.quad_int import PROBLEM as QUAD_INT
from shared.monotone import MonotoneProblem

PROBLEM = MonotoneProblem(QUAD_INT, direction=(1, 1),
                          cases=((50, 0.0), (50, 0.05), (200, 0.0), (200, 0.05)))
