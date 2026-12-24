"""The readable page, written from the tables alone: nothing here fits a model or draws a number.

`render` gives results/page.txt from the tables of its six problems: every row, the summary tables,
how to read them, and the verdicts of shared/verdicts.py. A problem added later is not on that page;
`render_problem` gives a page of its own for it.
"""

from __future__ import annotations

import math
from statistics import fmean

from . import verdicts

#: The problems of the page, in its order. The list is closed: the counts in the checks and verdicts
#: below are over these six.
PROBLEMS = ("linear", "quad-int", "sin-exp", "kinked", "step", "smooth5")
SMOOTH = ("linear", "quad-int", "sin-exp", "smooth5")

#: The sizes a full grid was asked for, and the levels per axis and size it got at d=2.
GRIDS = ((50, 7, 49), (200, 14, 196), (800, 28, 784))

NAN = float("nan")
BAR = "=" * 78


# ----------------------------------------------------------------------------
# The rows
# ----------------------------------------------------------------------------
def _in_page_order(docs):
    """(problem, setting) pairs: the d=2 problems by design, then the d=5 problem."""
    order = []
    plane = [p for p in PROBLEMS if docs[p]["d"] == 2]
    for design in ("lhs", "lattice"):
        order += [(p, s) for p in plane for s in docs[p]["settings"] if s["design"] == design]
    order += [(p, s) for p in PROBLEMS if p not in plane for s in docs[p]["settings"]]
    if len(order) != sum(len(docs[p]["settings"]) for p in PROBLEMS):
        raise ValueError("a setting of one of the six problems has no place on the page")
    return order


def _numbers(row):
    """A table row with its undefined metrics as nan."""
    return {k: NAN if v is None else v for k, v in row.items()}


class Results:
    """The rows by key, with the summary tables the page prints and the verdicts read.

    A key is (problem, design, d, N, noise); `rows[key]` maps a family to its row.
    """

    def __init__(self, docs):
        self.docs = docs
        self.labels = docs[PROBLEMS[0]]["families"]
        self.n_slices = docs[PROBLEMS[0]]["n_slices"]
        self.settings, self.rows = {}, {}
        for p, s in _in_page_order(docs):
            doc = docs[p]
            key = (p, s["design"], doc["d"], s["n"], s["noise"])
            self.settings[key] = s
            self.rows[key] = {r["family"]: _numbers(r) for r in doc["rows"]
                              if (r["design"], r["n"], r["noise"]) == (s["design"], s["n"],
                                                                       s["noise"])}
        self.smooth_d2 = [p for p in SMOOTH if docs[p]["d"] == 2]
        self.lhs_sizes = sorted({k[3] for k in self.rows if k[1] == "lhs" and k[2] == 2})
        self.ic1 = [self._ic1(k) for k in self.rows if k[0] in SMOOTH and k[4] == 0.0]
        self.ic2 = [self._ic2(p) for p in ("kinked", "step")]
        self.lattice_deltas = [
            (n_lhs, p, f, self.rows[(p, "lattice", 2, n_grid, 0.0)][f]["nrmse"]
             - self.rows[(p, "lhs", 2, n_lhs, 0.0)][f]["nrmse"])
            for n_lhs, _, n_grid in GRIDS for p in PROBLEMS if docs[p]["d"] == 2
            for f in self.labels]

    def _ic1(self, key):
        """IC-1 at one setting: are the smooth families within one fold-std of the best one?"""
        rs = self.rows[key]
        members, core = ("S1", "S2", "S3", "S4"), ("S2", "S3", "S4")
        best = min(members, key=lambda f: rs[f]["nrmse"])
        best_core = min(core, key=lambda f: rs[f]["nrmse"])
        tol, tol_core = rs[best]["fold_std"], rs[best_core]["fold_std"]
        return {
            "key": key, "best": best, "tol": tol,
            "all4": all(rs[f]["nrmse"] <= rs[best]["nrmse"] + tol for f in members),
            "core": all(rs[f]["nrmse"] <= rs[best_core]["nrmse"] + tol_core for f in core),
            "gap": max(rs[f]["nrmse"] for f in core) - rs[best_core]["nrmse"],
            "best_core": best_core, "tol_core": tol_core,
            "worst_core": max(core, key=lambda f: rs[f]["nrmse"]),
        }

    def _ic2(self, problem):
        rs = self.rows[(problem, "lhs", 2, 800, 0.05)]
        hgb, mlp = rs["S6b"]["nrmse"], rs["S7"]["nrmse"]
        return {"problem": problem, "S6b": hgb, "S7": mlp, "gap": abs(hgb - mlp),
                "S6a": rs["S6a"]["nrmse"]}

    def slice_counts(self, family, n):
        """(hits, slices, no sign change, wrong root) over the smooth d=2 LHS settings at N=n."""
        rs = [self.rows[(p, "lhs", 2, n, 0.0)][family] for p in self.smooth_d2]
        return (sum(r["bis"] for r in rs), self.n_slices * len(rs), sum(r["ns"] for r in rs),
                sum(r["wr"] for r in rs))

    def inverse(self, key, family):
        """Share of the slices one family inverts at one setting."""
        return self.rows[key][family]["bis"] / float(self.n_slices)

    def leg(self, design, n, family, metric):
        """A family's inverse success or mean gradient cosine over the smooth d=2 problems."""
        keys = [(p, design, 2, n, 0.0) for p in self.smooth_d2]
        if metric == "inverse":
            return sum(self.rows[k][family]["bis"] for k in keys) / (self.n_slices * len(keys))
        return fmean(self.rows[k][family]["gcos"] for k in keys)


