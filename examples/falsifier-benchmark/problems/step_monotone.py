"""step-monotone: the function of step rises with both inputs, all of it in one jump. Do the
predictions only rise?"""

from problems.step import PROBLEM as STEP
from shared.monotone import MonotoneProblem

PROBLEM = MonotoneProblem(STEP, direction=(1, 1), cases=((200, 0.0), (200, 0.05)))
