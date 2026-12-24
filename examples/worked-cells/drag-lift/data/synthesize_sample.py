#!/usr/bin/env python3
"""Write sample-dataset.csv: drag and lift of a small glider with exchangeable parts.

    python synthesize_sample.py                              # the 240 rows that ship, byte for byte
    python synthesize_sample.py --rows 1000 --seed 7 --out more.csv

A row names one part for each of five slots, a speed and an angle of attack. CD and CL follow from the
build-up below and nothing else: no flow was computed, and no scatter is added. The glider is invented.

    friction     Cf = 0.455 / (log10 Re)^2.58,  Re = V c / nu                turbulent flat plate [Raymer2018]
    thickness    wing and tail  1 + 2 (t/c) + 60 (t/c)^4                     [Hoerner1965]
                 body           1 + 1.5 / F^1.5 + 7 / F^3,  F = length / diameter         [Hoerner1965]
    drag of the parts      sum of Cf * thickness * Q * wetted area, plus the landing gear     [Raymer2018]
    lift         CL = a (alpha - alpha0),  a = 2 pi / (1 + 2 / A),  A = span^2 / area          [Anderson2017]
    flap         moves alpha0 by -k delta,  k = 1 - (theta - sin theta) / pi,  cos theta = 2 E - 1    [Olson2015]
    drag of the lift       CL^2 / (pi e A)                                                      [Anderson2017]

Q is the interference factor, E the flap's share of the chord, delta its angle and e the span efficiency.
Every slot can be given by its option code or by its physical attributes: see `attributes_of`.
`[Key]` is a row of docs/REFERENCES.md.
"""

from __future__ import annotations

import argparse
import csv
import math
import random
from pathlib import Path

REFERENCE_AREA_M2 = 10.5          # CD and CL are on this area, whichever wing is fitted
AIR_VISCOSITY = 1.46e-5           # m2/s, kinematic, near the ground
BODY_LENGTH_M, BODY_DIAMETER_M, BODY_WETTED_M2 = 6.6, 0.62, 8.5
COVERED_WING_M2 = 0.55            # the part of the wing's area that the body hides
TAIL_THICKNESS_RATIO = 0.12
INTERFERENCE = {"wing": 1.0, "body": 1.0, "tail": 1.04}

#: slot -> option code -> physical attributes. parts-catalog.md is the same table, for people.
CATALOG = {
    "wing_section": {
        "SEC-13": {"section_thickness_ratio": 0.13, "section_zero_lift_deg": -2.0},
        "SEC-15": {"section_thickness_ratio": 0.15, "section_zero_lift_deg": -3.0},
        "SEC-17": {"section_thickness_ratio": 0.17, "section_zero_lift_deg": -4.0}},
    "wing_tip": {
        "TIP-15": {"wing_span_m": 15.0, "wing_area_m2": 10.5, "span_efficiency": 0.95},
        "TIP-15W": {"wing_span_m": 15.0, "wing_area_m2": 10.6, "span_efficiency": 0.99},
        "TIP-18": {"wing_span_m": 18.0, "wing_area_m2": 11.8, "span_efficiency": 0.95}},
    "flap": {
        "NONE": {"flap_chord_share": 0.0, "flap_angle_deg": 0.0},
        "FLAP-UP": {"flap_chord_share": 0.15, "flap_angle_deg": -5.0},
        "FLAP-DOWN": {"flap_chord_share": 0.22, "flap_angle_deg": 8.0}},
    "tail": {
        "TAIL-CROSS": {"tail_area_m2": 2.1, "tail_chord_m": 0.60},
        "TAIL-T": {"tail_area_m2": 1.9, "tail_chord_m": 0.55},
        "TAIL-V": {"tail_area_m2": 1.6, "tail_chord_m": 0.65}},
    "landing_gear": {
        "NONE": {"gear_frontal_area_m2": 0.0, "gear_drag_coefficient": 0.0},
        "GEAR-WHEEL": {"gear_frontal_area_m2": 0.02, "gear_drag_coefficient": 0.30},
        "GEAR-LEGS": {"gear_frontal_area_m2": 0.06, "gear_drag_coefficient": 0.60}},
}
#: name, lowest value, highest value; both are written with two decimals
OPERATING_POINT = (("speed_ms", 20.0, 50.0), ("angle_of_attack_deg", -2.0, 5.0))
TARGETS = ("CD", "CL")
COLUMNS = [*CATALOG, *(name for name, *_ in OPERATING_POINT), *TARGETS]


