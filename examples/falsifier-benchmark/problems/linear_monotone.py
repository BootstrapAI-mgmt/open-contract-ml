"""linear-monotone: the function of linear rises with x0 and falls with x1. Do the predictions?"""

from problems.linear import PROBLEM as LINEAR
from shared.monotone import MonotoneProblem

PROBLEM = MonotoneProblem(LINEAR, direction=(1, -1), cases=((50, 0.0), (50, 0.05), (200, 0.05)))
