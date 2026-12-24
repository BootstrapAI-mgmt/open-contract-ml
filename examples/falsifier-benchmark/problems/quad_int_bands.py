"""quad-int-bands: the error bands of three families on the function of quad-int."""

from problems.quad_int import PROBLEM as QUAD_INT
from shared.bands import BandProblem

PROBLEM = BandProblem(QUAD_INT)
