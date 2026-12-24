# Drag and lift of a glider — data contract

> This is the exact specification of the dataset a trainer for this example
> expects. Fill `template.csv` so that every column below is present, **in this
> order**, with one row per run. The trainer itself is not part of this
> repository.
>
> `sample-dataset.csv` is *synthetic*. `synthesize_sample.py` computes it from
> the textbook formulas below. No flow was computed, no wind tunnel ran and no
> scatter is added. The glider is invented. The sample lets you try a workflow
> once before you supply your own runs; how well a model fits it says nothing
> about how well it will fit yours.

## What this example predicts

A small single-seat glider is built from exchangeable parts: the section of its
wing, the tip, the flap, the tail and the landing gear. For one set of parts, at
one speed and one angle of attack, the model predicts the drag coefficient `CD`
and the lift coefficient `CL`. It answers questions like these: does the longer
wing pay for its own friction? What does a wheel left hanging out cost?

## Option codes in the table, physical attributes behind them

This is what sets the example apart from the other tables of numbers here.

- **The table holds option codes.** The five part columns are filled with short
  names from a catalog, such as `TIP-18` for the long wing. You record what you
  built, and nothing twice.
- **The model learns from physical attributes.** Each code stands for a few
  numbers in [`parts-catalog.md`](parts-catalog.md). `TIP-18` stands for a span
  of 18 m, an area of 11.8 m² and a span efficiency of 0.95. The five codes
  become 11 numbers, and with the speed and the angle of attack the model has 13
  inputs. All of them are numbers, so no code has to be turned into zeros and
  ones.
- **When you predict, either one will do.** Give a slot its code, or give it its
  attributes. The two mean the same glider and get the same answer. Attributes
  can also describe a part that is in no catalog, such as a wing of 16.5 m. The
  model can answer for it as long as each number lies inside the range of the
  runs.

## Columns

| # | Column name | Role | Quantity | Units | Options or typical range |
|---|---|---|---|---|---|
| 1 | `wing_section` | input, a pick | Section of the wing: how thick, how cambered | code | `SEC-13` · `SEC-15` · `SEC-17` |
| 2 | `wing_tip` | input, a pick | Outer wing: how long, how it ends | code | `TIP-15` · `TIP-15W` · `TIP-18` |
| 3 | `flap` | input, a pick | Flap along the trailing edge, at a fixed angle | code | `FLAP-UP` · `FLAP-DOWN` · `NONE` |
| 4 | `tail` | input, a pick | Arrangement of the tail | code | `TAIL-CROSS` · `TAIL-T` · `TAIL-V` |
| 5 | `landing_gear` | input, a pick | What hangs out below the body | code | `GEAR-WHEEL` · `GEAR-LEGS` · `NONE` |
| 6 | `speed_ms` | input | Airspeed | m/s | 20 – 50 |
| 7 | `angle_of_attack_deg` | input | Angle between the wing's chord and the air | ° | −2 – +5 |
| 8 | `CD` | **target** | Drag coefficient | 1 | 0.01 – 0.05 |
| 9 | `CL` | **target** | Lift coefficient | 1 | −0.3 – 1.6 |
| 10 | `notes` | *optional* | Free-form notes (run ID, comments) | text | — |

## Rules

1. **Five picks and two numbers in, two numbers out.** Columns 1–5 say what was
   built, columns 6–7 how it was flown, columns 8–9 what came out. Column 10 is
   optional and is not read.
2. **One row per run:** one set of parts at one speed and one angle of attack.
3. **Codes are spelled as in the catalog.** Any other code is an error.
4. **`NONE` is a choice too.** A glider without a flap, or with its wheel drawn
   in, is a build like any other. `NONE` is allowed for `flap` and
   `landing_gear` only, and all its attributes are zero.
5. **No blanks** in columns 1–9.
6. **One reference area for every row.** `CD` and `CL` are on 10.5 m², whichever
   wing is fitted. Two gliders can then be compared by their coefficients alone.
   Divided by its own, larger area, the longer wing would hide some of the lift
   and the drag it brings.
7. **Stay below the stall.** Where the flow leaves the wing, lift and drag
   change their course. Runs beyond that point belong in another table.
8. **At least 80 rows,** and every option at many speeds and angles. The sample
   has 240 rows, and each option is in 80 of them.

## Sign conventions

- **`angle_of_attack_deg`** is positive with the nose up.
- **`CD`** is positive backwards, against the flight. **`CL`** is positive
  upwards.
- **`flap_angle_deg`**, behind the flap codes, is positive with the trailing edge
  down, which adds lift.
- **`section_zero_lift_deg`**, behind the section codes, is the angle at which
  the section gives no lift. It is negative for a cambered section.

## Where the sample's numbers come from

| what | formula | source |
|---|---|---|
| friction of a part | C_f = 0.455 / (log₁₀ Re)^2.58, with Re = V c / ν | [Raymer2018] |
| thickness of wing and tail | 1 + 2 (t/c) + 60 (t/c)⁴ | [Hoerner1965] |
| thickness of the body | 1 + 1.5 / F^1.5 + 7 / F³, with F = length / diameter | [Hoerner1965] |
| drag of all parts | the sum of friction × thickness × interference × wetted area, plus the landing gear, over the reference area | [Raymer2018] |
| slope of the lift | a = 2π / (1 + 2/A) per radian, with A = span² / area | [Anderson2017] |
| effect of the flap | each degree moves the angle of no lift by 1 − (θ − sin θ) / π degrees, with cos θ = 2E − 1 and E the flap's share of the chord | [Olson2015] |
| drag that comes with lift | C_L² / (π e A) on the wing's own area, with e the span efficiency | [Anderson2017] |

The interference factor is 1 for the wing and the body and 1.04 for the tail.
The body is 6.6 m long and 0.62 m across and has 8.5 m² of skin. It hides
0.55 m² of the wing. Air touches wing and tail on both sides, so their wetted
area is twice what is left to see. The tail's section is 12 % thick. The chord c
of the wing is its area over its span. The air's kinematic viscosity ν is
1.46 × 10⁻⁵ m²/s.

**What is left out:** laminar flow, the drag of the flap itself, the lift and the
trim of the tail, and the stall. Friction is taken as turbulent from the nose on.
A good glider keeps part of its skin laminar and has less drag. The invented one,
flown steadily at a mass of 350 kg with its wheel in and no flap, glides 31 to
32 m for each metre of height on the 15 m wings, and 34 to 35 m on the 18 m wing.
That is at the best speed inside the ranges of the table.

## Companion example

[`drag-from-shape`](../../drag-from-shape/WALKTHROUGH.md) predicts the same two
coefficients from an outline instead of a table: a richer input, the same kind of
output.

---

*Citations of the form `[Key]` resolve to [`docs/REFERENCES.md`](../../../../docs/REFERENCES.md).*
