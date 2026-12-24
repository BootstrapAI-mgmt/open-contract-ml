# Falsifier benchmark

Nine families of scalar surrogates, each fitted to the same small samples of six
analytic functions, and scored on what a surrogate is used for: its error, its
inverse, its gradients, its sweeps and what it does outside the data. The true
functions are known, so a claim about a family ("trees cannot be inverted by
bisection", "an exact interpolant follows the noise") can be contradicted by a
number.

Two further sets of tables put one question each to the same functions: does the
[error band](#error-bands) that a family gives of itself hold what comes next,
and does a prediction go the [direction](#directions) that the true function goes?

A full run takes about 20 minutes on two CPU threads, a third of it for these two
sets. A short one takes about 20 seconds per problem, and about 5 for one on error
bands.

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
| `shared/` | what the problems share: families, designs, metrics, the table format, the pages and the verdicts |
| `results/<problem>.json` | one table per problem, at full precision: one row per family and setting |
| `results/page.txt` | the readable page of the six problems, written from their tables; it holds no number they do not |
| `results/bands.txt`, `results/monotone.txt` | the same for the tables on error bands and for those on directions |
| `falsifier_results.txt` | the page of an earlier run on Linux, kept as the record of that run; some of its words have changed (see below) |

## What is measured

This section is about the six problems. The sections on error bands and on
directions list the columns of their tables. One row is one family at one
*setting*: a training design, a size N and a noise level. The page calls a
setting a cell.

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

Here all scores are against the true function. Every family of a setting gets the same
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
| S6Q | quantile forest: S6a's forest with leaves of at least five points, whose band is made of the training outputs that share leaves with the query | one; in the tables on error bands and directions only |
| S6m | S6b with its trees held to a direction along every input | the two of S6b; in the tables on directions only |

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

## Error bands

Three families say themselves how far a new observation may lie from their
prediction: S1 with the classical prediction interval of a least-squares fit, S3
with its own predictive distribution, and S6Q with the 5 % and the 95 % quantile of
the training outputs that share leaves with the query [Meinshausen2006]. The others
have none of their own. A band that is calibrated on data held back can be put around
any family; that is not measured here.

`quad-int-bands`, `sin-exp-bands` and `kinked-bands` take the function of the problem
they are named after and ask each of the three for a band that should hold 90 % of
the new observations. They are run on Latin hypercubes of 50 and 200 points, without
noise, with 5 % everywhere, and with noise that grows along x0 from 1 % of the range
to 9 %. One training draw says little, so there are ten at every setting, and the
page prints the lowest and the highest beside the mean. A row is one family at one
setting and draw; `seed` is the draw, and draw 0 is that of the main tables.

| column | meaning |
|---|---|
| `coverage` | share of 2,000 new observations inside the band; one that misses it by less than one part in 10^9 of the range counts as inside |
| `coverage_low_x0`, `coverage_high_x0` | the same where x0 is below 1/4 and above 3/4: the quiet and the loud quarter where the noise grows. A band can hold 90 % of all and far fewer in one of them |
| `width` | mean width of the band, over the range |
| `score` | mean interval score [GneitingRaftery2007], over the range: the width, and 20 times the distance by which an observation misses the band. Lower is better |
| `nrmse` | error of the prediction itself, against the true function |

The new observations have noise like that of the training data. The level, the
settings, the draws and the leaves of five points had all been tried before this
run, and none was changed for it. What came out, as means over the ten draws:

- S3's band is narrower than S6Q's at all 18 settings, and its score is lower at all 18.
- S3's band holds 82.2 % to 100.0 % of the new observations, S6Q's 90.8 % to 99.0 % and
  S1's 88.9 % to 100.0 %. S3 holds the fewest on `kinked` at 50 points without noise,
  where the function has a crease and its prediction is smooth.
- Where the noise grows, S3's band holds 71.7 % to 75.5 % of the observations in the loud
  quarter and S1's 72.4 % to 88.7 %. Both take the noise to be the same everywhere. S6Q's
  holds 85.9 % to 91.7 % there.
- S6Q pays for that in width. Its band is 19.1 % to 43.3 % of the range wide where there is
  no noise at all, because it spans the training outputs of a leaf.
- S1's band has a lower score than S3's at 6 settings, the six of `quad-int`, which S1
  represents exactly. With noise at 200 points the two are 0.2 % apart. On `sin-exp`,
  which a quadratic cannot follow, it holds 92.0 % to 93.4 % and is 49.4 % to 55.6 % of
  the range wide.
- One draw can mislead: on `kinked` at 50 points without noise S3's band held 69.8 % of
  the observations in one draw and 93.3 % in another.

## Directions

`linear` rises with x0 and falls with x1. `quad-int` and `step` rise with both
inputs. Does a prediction? `linear-monotone`, `quad-int-monotone` and `step-monotone`
follow every family along 40 fixed lines, 20 along each input, at 201 points a line.
They are run on Latin hypercubes at nine settings: `linear` at 50 points without noise
and with 5 %, and at 200 with 5 %; `quad-int` at 50 and 200 points, both without noise
and with 5 %; `step` at 200 points without noise and with 5 %. Each has three training
draws. A row is one family at one setting and draw, as above.

Every family of a draw gets the same training data, and cross-validation picks its
configuration as in the main tables. S6m alone is also told the direction, 1 or -1 for
every input: with scikit-learn's `monotonic_cst` its trees make no prediction that goes
against it. In all else it is S6b.

| column | meaning |
|---|---|
| `wrong_way` | how far a prediction travels against the direction of the true function along a line, over the range; mean over the 40 lines. Ups and downs add up, so it can be more than 1 |
| `worst_sweep` | the same on the worst line |
| `least_slope` | S1 only: the smallest slope of the fitted quadratic, counted in the right direction, over the range. A slope of a quadratic is linear in the inputs, so the smallest is at a corner of the square; if it is not below 0, the prediction goes the right way everywhere, not only along the lines |
| `config`, `nrmse` | as in the main tables |

The settings had been tried before too, with the first of the three draws. What came
out, on two inputs and at most 200 points:

- S6m goes the right way on every line, at all nine settings and in all three draws.
- Every other family goes the wrong way somewhere, by more than rounding: S1 at 1 setting,
  S3 at 2, S4 and S7 at 6, S2 and S6Q at 8, and S5, S6a, S6b and S8 at all 9.
- S3 goes wrong at the two settings of `step` only, where the function jumps and a smooth
  prediction swings about the jump. Without noise it travels 0.47 to 2.26 ranges the wrong
  way along a line, mean of the lines, depending on the draw.
- S1 goes wrong in one fit of 27, by 0.03 % of the range on its worst line. Its slopes at the
  corners show the right direction over the whole square in 25 of the 27.
- Beside S6b, S6m has the same error to 0.3 % at the 4 settings of 50 points. At 200
  points it has the lower error on `linear`, by 9 %, and the higher error at the other 4,
  by 12 % to 47 %. Beside S1 it has the lower error at the 2 settings of `step` only.

## How closely a run repeats

On one machine, with the same versions and threads, a run repeats itself. Between
machines the last bits of a matrix product differ, and some families amplify
them. `--short` and `--compare` hold a fresh run to the tables like this:

- S1, S2, S4, S6b, S6m and S8: the same number to three digits.
- S3, S5, S6a and S6Q: within 1 %, and within one line in a count of 20.
- `fold_std` of S3, S5, S6a and S8: within 50 %. Which lines are the hits of S3, S5
  and S6a: at most two of the 20 differ.
- An error below one part in 10^9 of the range is rounding and counts as zero. A
  slope is a difference over a step of 0.002, so for `grel` it is one part in 10^6.
- S7, whose optimizer can end in another minimum, and the values a problem's module
  lists as `platform_sensitive`: at most six times the table's number and at least a
  sixth of it, for `nrmse`, `grel`, `xnrmse`, `rough`, `wrong_way`, `worst_sweep` and
  the five columns from `edge_axis` to `far_from_mean`. Their other columns are shown
  and not graded.
- A family that is not in the table above, in a problem that brings its own: every number
  within 1 %, and everything else the same.

The limits rest on runs of the six problems on Windows and on Linux, with four of the
sets of routines that OpenBLAS has for different processors; those for AVX-512 were not
among them. The short run stays inside with each of the four. A full run on another kind
of processor than the table's can have a few values of S3 outside: at 196 points or more
its likelihood search may stop at another place.

The tables on error bands and on directions were made on Windows with the versions in
`requirements.txt`. Another full run gave every number again to the last bit. The tests
keep the sums of its rows, so a table that is made anew on purpose needs its new sum
there. Three more full runs had no value outside the limits: one with the routines for an
older kind of processor (Nehalem) and two with older libraries, scikit-learn 1.3.0 and
1.6.1 among them. A fourth, on Linux with scikit-learn 1.9.0, had some, and every one of
them belongs to S6b or S6m.

Compare with the versions in `requirements.txt`. scikit-learn 1.3.0, 1.6.1 and 1.8.0
gave the same numbers for S6b and S6m; 1.9.0 gives others for both on a Latin
hypercube of 200 points or more. A comparison names each library whose version is not
the table's.

`falsifier_results.txt` is the page of an earlier run, by the one-file version of
this benchmark, on Linux. It is kept as the record of that run, with its numbers
and the labels of its time. Five of its sentences said more than the numbers: one
each of V3, V7 and V8, and two of V5. They are corrected there and in
`shared/verdicts.py`. A note at the top of the page keeps the old words and says
what was wrong with each. No number changed.

V10, V11 and V12 also compare with an earlier study. It was one of this
repository's worked examples until a simpler one took its place, so both pages
speak of "the study" now, and another note says so. The results they quote from
it stand as they were.

The tables of the six problems in `results/` hold the run made when the file was
split, on Windows. A test compares it with that page row by row: every value agrees
as above, and `platform_sensitive` lists those that need the wider limit.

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
