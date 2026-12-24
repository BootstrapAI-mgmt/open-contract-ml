#!/usr/bin/env python3
"""One table of pipes, four families of surrogate, two jobs.

    python compare_families.py            fit, ask, print; about a minute
    python compare_families.py --write    the same, and write the page to results.txt

The first job is to predict: how much pressure does this pipe lose? The second turns the model round:
which diameter loses no more than I can afford? Both are scored against the formula that wrote the
table, so the right answers are known. WALKTHROUGH.md reads the page line by line.

The families are S1, S3, S6a and S6b of examples/falsifier-benchmark, with the settings they have
there. Needs numpy, scipy and scikit-learn.

Settings and expectations were fixed before the first run. An expectation that turned out wrong stays
on the page as "refuted". After that run one column of part 3, "wrong size", became two, "too small"
and "too big"; no other number on the page changed.
"""

from __future__ import annotations

import argparse
import csv
import random
import sys
import warnings
from pathlib import Path

import numpy as np
import scipy
import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, Matern
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "data"))
from synthesize_sample import INPUTS, make_rows, pressure_loss_kpa  # noqa: E402

# The amplitude of S3 ends at its upper bound, 1,000; so smooth a function leaves it open.
warnings.filterwarnings("ignore", category=ConvergenceWarning)

SEED = 0
LEARN = 240                              # rows of the table to learn from; the other 60 are held out
MORE, MORE_SEED = 2400, 43               # ten times as many, written by the same formula
QUESTIONS, QUESTION_SEED = 100, 7
NEAR = 0.01                              # an answer is near if it is within 1 % of the right diameter
TIGHTER = 0.99                           # the second time, every limit is 1 % lower
FINEST = 0.001                           # mm: how closely a diameter is solved for
ONE_PIPE = {"flow": 20.0, "roughness": 0.05, "limit": 20.0}      # m3 per hour, mm, kPa

LOW = np.array([low for _, low, _, _ in INPUTS])
HIGH = np.array([high for _, _, high, _ in INPUTS])


def forest(leaf):
    return lambda: RandomForestRegressor(n_estimators=80, min_samples_leaf=leaf, random_state=SEED)


def boosted(rate, rounds, bins):
    return lambda: HistGradientBoostingRegressor(learning_rate=rate, max_iter=rounds, max_leaf_nodes=31, max_bins=bins,
                                                 early_stopping=False, random_state=SEED)


def quadratic():
    return make_pipeline(PolynomialFeatures(2), LinearRegression())


def gaussian_process():
    kernel = ConstantKernel(1.0, (1e-3, 1e3)) * Matern([0.3] * len(INPUTS), (1e-2, 1e2), nu=2.5)
    return GaussianProcessRegressor(kernel, normalize_y=True, random_state=SEED)


#: id, name, configurations. Five-fold cross-validation on the rows to learn from picks one.
FAMILIES = {
    "S1": ("quadratic", [quadratic]),
    "S3": ("Gaussian process", [gaussian_process]),
    "S6a": ("random forest", [forest(1), forest(3)]),
    "S6b": ("boosted trees", [boosted(0.1, 200, 64), boosted(0.05, 250, 64)]),
    "S6b, 255 bins": ("boosted trees", [boosted(0.1, 200, 255), boosted(0.05, 250, 255)]),
}
#: What is fitted: a family, and how many rows it learns from.
FITS = [("S1", LEARN), ("S3", LEARN), ("S6a", LEARN), ("S6b", LEARN),
        ("S6a", MORE), ("S6b", MORE), ("S6b, 255 bins", MORE)]


# ---------------------------------------------------------------------------- fitting
def fit(configurations, inputs, losses):
    """A function from (diameter, flow, roughness) to the loss. The logarithm of the loss is fitted, on
    inputs scaled to 0..1."""
    x, y = (inputs - LOW) / (HIGH - LOW), np.log(losses)
    errors = [0.0]
    if len(configurations) > 1:
        folds = list(KFold(5, shuffle=True, random_state=SEED).split(x))
        errors = [np.mean([np.sqrt(np.mean((make().fit(x[a], y[a]).predict(x[b]) - y[b]) ** 2)) for a, b in folds])
                  for make in configurations]
    model = configurations[int(np.argmin(errors))]().fit(x, y)

    def predict(diameter, flow, roughness):
        points = np.column_stack(np.broadcast_arrays(diameter, flow, roughness)).astype(float)
        return np.exp(model.predict((points - LOW) / (HIGH - LOW)))
    return predict


def formula(diameter, flow, roughness):
    return np.vectorize(pressure_loss_kpa)(diameter, flow, roughness)


