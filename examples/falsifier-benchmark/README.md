# Falsifier benchmark

Nine families of scalar surrogates, each fitted to the same small samples of six
analytic functions, and scored on what a surrogate is used for: its error, its
inverse, its gradients, its sweeps and what it does outside the data. The true
functions are known, so a claim about a family ("trees cannot be inverted by
bisection", "an exact interpolant follows the noise") can be contradicted by a
number. A full run takes about a quarter of an hour on two CPU threads, a short
one about 20 seconds per problem.

## Run it

```console
python falsifier_benchmark.py                    # every problem; writes results/
python falsifier_benchmark.py --problem kinked   # one problem, or several names
python falsifier_benchmark.py --short            # the smallest settings, compared with results/; writes nothing
python falsifier_benchmark.py --compare          # every setting, compared with results/; writes nothing
python falsifier_benchmark.py --check            # no run: do tables and pages agree?
```

It needs numpy, scipy and scikit-learn; `requirements.txt` pins the versions the
tables were made with. Every fit gets two threads (`--threads` changes that).
`--changed-from <git revision>` narrows any of these to the problems touched
since that revision, which is how CI uses the short mode. On Windows,
`Run-Falsifier.bat` runs the short mode.

## What is here

| path | what it is |
|---|---|
| `falsifier_benchmark.py` | the runner: chooses problems, runs them, writes or compares the tables |
| `problems/` | one module per problem: its function, its gradient, its random stream, its settings |
| `shared/` | what the problems share: families, designs, metrics, the table format, the page and its verdicts |
| `results/<problem>.json` | one table per problem, at full precision: one row per family and setting |
| `results/page.txt` | the readable page, written from the six tables; it holds no number they do not |
| `falsifier_results.txt` | the page of an earlier run on Linux, kept as the record of that run; some of its words have changed (see below) |

## What is measured

One row is one family at one *setting*: a training design, a size N and a noise
level. The page calls a setting a cell.

| column | meaning |
|---|---|
| `config` | the configuration five-fold cross-validation picked on the training data; at most three per family |
| `nrmse` | root-mean-square error against the true function at 2,000 random points, over the function's range |
| `fold_std` | standard deviation of the picked configuration's five fold errors |
| `bis`, `ns`, `wr` | of 20 fixed lines through the inputs: inverses solved to within 2 % of the axis, lines with no sign change to bracket, and wrong roots |
| `slices` | the same, line by line: `h` hit, `n` no sign change, `w` wrong root; `slice_axes` gives each line's axis |
| `gcos`, `grel` | cosine and relative error of central-difference gradients against the true gradient, mean over 100 points; null where the gradient is undefined |
| `xnrmse` | the error at 400 points between the unit cube and the cube 1.2 times as wide |
| `rough` | mean absolute second difference along 201-point sweeps, over the range, times 1,000 |
| `sec` | seconds for the fit, the cross-validation and the 2,000 predictions |
| `edge_axis`, `edge_random`, `curvature_near`, `curvature_far`, `far_from_mean` | one setting only: how a model leaves the data along rays from the center; the page explains each |

All scores are against the true function. Every family of a setting gets the same
design, the same training values and the same evaluation points. The data carry no
error of their own: the values are computed from the formula, and where a setting
has noise it is added to the training values only.

## The families

| id | family | configurations |
|---|---|---|
| S1 | quadratic polynomial by least squares | one |
| S2 | cubic splines with a penalty | additive with 10 knots, or pairwise products with 6 knots and a penalty of 1e-4 or 1e-2 |
| S3 | Gaussian process, Matern 5/2 with a length per input, and a noise term where there is noise | one: its own likelihood fits it, on 400 points at most |
| S4 | thin-plate radial basis functions, exact interpolation, also where there is noise | one |
| S5 | support vector regression with a radial kernel | C of 1, 10 or 100 |
| S6a | random forest, 80 trees | leaves of at least one or three points |
| S6b | gradient-boosted trees by histogram, 64 bins | rate 0.1 with 200 rounds, or 0.05 with 250 |
| S7 | neural network, two layers of 64, at most 150 iterations | weight penalty 1e-4 or 1e-2 |
| S8 | five nearest neighbors | equal or distance weights |

The 400 points of S3, the 80 trees, the bins and rounds of S6b and the 150
iterations of S7 keep a run short. They are this benchmark's choices, not limits
of the families. `shared/families.py` has every setting.

S1 is the classical baseline, and it can win: it represents two of the problems
exactly. S9 (symbolic regression) and S10 (a pretrained in-context model) are
named on the page and not run, and splines with adaptive knots (MARS) are left
out: the three pinned libraries have none of them. S1 to S10 are surrogate
families, not the architecture buckets B1 to B8 that a manifest's
`taxonomy_cell` names. R1 to R9 and P1 to P6, where the page uses them, are
numbered in section 2 of
[the problem-spec contract](../problem-spec/problem-spec-contract.md).

## The problems

| problem | function | settings |
|---|---|---|
| linear | 3 x0 - 2 x1 + 1 | Latin hypercubes of 50, 200 and 800 points, without noise and with 5 %, and full grids of 7x7, 14x14 and 28x28 |
| quad-int | x0^2 + 2 x1^2 + 1.5 x0 x1 + x0 - 0.5 | the same |
| sin-exp | sin(2 pi x0) exp(x1) | the same |
| kinked | \|x0 - 0.45\| + 0.5 \|x1 - 0.6\| | the same |
| step | 1 where x0 + x1 > 1, else 0 | the same |
| smooth5 | sin(2 pi x0) exp(x1) + 2 (x2 - 0.5)^2 + x3 x4 | five inputs, no noise: Latin hypercubes of 200, 720 and 800 points, grids of 3 and 4 levels per axis, and a 6x5x4x3x2 grid |

A grid is the nearest full factorial to 50, 200 or 800 points and is named by the
size it has: 49, 196 or 784. The two designs at matched sizes show what the
design changes and what the number of points changes.

## How closely a run repeats

On one machine, with the same versions and threads, a run repeats itself. Between
machines the last bits of a matrix product differ, and some families amplify
them. `--short` and `--compare` hold a fresh run to the tables like this:

- S1, S2, S4, S6b and S8: the same number to the three digits the page prints.
- S3, S5 and S6a: within 1 %, and within one line in a count of 20.
- `fold_std` of S3, S5, S6a and S8: within 50 %. Which lines are the hits of S3, S5
  and S6a: at most two of the 20 differ.
- An error below one part in 10^9 of the range is rounding and counts as zero. A
  slope is a difference over a step of 0.002, so for `grel` it is one part in 10^6.
- S7, whose optimizer can end in another minimum, and the values a problem's module
  lists as `platform_sensitive`: at most six times the table's number and at least a
  sixth of it, for `nrmse`, `grel`, `xnrmse`, `rough` and the five columns from
  `edge_axis` to `far_from_mean`. Their other columns are shown and not graded.
- A family that is not one of the nine, in a problem that brings its own: every number
  within 1 %, and everything else the same.

The limits rest on runs on Windows and on Linux, with four of the sets of routines that
OpenBLAS has for different processors; those for AVX-512 were not among them. The
short run stays inside with each of the four. A full run on another kind of processor
than the table's can have a few values of S3 outside: at 196 points or more its
likelihood search may stop at another place.

Compare with the versions in `requirements.txt`. scikit-learn 1.3.0, 1.6.1 and 1.8.0
gave the same numbers for S6b; 1.9.0 gives others on a Latin hypercube of 200
points or more. A comparison names each library whose version is not the table's.

`falsifier_results.txt` is the page of an earlier run, by the one-file version of
this benchmark, on Linux. It is kept as the record of that run, with its numbers
and the labels of its time. Five of its sentences said more than the numbers: one
each of V3, V7 and V8, and two of V5. They are corrected there and in
`shared/verdicts.py`. A note at the top of the page keeps the old words and says
what was wrong with each. No number changed.

`results/` holds the run made when the file was split, on Windows. A test compares
the two row by row: every value agrees as above, and `platform_sensitive` lists
those that need the wider limit.

A table is written by the runner, never by hand. Its last line is a digest of the
rest, so a single changed digit is refused.

## Add a problem

1. Write `problems/<name>.py` with a `PROBLEM`, on the pattern of `sin_exp.py`.
   Give it a `stream` no other problem has: its random draws come from there.
2. Run `python falsifier_benchmark.py --problem <name>`. It writes
   `results/<name>.json` and a page of its own, `results/<name>.txt`.

No existing file here changes. `results/page.txt` and its verdicts are over the
six problems above and stay so. A problem whose output is not one number brings
families and metrics of its own; `shared/scalar.py` says what the runner asks of
it, and a comparison holds its numbers to 1 %.
