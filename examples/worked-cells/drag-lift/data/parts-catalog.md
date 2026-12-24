# Drag and lift of a glider — parts catalog

> The table of runs names each part by an option code. This file says which
> physical attributes stand behind each code. A model learns from the
> attributes; the codes are names for people.
>
> The parts are invented. In a real project somebody measures each part once,
> from its drawing or in a wind tunnel, and every later study uses the same
> entry.

## The five slots and their attributes

| Slot | Attributes behind its codes | Units | What they are |
|---|---|---|---|
| `wing_section` | `section_thickness_ratio`, `section_zero_lift_deg` | 1, ° | thickness over chord; angle at which the section gives no lift |
| `wing_tip` | `wing_span_m`, `wing_area_m2`, `span_efficiency` | m, m², 1 | of the whole wing with this tip; how close its lift comes to the ideal spread |
| `flap` | `flap_chord_share`, `flap_angle_deg` | 1, ° | the flap's share of the chord; its angle, trailing edge down is positive |
| `tail` | `tail_area_m2`, `tail_chord_m` | m², m | all tail surfaces together; their mean chord |
| `landing_gear` | `gear_frontal_area_m2`, `gear_drag_coefficient` | m², 1 | what hangs out below the body, seen from the front; its drag coefficient on that area |

That makes 11 attributes. With `speed_ms` and `angle_of_attack_deg`, which have no
code, a model has 13 inputs.

## Code by code

### wing_section

| Option | `section_thickness_ratio` | `section_zero_lift_deg` |
|---|---|---|
| `SEC-13` thin | 0.13 | −2.0 |
| `SEC-15` medium | 0.15 | −3.0 |
| `SEC-17` thick | 0.17 | −4.0 |

### wing_tip

| Option | `wing_span_m` | `wing_area_m2` | `span_efficiency` |
|---|---|---|---|
| `TIP-15` plain, 15 m | 15.0 | 10.5 | 0.95 |
| `TIP-15W` with a winglet, 15 m | 15.0 | 10.6 | 0.99 |
| `TIP-18` long, 18 m | 18.0 | 11.8 | 0.95 |

### flap

| Option | `flap_chord_share` | `flap_angle_deg` |
|---|---|---|
| `NONE` | 0 | 0 |
| `FLAP-UP` raised, for flying fast | 0.15 | −5.0 |
| `FLAP-DOWN` lowered, for flying slowly | 0.22 | +8.0 |

### tail

| Option | `tail_area_m2` | `tail_chord_m` |
|---|---|---|
| `TAIL-CROSS` | 2.1 | 0.60 |
| `TAIL-T` | 1.9 | 0.55 |
| `TAIL-V` | 1.6 | 0.65 |

### landing_gear

| Option | `gear_frontal_area_m2` | `gear_drag_coefficient` |
|---|---|---|
| `NONE` wheel drawn in | 0 | 0 |
| `GEAR-WHEEL` one wheel, half out | 0.02 | 0.30 |
| `GEAR-LEGS` wheel out on open legs | 0.06 | 0.60 |

## Either one, when you predict

Each slot is given by its option code, or by all of its attributes:

1. **By code.** `wing_tip` is `TIP-18`. The catalog supplies the three numbers.
2. **By attributes.** `wing_tip` stays empty, and `wing_span_m`, `wing_area_m2`
   and `span_efficiency` are given. That is the way to ask about a part that is
   not in the catalog.

One row may give some slots by code and others by attributes. It may not give one
slot both ways, and it may not give a slot only some of its attributes. Both are
errors, because nobody could say which glider was meant.

`synthesize_sample.py` reads a row in just this way, so you can try it. Run this
in the folder `data`:

```python
from synthesize_sample import coefficients

by_code = {"wing_section": "SEC-15", "wing_tip": "TIP-18", "flap": "NONE", "tail": "TAIL-T",
           "landing_gear": "NONE", "speed_ms": 25, "angle_of_attack_deg": 4}
by_attributes = {**by_code, "wing_tip": None,
                 "wing_span_m": 18.0, "wing_area_m2": 11.8, "span_efficiency": 0.95}
not_in_the_catalog = {**by_attributes, "wing_span_m": 16.5, "wing_area_m2": 11.2}

for glider in (by_code, by_attributes, not_in_the_catalog):
    print("CD %.4f  CL %.3f" % coefficients(glider))
```

It prints:

```text
CD 0.0241  CL 0.804
CD 0.0241  CL 0.804
CD 0.0238  CL 0.757
```

The first two lines are one glider, named in two ways. The third has a wing of
16.5 m, which no code stands for.

**Stay inside the runs.** A model trained on the table has seen spans of 15 m and
18 m. One of 20 m lies outside, and a prediction for it is a guess, whichever way
the wing was given. Keep the lowest and the highest value of every attribute with
the model, and flag a query that leaves them. A span of 16.5 m lies inside. But
the table has only the two spans, so check such an answer with one run before you
build on it.

## Why the attributes and not the codes

A code says which part it is. It does not say that `TIP-18` is longer than
`TIP-15`, or by how much. A model that sees the codes alone learns three separate
wings. One that sees span, area and efficiency can answer for a wing in between,
because those are the numbers that lift and drag depend on.