# ---------------------------------------------------------------------------- the two jobs
def score(predict, inputs, losses):
    """The first job, on rows no model has seen."""
    predicted = predict(*inputs.T)
    logs = np.log(losses)
    error = np.abs(predicted / losses - 1.0)
    return {"r2": 1.0 - np.sum((np.log(predicted) - logs) ** 2) / np.sum((logs - logs.mean()) ** 2),
            "typical": 100.0 * np.median(error), "worst": 100.0 * error.max()}


def diameter_for(predict, flow, roughness, limit):
    """The second job: the diameter at which the predicted loss comes down to the limit. The range of the
    table is halved until FINEST is reached. nan where its two ends are not on either side of the limit."""
    low, high = np.full(len(limit), LOW[0]), np.full(len(limit), HIGH[0])
    crossed = (predict(low, flow, roughness) > limit) & (predict(high, flow, roughness) <= limit)
    while (high - low).max() > FINEST:
        middle = (low + high) / 2.0
        too_narrow = predict(middle, flow, roughness) > limit
        low, high = np.where(too_narrow, middle, low), np.where(too_narrow, high, middle)
    return np.where(crossed, high, np.nan)


def questions():
    """QUESTIONS times a flow, a roughness and a limit. The limit is the loss of a pipe well inside the table."""
    rng = random.Random(QUESTION_SEED)
    margin = 0.1 * (HIGH - LOW)
    drawn = np.array([[rng.uniform(a, b) for a, b in zip(LOW + margin, HIGH - margin)] for _ in range(QUESTIONS)])
    diameter, flow, roughness = drawn.T
    return flow, roughness, formula(diameter, flow, roughness)


def ask(predict, flow, roughness, limit):
    """How near the answers are, and what they do when every limit comes down a little: take the right step, give
    or take a factor of two, stay where they were, or go wrong."""
    right, right_after = (diameter_for(formula, flow, roughness, l) for l in (limit, TIGHTER * limit))
    answer, answer_after = (diameter_for(predict, flow, roughness, l) for l in (limit, TIGHTER * limit))
    distance = np.abs(answer - right)
    step = (answer_after - answer) / (right_after - right)          # 1 is the right step
    kinds = {"right": (step >= 0.5) & (step <= 2.0), "stays": np.abs(step) < 0.1,
             "too small": (step >= 0.1) & (step < 0.5), "too big": step > 2.0, "wrong way": step <= -0.1}
    return {"near": int(np.sum(distance <= NEAR * right)), "off": np.nanmedian(distance),
            "furthest": np.nanmax(distance), "unanswered": int(np.sum(np.isnan(step))),
            "smallest step": (right_after - right).min(), "largest step": (right_after - right).max(),
            **{kind: int(np.sum(cases)) for kind, cases in kinds.items()}}


def one_pipe(models):
    """One question in full: every answer and what it really loses, and the losses around the right answer."""
    flow, roughness, limit = (np.array([ONE_PIPE[key]]) for key in ("flow", "roughness", "limit"))
    right = float(diameter_for(formula, flow, roughness, limit)[0])
    answers = {}
    for key, predict in models.items():
        diameter = float(diameter_for(predict, flow, roughness, limit)[0])
        answers[key] = (diameter, float(formula(diameter, flow, roughness)[0]))
    around = round(right * 4.0) / 4.0 + 0.25 * np.arange(-4, 5)
    table = [around, formula(around, flow, roughness)]
    table += [models[key](around, flow, roughness) for key in (("S1", LEARN), ("S6b", LEARN))]
    return {"right": right, "answers": answers, "around": np.column_stack(table).tolist()}


@threadpool_limits.wrap(limits=1)
def measure():
    """Every number on the page. One thread: on tables this small, more take longer."""
    with open(HERE / "data" / "sample-dataset.csv", newline="", encoding="utf-8") as f:
        table = np.array(list(csv.reader(f))[1:], dtype=float)
    learn = {LEARN: table[:LEARN], MORE: np.array(make_rows(MORE, MORE_SEED))}
    held_out = table[LEARN:]
    asked = questions()
    models, results = {}, {}
    for key in FITS:
        family, rows = key
        models[key] = fit(FAMILIES[family][1], learn[rows][:, :-1], learn[rows][:, -1])
        results[key] = {**score(models[key], held_out[:, :-1], held_out[:, -1]), **ask(models[key], *asked)}
    return {"fits": results, "one pipe": one_pipe({key: models[key] for key in FITS if key[1] == LEARN})}


