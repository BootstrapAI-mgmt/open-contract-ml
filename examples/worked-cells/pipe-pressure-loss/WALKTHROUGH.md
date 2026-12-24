# Pressure loss in a pipe — one table, two jobs

> Four kinds of surrogate model learn from the same table of pipes. Then each
> of them gets two jobs. The first is to predict: how much pressure does this
> pipe lose? The second turns the model round: which diameter keeps the loss
> below a limit? The usual score hardly tells the four apart. The second job
> does.
>
> **What ships here:** everything this page uses. That is the table and the
> script that writes it, the script that compares the models, and
> `results.txt`, the page it printed. You can run all of it in about a minute.

---

## 1. The question

A pump pushes water through a straight pipe. Friction in the pipe costs
pressure, and the pump has only so much to give. How wide must the pipe be?

What you have is a table of 300 pipes: the diameter, the flow, how rough the
wall is, and the pressure lost over 100 m. Imagine that every row had been a
slow simulation. You would not want to run many more. You would fit a
surrogate, a fast stand-in, and ask that.

The table is the wrong way round for your question. It goes from the diameter to
the loss. You know the loss you can afford and want the diameter. So you solve
the model backwards: try a diameter, look at the loss it predicts, go wider or
narrower, and halve the interval until the loss is just at the limit. That is
bisection [Kaw2012].

Nobody needs a surrogate for a straight pipe. Two textbook formulas give the
loss [White2015] [Haaland1983], and they wrote this table. That is what makes it
a good place to learn: the right diameter is known for every question, so every
answer can be marked.

---

## 2. Run it

```console
python compare_families.py
```

It needs numpy, scipy and scikit-learn. It fits four families of surrogate,
with the ids and the settings they have in the
[falsifier benchmark](../../falsifier-benchmark/README.md):

| id | family | what its answer looks like |
|---|---|---|
| S1 | quadratic polynomial | one smooth formula for the whole range |
| S3 | Gaussian process | one smooth surface drawn through the rows |
| S6a | random forest | 80 trees, each a staircase; the answer is their mean |
| S6b | gradient-boosted trees | 200 or 250 small staircases, added up |

All four learn from the first 240 rows and fit the logarithm of the loss. The
last 60 rows are held out to test them. S6a and S6b also get a second try, on
ten times as many rows, and S6b a third one with finer steps: 255 bins for each
input in place of 64.

The script states what was expected of all this before the first run, and what
would have proved it wrong. The last part of `results.txt` says what became of
it.

The numbers on this page were made with scikit-learn 1.8.0. Version 1.9.0 builds
other trees for S6b, so the lines of S6b come out with other numbers there. What
was expected before the first run still holds.

---

## 3. The first job: predict the loss

```text
family                            rows          R2     typical       worst
S1             quadratic           240      0.9997      1.33 %       4.5 %
S3             Gaussian process    240      1.0000      0.01 %       0.1 %
S6a            random forest       240      0.9896      7.97 %      22.6 %
S6b            boosted trees       240      0.9915      6.13 %      22.2 %
S6a            random forest      2400      0.9984      2.69 %      10.1 %
S6b            boosted trees      2400      0.9984      2.61 %      13.7 %
S6b, 255 bins  boosted trees      2400      0.9986      2.52 %       8.6 %
```

R2 is the share of the variation in the logarithm of the loss that a model
explains; 1 is perfect. "Typical" is the median error of the loss, and "worst"
is the largest of the 60.

On 240 rows the lowest R2 is 0.9896. Judged by that score alone, there is little
to choose between the four. The errors say more: S1 is typically 1.33 % off, S6b
6.13 %. But this is a difference of degree, and more rows make it smaller. With
ten times the rows S6b is typically 2.61 % off.

If all you want is the loss of a pipe you already have, you can stop here. Ask
how large an error you can live with, and take a model that stays below it.

---

## 4. The second job: find the diameter

Now 100 questions. Each gives a flow, a roughness and a limit, and each model is
solved for the diameter at which its predicted loss comes down to the limit.

```text
family                            rows        near     typical       worst
S1             quadratic           240         100     0.13 mm     0.84 mm
S3             Gaussian process    240         100     0.00 mm     0.01 mm
S6a            random forest       240          36     1.20 mm     6.24 mm
S6b            boosted trees       240          51     0.84 mm     4.36 mm
S6a            random forest      2400          82     0.41 mm     1.78 mm
S6b            boosted trees      2400          90     0.35 mm     1.79 mm
S6b, 255 bins  boosted trees      2400          89     0.33 mm     1.81 mm
```

"Near" counts the answers within 1 % of the right diameter. S1 and S3 are near
every time. On the same 240 rows S6a is near 36 times and S6b 51 times. With ten
times the rows it is 82 and 90.

Up to here the second job says little that the first did not. By their typical
errors, the families stand in the same order in both tables, on 240 rows and on
ten times as many.

---

## 5. Move the limit a little