# ---------------------------------------------------------------------------- from a code to its attributes
def attributes_of(row):
    """The physical attributes of a row. Every slot is given by its option code or by all of its attributes:
    not by both, and not by some of them."""
    found = {}
    for slot, options in CATALOG.items():
        names = list(next(iter(options.values())))
        code = row.get(slot) or None
        given = [name for name in names if row.get(name) not in (None, "")]
        if code and given:
            raise ValueError("%s: give its option code or its attributes, not both" % slot)
        if code:
            if code not in options:
                raise ValueError("%s: no option %r in the catalog; it has %s" % (slot, code, ", ".join(options)))
            found.update(options[code])
        elif given == names:
            found.update({name: float(row[name]) for name in names})
        else:
            raise ValueError("%s: give its option code, or all of %s" % (slot, ", ".join(names)))
    return found


# ---------------------------------------------------------------------------- the build-up
def friction(speed, length):
    return 0.455 / math.log10(speed * length / AIR_VISCOSITY) ** 2.58


def surface_thickness_factor(ratio):
    return 1.0 + 2.0 * ratio + 60.0 * ratio ** 4


def body_thickness_factor(fineness):
    return 1.0 + 1.5 / fineness ** 1.5 + 7.0 / fineness ** 3


def lift_slope(aspect):
    """Per radian."""
    return 2.0 * math.pi / (1.0 + 2.0 / aspect)


def flap_effect(chord_share):
    """How far the angle of no lift moves for each degree of flap."""
    theta = math.acos(2.0 * chord_share - 1.0)
    return 1.0 - (theta - math.sin(theta)) / math.pi


def coefficients(row):
    """(CD, CL) of a row of the table, each slot given either way."""
    part, speed = attributes_of(row), float(row["speed_ms"])
    area, span = part["wing_area_m2"], part["wing_span_m"]
    aspect = span ** 2 / area

    angle = (float(row["angle_of_attack_deg"]) - part["section_zero_lift_deg"]
             + flap_effect(part["flap_chord_share"]) * part["flap_angle_deg"])
    lift = lift_slope(aspect) * math.radians(angle)                      # on the wing's own area
    drag_of_lift = lift ** 2 / (math.pi * part["span_efficiency"] * aspect)

    drag_areas = [
        friction(speed, area / span) * surface_thickness_factor(part["section_thickness_ratio"])
        * INTERFERENCE["wing"] * 2.0 * (area - COVERED_WING_M2),
        friction(speed, BODY_LENGTH_M) * body_thickness_factor(BODY_LENGTH_M / BODY_DIAMETER_M)
        * INTERFERENCE["body"] * BODY_WETTED_M2,
        friction(speed, part["tail_chord_m"]) * surface_thickness_factor(TAIL_THICKNESS_RATIO)
        * INTERFERENCE["tail"] * 2.0 * part["tail_area_m2"],
        part["gear_frontal_area_m2"] * part["gear_drag_coefficient"],
        drag_of_lift * area,
    ]
    return sum(drag_areas) / REFERENCE_AREA_M2, lift * area / REFERENCE_AREA_M2


# ---------------------------------------------------------------------------- the table
def make_rows(count, seed):
    """Each number's range is cut into `count` equal parts, and every part is used once. Each option of a slot
    is used equally often, as nearly as `count` allows."""
    rng = random.Random(seed)

    def shuffled():
        return sorted(range(count), key=lambda part: rng.random())
    columns = [[list(options)[part * len(options) // count] for part in shuffled()] for options in CATALOG.values()]
    columns += [[round(low + (high - low) * (part + rng.random()) / count, 2) for part in shuffled()]
                for _, low, high in OPERATING_POINT]
    rows = []
    for values in zip(*columns):
        drag, lift = coefficients(dict(zip(COLUMNS, values)))
        rows.append((*values, round(drag, 5), round(lift, 4)))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rows", type=int, default=240)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", type=Path, default=Path(__file__).with_name("sample-dataset.csv"))
    args = ap.parse_args()

    rows = make_rows(args.rows, args.seed)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerows(rows)
    drags, lifts = [row[-2] for row in rows], [row[-1] for row in rows]
    print("wrote %d rows to %s" % (len(rows), args.out))
    print("CD from %.4f to %.4f, CL from %.2f to %.2f" % (min(drags), max(drags), min(lifts), max(lifts)))


if __name__ == "__main__":
    main()
