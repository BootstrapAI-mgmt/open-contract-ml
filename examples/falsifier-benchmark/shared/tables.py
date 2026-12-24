"""The results tables: how one is written, read, sealed and compared with a fresh run.

A table is results/<problem>.json: what was run, what it was scored on, and one row per family and
setting, at full precision. Tables are written by the runner and never by hand. The last line, the
seal, is a digest of the text above it, so one changed character makes `read` refuse the file.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

FORMAT = "falsifier-benchmark-results-1"

#: How closely a fresh run has to repeat a table, by family. A family that is not named here is one
#: a problem brings along: its numbers are held to 1 %, and all else has to be equal.
PRINT_PRECISION = ("S1", "S2", "S4", "S6b", "S6m", "S8")   # half a unit in the third digit
ONE_PERCENT = ("S3", "S5", "S6a", "S6Q")              # and one slice in a count of slices

#: S7 has no tolerance: its optimizer ends in a different minimum when the last bits of a matrix
#: product differ. It has the outer limit below.
UNGRADED = ("S7",)

#: An error below one part in 1e9 of the output range is rounding, and agrees with any other such.
FLOOR = 1e-9

#: The error columns, and the unit of each in shares of the range: `rough` and the curvatures are
#: given times 1e3.
METRICS = {"nrmse": 1.0, "fold_std": 1.0, "xnrmse": 1.0, "rough": 1e3,
           "edge_axis": 1.0, "edge_random": 1.0, "curvature_near": 1e3, "curvature_far": 1e3,
           "far_from_mean": 1.0,
           # A slope over a step of 0.002 makes the rounding of a value up to 1,000 times larger.
           "grel": 1e3,
           # The tables on error bands and on directions; all shares of the range.
           "width": 1.0, "score": 1.0, "wrong_way": 1.0, "worst_sweep": 1.0, "least_slope": 1.0}
COUNTS = ("bis", "ns", "wr")

#: Two columns move more between platforms than the rest of a row. One is the spread over five
#: folds, by up to 42 % for S3. S8's folds of a grid have neighbors at equal distances, and which of
#: them counts depends on how the platform sorts. The other is which slices are the hits.
WIDE_SPREAD, SPREAD = ONE_PERCENT + ("S8",), 0.5      # the families, and the share of the spread
MOVED_SLICES = 2                                      # of twenty, for ONE_PERCENT

#: The outer limit: what has no tolerance, S7 and the values a problem declares, still has to lie
#: within this factor of the table, up or down, in every column that measures an error or a shape.
#: It is more than twice the largest factor between any two runs, 2.7, over two systems, four sets
#: of processor routines, one to four threads and scikit-learn 1.3.0 to 1.9.0. S7's spread over the
#: folds moved by a factor of 9 and has no limit. In the tables on directions S7 moved by less
#: than a factor of 1.6. Its travel the wrong way was 0 in the same nine fits every time, so a 0 has
#: to stay one.
OUTER_FACTOR = 6.0
OUTER_COLUMNS = tuple(column for column in METRICS if column != "fold_std")


class TableError(Exception):
    """A table that cannot be trusted, with the reason."""


def _seal(text):
    """The end of a table whose other lines are `text`. The text is sealed and not the numbers in it:
    a changed last digit can still name the same number."""
    return ',\n "seal": "%s"\n}\n' % hashlib.sha256(text.encode("utf-8")).hexdigest()


def _plain(row):
    """JSON has no nan; an undefined metric is null."""
    return {k: None if isinstance(v, float) and math.isnan(v) else v for k, v in row.items()}


def dumps(doc):
    """The text of a table: one line per field, one line per setting and one per row."""
    doc = dict(doc, rows=[_plain(r) for r in doc["rows"]])
    lines = []
    for key, value in doc.items():
        if key == "seal":
            continue
        if key in ("settings", "rows"):
            body = ",\n".join("  " + json.dumps(v, allow_nan=False) for v in value)
            lines.append('%s: [\n%s\n ]' % (json.dumps(key), body))
        else:
            lines.append("%s: %s" % (json.dumps(key), json.dumps(value, allow_nan=False)))
    text = "{\n " + ",\n ".join(lines)
    return text + _seal(text)


def write(path, doc):
    Path(path).write_text(dumps(doc), encoding="utf-8", newline="\n")


def read(path):
    """A table, or TableError when its seal does not match or its rows are not complete."""
    path = Path(path)
    if not path.is_file():
        raise TableError("%s: no such table; a full run of the problem writes it" % path.name)
    text = path.read_text(encoding="utf-8")
    body, mark, end = text.rpartition(',\n "seal": "')
    if mark + end != _seal(body):
        raise TableError("%s: the seal does not match the contents; tables are written by "
                         "falsifier_benchmark.py, never by hand" % path.name)
    doc = json.loads(text)
    if doc["format"] != FORMAT:
        raise TableError("%s: format %r, not %s" % (path.name, doc["format"], FORMAT))
    want = [_place(s) + (f,) for s in doc["settings"] for f in doc["families"]]
    got = [_place(r) + (r["family"],) for r in doc["rows"]]
    if got != want:
        raise TableError("%s: the rows are not one per setting and family, in order" % path.name)
    return doc


def _place(entry):
    """Where a setting or a row belongs. A setting names its training draw, as `seed`, only in a table
    with several; the others have draw 0 alone."""
    return entry["design"], entry["n"], entry["noise"], entry.get("seed", 0)


def row_key(row):
    return row["design"], row["n"], row["noise"], row["family"]


def _half_unit(value):
    """Half a unit in the third significant digit of a number, the precision the page prints."""
    return 0.5 * 10.0 ** (math.floor(math.log10(abs(value))) - 2) if value else 0.0


def allowed(family, column, value):
    """How far a fresh number may lie from the table's `value`. A column that only a problem with
    families of its own has gets no floor: its unit is not known here."""
    exact = family in PRINT_PRECISION
    if column == "gcos":                                   # printed with three decimals
        return 0.0005 if exact else max(0.0005, 0.01 * abs(value))
    if column == "fold_std" and family in WIDE_SPREAD:
        share = SPREAD * abs(value)
    else:
        share = _half_unit(value) if exact else 0.01 * abs(value)
    return max(share, FLOOR * METRICS.get(column, 0.0))


def _agrees(family, column, fresh, old):
    """Is a graded value within its tolerance?"""
    if fresh is None or old is None:
        return fresh is old
    if isinstance(fresh, float) and isinstance(old, float):
        return abs(fresh - old) <= allowed(family, column, old)
    if family in ONE_PERCENT and column in COUNTS:
        return abs(fresh - old) <= 1
    if family in ONE_PERCENT and column == "slices":
        return len(fresh) == len(old) and sum(a != b for a, b in zip(fresh, old)) <= MOVED_SLICES
    return fresh == old                                    # the configuration, the seed, a count


def _within_outer_limit(column, fresh, old):
    """Is a value without a tolerance within the outer limit, where its column has one?"""
    if column not in OUTER_COLUMNS or fresh == old:
        return True
    if fresh is None or old is None:
        return False
    low, high = sorted((abs(fresh), abs(old)))
    return high <= max(OUTER_FACTOR * low, FLOOR * METRICS[column])


def differences(fresh, table, sensitive=()):
    """Compare fresh rows with a table's rows of the same settings.

    `sensitive` holds the (design, N, noise, family, column) a problem declares to depend on the
    platform. Returns (outside, shown): the values outside their tolerance or the outer limit, and
    those that differ, have no tolerance and are within the outer limit. Each entry is ((row key,
    training draw), column, the table's value, the fresh). The draw is 0 in a table that has one
    only; there the seed is a column like any other.
    """
    several = len(set(map(row_key, table))) < len(table)

    def draw(row):
        return row["seed"] if several else 0

    of_table = {(row_key(r), draw(r)): r for r in table}
    outside, shown = [], []
    for row in map(_plain, fresh):
        key, family = row_key(row), row["family"]
        at = key, draw(row)
        old = of_table.get(at)
        if old is None or set(old) != set(row):
            outside.append((at, "row", old and sorted(old), sorted(row)))
            continue
        for column in row:
            if column == "sec" or row[column] == old[column]:
                continue
            entry = (at, column, old[column], row[column])
            if family in UNGRADED or key + (column,) in sensitive:
                good = _within_outer_limit(column, row[column], old[column])
                (shown if good else outside).append(entry)
            elif not _agrees(family, column, row[column], old[column]):
                outside.append(entry)
    return outside, shown