Now every limit comes down by 1 %, and the same questions are asked again. The
right diameter grows by 0.13 to 0.23 mm. Nobody buys a pipe that closely. But an
optimiser works in steps like that, and so does everyone who asks what one more
kilopascal is worth: change one number a little and watch the other one move.

```text
family                            rows      right      stays  too small    too big  wrong way
S1             quadratic           240        100          0          0          0          0
S3             Gaussian process    240        100          0          0          0          0
S6a            random forest       240         27         51          8         14          0
S6b            boosted trees       240          0         88          0         12          0
S6a            random forest      2400         39         16         32         13          0
S6b            boosted trees      2400          0         90          0         10          0
S6b, 255 bins  boosted trees      2400         21         59          0         20          0
```

A step is "right" if it is between half and twice the step the formula takes. An
answer "stays" if it moves by less than a tenth of that step.

S1 and S3 take the right step 100 times in 100. S6b does not take it once: 88 of
its answers stay where they were, and the other 12 move more than twice as far as
they should.

More rows do not help S6b here. They took its typical error from 6.13 % to
2.61 %, and still 90 of its answers stay where they were. Its score got better,
and this did not. Nothing in section 3 warned of it.

---

## 6. One pipe, step by step

Take 20 m³ of water an hour, a roughness of 0.05 mm and a limit of 20 kPa.

```text
family                            rows    diameter  what it really loses
the formula                               76.42 mm             20.00 kPa
S1             quadratic           240    76.65 mm             19.71 kPa
S3             Gaussian process    240    76.42 mm             20.00 kPa
S6a            random forest       240    77.81 mm             18.29 kPa
S6b            boosted trees       240    76.74 mm             19.60 kPa
```

S6b's answer is a good one here, 0.3 mm from the right diameter. You would see
nothing wrong with it. Now look at the losses around it:

```text
    diameter     formula          S1         S6b
    75.50 mm   21.25 kPa   21.57 kPa   22.83 kPa
    75.75 mm   20.90 kPa   21.22 kPa   22.83 kPa
    76.00 mm   20.56 kPa   20.87 kPa   22.14 kPa
    76.25 mm   20.23 kPa   20.53 kPa   22.14 kPa
    76.50 mm   19.90 kPa   20.19 kPa   22.14 kPa
    76.75 mm   19.58 kPa   19.86 kPa   19.94 kPa
    77.00 mm   19.26 kPa   19.54 kPa   19.94 kPa
    77.25 mm   18.95 kPa   19.23 kPa   19.94 kPa
    77.50 mm   18.65 kPa   18.92 kPa   19.94 kPa
```

The formula falls with every quarter of a millimetre, and so does S1. S6b is a
staircase. It says 22.14 kPa three times, drops to 19.94 kPa and stays there. Set
any limit between those two and its answer is the same: 76.74 mm, the edge of the
step.

A tree cuts the range into boxes and gives each box one value [Hastie2009]. In
S6b the cuts along the diameter can lie only between its 64 bins, which are about
a millimetre wide here. More rows correct the height of the steps, but no step can
be narrower than a bin. More bins help: with 255 of them, on the larger table, 59
answers stay in place of 90, and 21 take the right step.

S6a is a staircase too, with smaller steps. Its 80 trees are cut in different
places, so their mean steps more often and by less. With ten times the rows it
takes the right step 39 times in 100.

---

## 7. Which family, then?

That depends on what the model is for, and the score does not ask.

| your job | what the numbers above say |
|---|---|
| the loss of a pipe you have | all four can do it; they differ in how far off they are, and more rows help |
| one diameter, once | S1 and S3 on 240 rows; the trees need more rows |
| how the diameter moves when the limit does | S1 and S3; more rows do not mend S6b |

So write down what the model is for before you compare scores. The
[problem spec](../../problem-spec/problem-spec-contract.md) asks for it in three
of its questions: will the model be solved backwards (`needs_inverse`), will
something follow its slopes (`needs_gradients`), will somebody read a trend off a
fine sweep (`needs_smooth_sweeps`)?

---

## 8. What this page does not show

- **That trees are bad models.** The loss in a pipe is smooth, and that suits S1
  and S3. On a function that jumps, S1 falls behind them: on the `step` problem of
  the falsifier benchmark, S6a and S6b have less than half its error at 800
  points.
- **That S3 is always this good.** The table has no scatter, and S3 as it is set
  here goes through every row. Results that scatter need another setting.
- **What other tables would give.** This is one table and one set of questions.
  Another seed gives other counts.
- **How to buy a pipe.** Pipes come in fixed sizes, and a designer adds a margin.
  The pipe stands in for a slower model here.

---

## Where to go next

- [`data/data-contract.md`](data/data-contract.md): the columns of the table, the
  formulas behind it and two pipes to check by hand.
- [The falsifier benchmark](../../falsifier-benchmark/README.md): more families on
  other functions, scored on their error, their inverse, their slopes and more.
- [The problem spec](../../problem-spec/problem-spec-contract.md): a form that
  says what a surrogate has to do before anyone picks one.

---

*Citations of the form `[Key]` resolve to [`docs/REFERENCES.md`](../../../docs/REFERENCES.md).*