# ---------------------------------------------------------------------------- what was expected
def expectations(fits):
    """(sentence, held, what was found) for each. All were written down before the first run."""
    small = {family: fits[family, LEARN] for family in ("S1", "S3", "S6a", "S6b")}
    more, finer = fits["S6b", MORE], fits["S6b, 255 bins", MORE]

    def each(name, form="%d"):
        return ", ".join("%s %s" % (family, form % numbers[name]) for family, numbers in small.items())
    return [
        ("On 240 rows, every family has an R2 of at least 0.97.",
         min(f["r2"] for f in small.values()) >= 0.97, each("r2", "%.4f")),
        ("On 240 rows, S1 and S3 both find more near diameters than S6a and S6b.",
         min(small["S1"]["near"], small["S3"]["near"]) > max(small["S6a"]["near"], small["S6b"]["near"]), each("near")),
        ("S1 and S3 each take the right step at least 95 times.",
         min(small["S1"]["right"], small["S3"]["right"]) >= 95, each("right")),
        ("At least 60 of the answers of S6b stay where they were.",
         small["S6b"]["stays"] >= 60, "%d" % small["S6b"]["stays"]),
        ("S6a takes the right step more often than S6b and less often than S1.",
         small["S6b"]["right"] < small["S6a"]["right"] < small["S1"]["right"], each("right")),
        ("With ten times the rows, the typical error of S6b is less than twice that of S1 on 240 rows.",
         more["typical"] < 2.0 * small["S1"]["typical"],
         "S6b %.2f %%, S1 %.2f %%" % (more["typical"], small["S1"]["typical"])),
        ("With ten times the rows, at least 60 of the answers of S6b still stay where they were.",
         more["stays"] >= 60, "%d" % more["stays"]),
        ("With 255 bins, fewer answers stay than with 64.",
         finer["stays"] < more["stays"], "%d and %d" % (finer["stays"], more["stays"])),
        ("With 255 bins, S6b still takes the right step less often than S1 on 240 rows.",
         finer["right"] < small["S1"]["right"], "%d and %d" % (finer["right"], small["S1"]["right"])),
    ]


# ---------------------------------------------------------------------------- the page
def label(key):
    family, rows = key
    return "%-15s%-18s%5d" % (family, FAMILIES[family][0], rows)


def page(results):
    fits, pipe = results["fits"], results["one pipe"]
    steps = next(iter(fits.values()))
    lines = ["One table of pipes, four families, two jobs",
             "numpy %s, scipy %s, scikit-learn %s" % (np.__version__, scipy.__version__, sklearn.__version__),
             "", "1. The first job: the loss of a pipe, on 60 rows held out",
             "", "%-15s%-18s%5s%12s%12s%12s" % ("family", "", "rows", "R2", "typical", "worst")]
    lines += ["%s%12.4f%10.2f %%%10.1f %%" % (label(key), f["r2"], f["typical"], f["worst"]) for key, f in fits.items()]
    lines += ["", "2. The second job: the diameter that keeps a limit, %d questions" % QUESTIONS,
              "", "%-15s%-18s%5s%12s%12s%12s" % ("family", "", "rows", "near", "typical", "worst")]
    lines += ["%s%12d%9.2f mm%9.2f mm" % (label(key), f["near"], f["off"], f["furthest"]) for key, f in fits.items()]
    unanswered = sum(f["unanswered"] for f in fits.values())
    lines += ["", "questions without an answer inside the table's range: %d" % unanswered]
    kinds = ("right", "stays", "too small", "too big", "wrong way")
    lines += ["", "3. The same questions with every limit 1 %% lower: the right diameter grows by %.2f to %.2f mm" % (
                  steps["smallest step"], steps["largest step"]),
              "", "%-15s%-18s%5s" % ("family", "", "rows") + "%11s" * 5 % kinds]
    lines += [label(key) + "%11d" * 5 % tuple(f[kind] for kind in kinds) for key, f in fits.items()]
    lines += ["", "4. One pipe: %(flow).0f m3 per hour, roughness %(roughness).2f mm, limit %(limit).0f kPa" % ONE_PIPE,
              "", "%-15s%-18s%5s%12s%22s" % ("family", "", "rows", "diameter", "what it really loses"),
              "%-38s%9.2f mm%18.2f kPa" % ("the formula", pipe["right"], ONE_PIPE["limit"])]
    lines += ["%s%9.2f mm%18.2f kPa" % (label(key), *answer) for key, answer in pipe["answers"].items()]
    lines += ["", "%12s%12s%12s%12s" % ("diameter", "formula", "S1", "S6b")]
    lines += ["%9.2f mm%8.2f kPa%8.2f kPa%8.2f kPa" % tuple(row) for row in pipe["around"]]
    lines += ["", "5. Written down before the first run", ""]
    for sentence, held, found in expectations(fits):
        lines += ["%-9s%s" % ("held" if held else "refuted", sentence), "%-9sfound: %s" % ("", found)]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="write the page to results.txt as well")
    args = ap.parse_args()
    text = page(measure())
    if args.write:
        with open(HERE / "results.txt", "w", newline="\n", encoding="utf-8") as f:
            f.write(text)
    print(text, end="")


if __name__ == "__main__":
    main()