# ----------------------------------------------------------------------------
# Numbers and rows as text
# ----------------------------------------------------------------------------
def g3(value, width=9):
    """Three significant digits; -- where the metric is undefined."""
    return ("--" if math.isnan(value) else "%.3g" % value).rjust(width)


def _heading(key, setting):
    problem, design, d, n, noise = key
    line = ("--- surface=%-8s DOE=%-7s d=%d  N=%-3d  noise=%s ---"
            % (problem, design, d, n, "0" if noise == 0 else "%g%%" % (100 * noise)))
    if d > 2 and setting.get("levels"):          # a grid above d=2 names its levels per axis
        line += " levels=%s" % "x".join(str(m) for m in setting["levels"])
    return line


def rows_block(key, setting, rows, labels, n_slices):
    """One setting's rows, as the page prints them."""
    out = [_heading(key, setting),
           "  %-12s %-10s %s %s %s %s %s %s %s %s"
           % ("family", "cfg", "nrmse".rjust(9), "bis".rjust(6), "ns/wr".rjust(6),
              "gcos".rjust(7), "grel".rjust(9), "xnrmse".rjust(9), "rough".rjust(9),
              "sec".rjust(7))]
    for family, r in rows.items():
        gcos = "--" if math.isnan(r["gcos"]) else "%6.3f" % r["gcos"]
        out.append("  %-12s %-10s %s %s %s %s %s %s %s %s"
                   % (labels[family], r["config"], g3(r["nrmse"]),
                      ("%d/%d" % (r["bis"], n_slices)).rjust(6),
                      ("%d/%d" % (r["ns"], r["wr"])).rjust(6), gcos.rjust(7), g3(r["grel"]),
                      g3(r["xnrmse"]), g3(r["rough"]), ("%.2f" % r["sec"]).rjust(7)))
    return out + [""]


def environment(run):
    return ("python %s | numpy %s | scipy %s | sklearn %s | %s"
            % (run["python"], run["numpy"], run["scipy"], run["scikit-learn"], run["system"]))


def _title(lines):
    return [BAR] + lines + [BAR]


