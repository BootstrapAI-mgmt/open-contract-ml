#!/usr/bin/env python3
"""Write sample-dataset.csv: the pressure that water loses in 100 m of straight pipe.

    python synthesize_sample.py                              # the 300 rows that ship, byte for byte
    python synthesize_sample.py --rows 1000 --seed 7 --out more.csv

The numbers come from two textbook formulas and nothing else: no solver ran, and no scatter is added.

    loss        dp = f (L / D) rho V^2 / 2                                   Darcy and Weisbach [White2015]
    friction    1 / sqrt(f) = -1.8 log10[ (e / (3.7 D))^1.11 + 6.9 / Re ]    Haaland [Haaland1983]

with the mean speed V = Q / (pi D^2 / 4) and the Reynolds number Re = rho V D / mu. Haaland's formula
stands for turbulent flow, Re above about 4,000; the script says how far above the rows are.
`[Key]` is a row of docs/REFERENCES.md.
"""

from __future__ import annotations

import argparse
import csv
import math
import random
from pathlib import Path

LENGTH_M = 100.0
DENSITY = 998.0         # kg/m3, water at about 20 degrees C
VISCOSITY = 0.001       # Pa s, the same

#: name, lowest value, highest value, decimals written
INPUTS = (("diameter_mm", 60.0, 120.0, 2),
          ("flow_m3_per_h", 10.0, 30.0, 3),
          ("roughness_mm", 0.01, 0.25, 4))
TARGET = "pressure_loss_kpa"
COLUMNS = [name for name, *_ in INPUTS] + [TARGET]


def reynolds_number(diameter_mm, flow_m3_per_h):
    diameter = diameter_mm / 1000.0
    speed = flow_m3_per_h / 3600.0 / (math.pi * diameter ** 2 / 4.0)
    return DENSITY * speed * diameter / VISCOSITY


def friction_factor(reynolds, relative_roughness):
    """Darcy's friction factor in turbulent flow; the roughness is a share of the diameter."""
    return (-1.8 * math.log10((relative_roughness / 3.7) ** 1.11 + 6.9 / reynolds)) ** -2


def pressure_loss_kpa(diameter_mm, flow_m3_per_h, roughness_mm):
    diameter = diameter_mm / 1000.0
    speed = flow_m3_per_h / 3600.0 / (math.pi * diameter ** 2 / 4.0)
    friction = friction_factor(reynolds_number(diameter_mm, flow_m3_per_h), roughness_mm / diameter_mm)
    return friction * LENGTH_M / diameter * DENSITY * speed ** 2 / 2.0 / 1000.0


def make_rows(count, seed):
    """A Latin hypercube: each input's range is cut into `count` equal parts, and every part is used once."""
    rng = random.Random(seed)
    columns = []
    for _, low, high, decimals in INPUTS:
        parts = sorted(range(count), key=lambda part: rng.random())
        columns.append([round(low + (high - low) * (part + rng.random()) / count, decimals) for part in parts])
    return [(*inputs, round(pressure_loss_kpa(*inputs), 4)) for inputs in zip(*columns)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rows", type=int, default=300)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", type=Path, default=Path(__file__).with_name("sample-dataset.csv"))
    args = ap.parse_args()

    rows = make_rows(args.rows, args.seed)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerows(rows)
    losses = [row[-1] for row in rows]
    slowest = min(reynolds_number(*row[:2]) for row in rows)
    print("wrote %d rows to %s" % (len(rows), args.out))
    print("loss from %.2f to %.1f kPa; lowest Reynolds number %.0f" % (min(losses), max(losses), slowest))


if __name__ == "__main__":
    main()
