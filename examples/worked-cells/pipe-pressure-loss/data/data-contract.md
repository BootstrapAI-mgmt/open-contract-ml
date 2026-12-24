# Pressure loss in a pipe — data contract

> This is the exact specification of the dataset this example learns from.
> Fill `template.csv` so that every column below is present, **in this
> order**, with one row per pipe.
>
> `sample-dataset.csv` is *synthetic*. `synthesize_sample.py` computes it from
> two textbook formulas. No solver ran, nothing was measured and no scatter is
> added, so the table is exact up to the four decimals written.

## What this example predicts

Water flows through a straight pipe, and friction costs it pressure. The table
gives that loss over 100 m of pipe for one combination of inner diameter, flow
and wall roughness. [`WALKTHROUGH.md`](../WALKTHROUGH.md) uses it for two jobs:
to predict the loss of a pipe, and to find the diameter that keeps the loss
below a limit.

## Columns

| # | Column name | Role | Quantity | Units | Typical range |
|---|---|---|---|---|---|
| 1 | `diameter_mm` | input | Inner diameter of the pipe | mm | 60 – 120 |
| 2 | `flow_m3_per_h` | input | Volume of water per hour | m³/h | 10 – 30 |
| 3 | `roughness_mm` | input | Height of the wall's roughness, as an equivalent sand grain | mm | 0.01 – 0.25 |
| 4 | `pressure_loss_kpa` | **target** | Loss of pressure over 100 m | kPa | 0.5 – 220 |
| 5 | `notes` | *optional* | Free-form notes (run ID, pipe label) | text | — |

## Rules

1. **Three numbers in, one number out.** Columns 1–3 describe the pipe and its
   flow, column 4 is what is predicted. Column 5 is optional and is not read.
2. **One row per pipe,** for a steady flow that fills it.
3. **The inner diameter, not the nominal size.** The size a pipe is sold by is
   a name, and its inner diameter differs from it. The loss falls with about the
   fifth power of the diameter, so 1 % of diameter is about 5 % of loss.
4. **Straight pipe only.** Bends, valves and changes of height cost pressure
   too. They are not in this table.
5. **Turbulent flow only.** The friction formula holds for Reynolds numbers
   above about 4,000. The lowest in the sample is 31,479.
6. **No blanks** in columns 1–4, and numbers only.
7. **Spread the rows over the ranges.** The sample is a Latin hypercube of 300
   pipes: each column's range is cut into 300 equal parts and each part is used
   once. Vary all three inputs together, not one at a time.

## Where the numbers come from

| step | formula | source |
|---|---|---|
| mean speed | V = Q / (π D² / 4) | volume over area |
| Reynolds number | Re = ρ V D / μ | definition |
| friction factor | 1/√f = −1.8 log₁₀[ (ε / (3.7 D))^1.11 + 6.9 / Re ] | [Haaland1983] |
| pressure loss | Δp = f (L / D) ρ V² / 2 | Darcy and Weisbach, [White2015] |

D is the inner diameter, Q the flow and ε the roughness. L is 100 m. For water
at about 20 °C the density ρ is taken as 998 kg/m³ and the viscosity μ as
0.001 Pa·s. The friction factor f is Darcy's, which is four times Fanning's.

Two pipes to check by hand, both with a roughness of 0.045 mm. The second carries
more water than any pipe in the sample; the formulas hold there too.

| diameter | flow | Reynolds number | friction factor | loss |
|---|---|---|---|---|
| 63 mm | 18 m³/h | 100,849 | 0.02091 | 42.60 kPa |
| 102 mm | 36 m³/h | 124,578 | 0.01927 | 14.12 kPa |

---

*Citations of the form `[Key]` resolve to [`docs/REFERENCES.md`](../../../../docs/REFERENCES.md).*