# ----------------------------------------------------------------------------
# The sections
# ----------------------------------------------------------------------------
def _head(res):
    docs = [res.docs[p] for p in PROBLEMS]
    runs = {}
    for doc in docs:
        runs.setdefault(environment(doc["run"]), []).append(doc["problem"])
    out = _title(["FALSIFIER BENCHMARK - scalar-surrogate taxonomy"])
    for env, names in runs.items():
        out.append("seed=%d | %s%s" % (docs[0]["rows"][0]["seed"], env,
                                       "" if len(runs) == 1 else " | " + ", ".join(names)))
    out += ["mode=FULL | cells=%d | families=%d | interp test=%d pts | slices=%d | shell=%d pts"
            % (len(res.rows), len(res.labels), docs[0]["n_test"], res.n_slices,
               docs[0]["n_shell"]),
            "tuning budget: <=3 configs/family, 5-fold CV on train only "
            "(S3: MLE, its native selection)",
            "lattice N-adjustment (k = round(N**(1/d)) levels/axis, d=2): "
            + ", ".join("%d->%d (%dx%d)" % (n, size, k, k) for n, k, size in GRIDS),
            "tables: results/<surface>.json; this page is written from them by",
            "falsifier_benchmark.py and holds no number they do not", ""]
    return out


def _picks(res):
    counts = {}
    for rows in res.rows.values():
        for family, r in rows.items():
            of_family = counts.setdefault(family, {})
            of_family[r["config"]] = of_family.get(r["config"], 0) + 1
    out = _title(["CONFIG PICKS (5-fold-CV winner counts across all cells)"])
    for family, picks in counts.items():
        out.append("  %-12s %s" % (res.labels[family], ", ".join(
            "%s x%d" % t for t in sorted(picks.items(), key=lambda t: -t[1]))))
    return out + [""]


def _ic1(res):
    out = _title(["IC-1 CHECK - {S1,S2,S3,S4} on smooth deterministic cells",
                  "tolerance = 1 CV-fold std of the best family's NRMSE (this benchmark's",
                  "operationalization); Dmax = worst member's NRMSE gap to the best"])
    out.append("  %-34s %-10s %s %s  %-6s %-6s %s"
               % ("cell", "best", "nrmse".rjust(9), "tol".rjust(9), "all4", "S2-S4",
                  "Dmax(S2-S4)".rjust(12)))
    for c in res.ic1:
        out.append("  %-34s %-10s %s %s  %-6s %-6s %s"
                   % ("%s/%s/d%d/N=%d" % c["key"][:4], res.labels[c["best"]],
                      g3(res.rows[c["key"]][c["best"]]["nrmse"]), g3(c["tol"]),
                      "HOLD" if c["all4"] else "FAIL", "HOLD" if c["core"] else "FAIL",
                      g3(c["gap"], 12)))
    return out + [""]


def _ic2(res):
    out = _title(["IC-2 CHECK (approximate: N=800 sits BELOW the class's 1k-10k window;",
                  "S10 TabPFN outside the pinned dependency set) - irregular + 5% noise"])
    for c in res.ic2:
        out.append("  %-22s S6b=%.4f  S7=%.4f  |gap|=%.4f  (S6a=%.4f)"
                   % (c["problem"] + " N=800 5%", c["S6b"], c["S7"], c["gap"], c["S6a"]))
    return out + [""]


def _inverse(res):
    out = _title(["BISECTION-INVERSE SUCCESS by family x N (smooth d=2 LHS cells, noise 0)"])
    out.append("  %-12s %s   (success%% over %d slices x %d surfaces; ns=no-sign-change, "
               "wr=wrong-root)" % ("family", "".join(("N=%d" % n).rjust(18)
                                                     for n in res.lhs_sizes),
                                   res.n_slices, len(res.smooth_d2)))
    for family, label in res.labels.items():
        line = "  %-12s" % label
        for n in res.lhs_sizes:
            hits, slices, ns, wr = res.slice_counts(family, n)
            line += ("%3d%% (%d ns/%d wr)" % (round(100 * hits / slices), ns, wr)).rjust(18)
        out.append(line)
    return out + [""]


def _probe(res):
    out = _title([
        "EXTRAPOLATION-BEHAVIOR PROBE (sin-exp, N=200, noise 0; rays from the",
        "domain center, sampled at s = 1.0..2.0 x hull half-width)",
        "  dEdgeAx = mean |f(s) - f(1.0)| / range on the 4 AXIS-ALIGNED rays",
        "            (the clean hull-constancy probe: ~0 => CONSTANT beyond",
        "            the face - only one coordinate keeps moving)",
        "  dEdgeDg = the same on 24 random-direction rays (a partition model",
        "            can keep crossing splits on the other coordinates)",
        "  curvN/F = mean |second difference along ray| / range x 1e3 over",
        "            the near band (s 1.1-1.4) / far band (s 1.6-1.9):",
        "            constant N=F => fixed-curvature polynomial growth;",
        "            decaying => flattening (asymptotic linearity or mean-",
        "            reversion); persistent high => plateau kinks",
        "  farVsMu = |f(2.0) - train mean| / range  (~0 => reverted to the",
        "            train mean by 2x hull)"])
    line = "  %-12s %s %s %s %s %s"
    out.append(line % (("family",) + tuple(
        t.rjust(9) for t in ("dEdgeAx", "dEdgeDg", "curvN", "curvF", "farVsMu"))))
    for family, r in res.rows[verdicts.PROBE_KEY].items():
        out.append(line % ((res.labels[family],) + tuple(g3(r[c]) for c in verdicts.PROBE)))
    return out + [""]


def _geometry(res):
    out = _title(["DOE GEOMETRY - full-factorial lattice vs space-filling LHS at",
                  "matched N, noise 0 (interp NRMSE; Delta = lattice - LHS)"])
    for n_lhs, k, n_grid in GRIDS:
        out.append("  %dx%d lattice (N=%d) vs LHS-%d" % (k, k, n_grid, n_lhs))
        out.append("  %-10s" % "surface" + "".join(t.rjust(13) for t in res.labels.values()))
        for p in PROBLEMS:
            deltas = [d for n, q, _, d in res.lattice_deltas if (n, q) == (n_lhs, p)]
            if deltas:
                out.append("  %-10s" % p + "".join(("%+.3g" % d).rjust(13) for d in deltas))
        out.append("")
    return out


def _structure(res):
    """Design structure at fixed N against N at fixed structure, for the two metrics of the
    verdicts that read them."""
    out = []
    columns = ([("lhs", n, "LHS-%d" % n) for n, _, _ in GRIDS]
               + [("lattice", size, "LAT-%d" % size) for _, _, size in GRIDS])
    (n_lo, _, _), (n_hi, _, grid_hi) = GRIDS[0], GRIDS[-1]
    for title, metric in (("bisection success", "inverse"), ("mean gradient cosine", "gcos")):
        out += _title(["DESIGN STRUCTURE vs N - %s, smooth d=2 surfaces, noise 0" % title,
                       "(dN = LHS-%d minus LHS-%d, the N leg at fixed structure;" % (n_hi, n_lo),
                       " dSTRUCT = LAT-%d minus LHS-%d, the structure leg at fixed N)"
                       % (grid_hi, n_hi)])
        out.append("  %-12s%s%s%s" % ("family", "".join(c[2].rjust(9) for c in columns),
                                      "dN".rjust(10), "dSTRUCT".rjust(10)))
        for family, label in res.labels.items():
            v = {(design, n): res.leg(design, n, family, metric) for design, n, _ in columns}
            out.append("  %-12s" % label
                       + "".join(("%6.3f" % v[c[:2]]).rjust(9) for c in columns)
                       + ("%+.3f" % (v[("lhs", n_hi)] - v[("lhs", n_lo)])).rjust(10)
                       + ("%+.3f" % (v[("lattice", grid_hi)] - v[("lhs", n_hi)])).rjust(10))
        out.append("")
    return out


HOW_TO_READ = """HOW TO READ THIS (columns and their taxonomy axes):
  nrmse   : RMSE vs the TRUE function on 2000 in-hull points / true range.
            Operationalizes the accuracy axis; scored against truth, so under
            5% train noise an EXACT interpolant (S4) floors near 0.05+, while
            a regularized family can go below the noise level.
  bis     : the C-axis 'continuous inverse / root-finding' cell (rule R1).
            For each of 20 fixed slices, y_target = midpoint of the slice's
            endpoint values (guarantees a bracketed true root); brentq runs on
            (surrogate - y_target) in the grid bracket nearest the true root.
            success = |x_surr - x_true| <= 2% of the axis range.
            ns = the surrogate's slice never changes sign (no bracket at all);
            wr = a root was found but off by > 2% of range.
  gcos/grel: the C-axis 'analytic gradients / sensitivities' cell. Central
            differences (h=1e-3) on the surrogate vs the analytic gradient at
            100 interior points. Piecewise-constant surrogates return zero
            gradient inside a leaf (gcos contribution 0, grel 1) or a
            spike across a split - both are counted, not excluded. '--' on
            the step surface: the true gradient is 0 a.e. (undefined metric).
  xnrmse  : extrapolation NRMSE on the 1.2x-hull shell (the R4 cell's
            magnitude leg; the probe table carries the SHAPE leg).
  rough   : the C-axis 'smoothness of sweeps' cell - mean |second difference|
            along axis sweeps / range x 1e3. Smooth families ~0; plateaus and
            step artifacts inflate it.
  sec     : fit incl. CV + fold-std pass + interp predict (retrain-cost axis
            at these tiny N; not a deployment benchmark).
  fold-std (IC-1 tol column): std of the chosen config's 5 CV-fold NRMSEs -
            the benchmark's own IC-1 tolerance unit (one CV-fold std).
  Noise is added to TRAIN y only; all metrics score against the true surface.
  Every family in a cell sees the same design, test points, slices, gradient
  points, sweeps, and rays (seed=0)."""


def _verdicts(res):
    out = _title(["[OPEN]-cell verdicts and IC checks",
                  "(each verdict names the matrix cell / rule id / IC it settles or",
                  "supports, then the numbers; 'settles' = decided by this experiment,",
                  "'supports' = consistent with the cited literature anchor)"])
    for tag, lines in verdicts.verdicts(res):
        out += ["[%s]" % tag] + [("  " + ln) if ln else "" for ln in lines] + [""]
    return out


def render(docs):
    """results/page.txt, from the tables of its six problems ({problem: table})."""
    res = Results(docs)
    out = _head(res)
    for key, rows in res.rows.items():
        out += rows_block(key, res.settings[key], rows, res.labels, res.n_slices)
    for section in (_picks, _ic1, _ic2, _inverse, _probe, _geometry, _structure):
        out += section(res)
    out += HOW_TO_READ.splitlines() + [""] + _verdicts(res)
    total = sum(docs[p]["run"]["seconds"] for p in PROBLEMS)
    out.append("total wall: %.1f s (%.1f min)" % (total, total / 60.0))
    return "\n".join(out) + "\n"


def render_problem(doc):
    """The page of one problem that is not on the scalar page: every row, every column."""
    out = _title(["%s: %s" % (doc["problem"], doc["formula"])])
    out += [environment(doc["run"]), "data error: " + doc["data_error"], ""]
    skip = ("design", "n", "noise", "family", "slices")
    for s in doc["settings"]:
        rows = [r for r in doc["rows"]
                if all(r[k] == s[k] for k in ("design", "n", "noise"))]
        columns = [c for c in rows[0] if c not in skip]
        cells = [["family"] + columns] + [
            [doc["families"][r["family"]]] + [
                "--" if r[c] is None else "%.3g" % r[c] if isinstance(r[c], float) else str(r[c])
                for c in columns] for r in rows]
        widths = [max(len(line[i]) for line in cells) for i in range(len(cells[0]))]
        out.append("--- %s ---" % "  ".join("%s=%s" % (k, s[k]) for k in s))
        out += ["  " + "  ".join(v.ljust(w) if i == 0 else v.rjust(w)
                                 for i, (v, w) in enumerate(zip(line, widths))) for line in cells]
        out.append("")
    return "\n".join(out)
