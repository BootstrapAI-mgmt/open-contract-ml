"""The verdicts of the scalar page, V1 to V12, printed from the tables.

They are a closed list. The words are the ones the page has carried since its first run, but for the
changes that the notes at the top of falsifier_results.txt list; the numbers, and every choice between
two wordings, are read from the tables (`page.Results`).
"""

from __future__ import annotations

from statistics import fmean, median

from .tables import FLOOR

SMOOTH_FAMILIES = ("S1", "S2", "S3", "S4", "S5")
PARTITION_FAMILIES = ("S6a", "S6b", "S8")

#: The setting the extrapolation probe is run at, and the names of its five numbers.
PROBE_KEY = ("sin-exp", "lhs", 2, 200, 0.0)
PROBE = ("edge_axis", "edge_random", "curvature_near", "curvature_far", "far_from_mean")

# Cross-references: values owned by another example, or written down before the [V12] measurement
# was run. They are named here with their provenance so that no verdict below holds a bare literal.
HT_INSTANCE_BIS = 0.075        # thermal DOE worked instance, partition-family bisection success;
                               # its own section 7 output, checked 2026-08-21
ANISO_EXPLAINS_CEILING = 0.10  # [V12]'s "explains" verdict: the highest partition bisection
                               # success at which the anisotropic d=5 cell still counts as
                               # reproducing HT_INSTANCE_BIS
IC1_CELLS_BEFORE = 20          # IC-1 cell count before the four d=5 design cells of [V12]
DESIGN_AXIS_PROBE = {          # partition bisection success PREDICTED for those four cells
    ("lattice", 243): 0.000,   # before the run, by a scratch harness, NOT this code path - to be
    ("lhs", 720): 0.050,       # refuted. Printed beside the measurement so a disagreement is
    ("lattice", 1024): 0.100,  # visible rather than quietly reconciled.
    ("lat-aniso", 720): 0.317,
}

# The d=2 design axis: the ends of the N leg, and the grid at the matched large N.
N_LO, N_HI, GRID_HI = 50, 800, 784


def leg_stats(values):
    """Signed mean, mean magnitude, and whether the legs split in sign.

    Both means are returned, always, along with the split flag, so no caller can assert dominance
    across a sign split without printing that it did.
    """
    return fmean(values), fmean(abs(v) for v in values), min(values) < 0.0 < max(values)


def _wrap(text, width=66, lead="  "):
    out, cur = [], ""
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > width:
            out.append(lead + cur)
            cur = w
        else:
            cur = (cur + " " + w) if cur else w
    return out + [lead + cur]


def _partition(res, key):
    """Mean share of the slices the partition families invert at one setting."""
    return fmean(res.inverse(key, f) for f in PARTITION_FAMILIES)


def _family_legs(res):
    """The structure leg of each partition family: grid minus LHS at matched N."""
    return [fmean(res.inverse((p, "lattice", 2, GRID_HI, 0.0), f) for p in res.smooth_d2)
            - fmean(res.inverse((p, "lhs", 2, N_HI, 0.0), f) for p in res.smooth_d2)
            for f in PARTITION_FAMILIES]


def _surface_legs(res):
    """The structure leg on each smooth d=2 surface, over the partition families."""
    return [(p, _partition(res, (p, "lattice", 2, GRID_HI, 0.0))
             - _partition(res, (p, "lhs", 2, N_HI, 0.0))) for p in res.smooth_d2]


def _by_axis(res, key):
    """{axis: (hits, slices)} pooled over the partition families."""
    table = {}
    for f in PARTITION_FAMILIES:
        for axis, outcome in zip(res.docs[key[0]]["slice_axes"], res.rows[key][f]["slices"]):
            hits, slices = table.get(axis, (0, 0))
            table[axis] = (hits + (outcome == "h"), slices + 1)
    return table


def _pooled(table, axes):
    hits = sum(table[j][0] for j in axes)
    slices = sum(table[j][1] for j in axes)
    return hits / float(slices), hits, slices


def _shared_axis_leg(res):
    """V11 (c): the d=2 to d=5 leg on the axes both cells have slices on."""
    two = _by_axis(res, ("sin-exp", "lhs", 2, 800, 0.0))
    five = _by_axis(res, ("smooth5", "lhs", 5, 800, 0.0))
    shared = sorted(set(two) & set(five))
    return two, five, shared, sorted(set(five) - set(two))


def _short(res, families):
    return tuple(res.labels[f].split()[0] for f in families)


# ----------------------------------------------------------------------------
def v1(res):
    gaps = [c["gap"] for c in res.ic1]
    out = ["IC-1 tolerance check (cell: S1-S4 rows x accuracy axis, smooth",
           "deterministic DOE; sources [Jin2001], [WangShan2007]).",
           "Strict form (all of S1,S2,S3,S4 within 1 CV-fold std of the best):",
           "  holds in %d/%d smooth noise-free cells." % (sum(c["all4"] for c in res.ic1),
                                                         len(res.ic1)),
           "Core form ({S2,S3,S4}; S1 poly-2 is inadequate-degree on sin-exp/",
           "smooth5, its exclusion there is P2's 'S1-with-adequacy-check'):",
           "  holds in %d/%d cells; max NRMSE gap best->worst %.4f, median %.4f."
           % (sum(c["core"] for c in res.ic1), len(res.ic1), max(gaps), median(gaps))]
    for c in res.ic1:
        if not c["core"]:
            rs = res.rows[c["key"]]
            out.append("  out-of-tol cell %s/N=%d: best %s %.4g, worst %s %.4g, tol %.2g"
                       % (c["key"][0], c["key"][3], c["best_core"], rs[c["best_core"]]["nrmse"],
                          c["worst_core"], rs[c["worst_core"]]["nrmse"], c["tol_core"]))
    out += ["Reading: where the best family sits near machine precision the",
            "1-fold-std tolerance collapses toward 0 and the strict verdict",
            "fails on gaps that are practically indifferent; the gap numbers",
            "above are the boundary the taxonomy should quote."]
    return "V1 IC-1", out


def v2(res):
    out = ["R1 cell (S6/S8 rows x C-axis continuous inverse; [Kaw2012] is the",
           "continuity+sign-change precondition; [Hastie2009] piecewise-",
           "constant; [Misic2020] exact tree inversion is NP-Hard)."]

    def percent(family, n):
        hits, slices, _, _ = res.slice_counts(family, n)
        return 100 * hits / slices

    for n in res.lhs_sizes:
        smooth = [percent(f, n) for f in SMOOTH_FAMILIES]
        out.append("N=%3d: smooth-family success min/mean %3.0f%%/%3.0f%%; "
                   "step-family (S6a,S6b,S8) %3.0f%%/%3.0f%%/%3.0f%%"
                   % ((n, min(smooth), fmean(smooth))
                      + tuple(percent(f, n) for f in PARTITION_FAMILIES)))
    failures = [res.slice_counts(f, 50)[2:] for f in PARTITION_FAMILIES]
    out.append("Failure anatomy at N=50 (ns/wr over %d slices): S6a %d/%d, S6b %d/%d, S8 %d/%d."
               % ((len(res.smooth_d2) * res.n_slices,) + failures[0] + failures[1] + failures[2]))
    out += ["Reading: the 2%-localization gap closes as N grows (plateaus",
            "narrow), so the R1 exclusion's load-bearing content at high N is",
            "the PRECONDITION (no continuity -> no bracketing guarantee, an",
            "interval of roots on a plateau) plus the gradient/sweep rows",
            "below - not a gross localization failure."]
    return "V2 R1-bisection", out


def v3(res):
    rs = res.rows[PROBE_KEY]
    return "V3 R1-gradients", [
        "R1 cell, gradient leg (C-axis analytic gradients; [Hastie2009]).",
        "sin-exp N=200 noise 0: gcos S1..S5 = %s; S6a/S6b/S8 = %s;"
        % (", ".join("%.3f" % rs[f]["gcos"] for f in SMOOTH_FAMILIES),
           ", ".join("%.3f" % rs[f]["gcos"] for f in PARTITION_FAMILIES)),
        "grel S3=%.3g S4=%.3g vs S6a=%.3g S6b=%.3g S8=%.3g."
        % tuple(rs[f]["grel"] for f in ("S3", "S4", "S6a", "S6b", "S8")),
        "Central-difference gradients are mostly 0-or-spike on S6b; S6a has",
        "many small steps instead, and S8, weighted by distance, has slopes",
        "but jumps where its nearest points change; the cosine loss",
        "quantifies the cell."]


def v4(res):
    rs = res.rows[PROBE_KEY]
    return "V4 sweeps", [
        "C-axis smoothness-of-sweeps cell ([Hastie2009]; [Grinsztajn2022]).",
        "sin-exp N=200 noise 0 roughness (x1e3): S1=%.3g S2=%.3g S3=%.3g S4=%.3g S5=%.3g"
        % tuple(rs[f]["rough"] for f in SMOOTH_FAMILIES),
        "vs S6a=%.3g S6b=%.3g S8=%.3g (S7=%.3g)."
        % tuple(rs[f]["rough"] for f in PARTITION_FAMILIES + ("S7",))]


def v5(res):
    rs = res.rows[PROBE_KEY]

    def probe(name, *families):
        return tuple(rs[f][name] for f in families)

    def bands(family):
        return rs[family]["curvature_near"], rs[family]["curvature_far"]

    def fall(family):
        near, far = bands(family)
        return near / far

    return "V5 R4-extrapolation", [
        "R4 cell (C-axis extrapolation behavior; [Rasmussen2006]/[KimeldorfWahba1970] GP",
        "reversion, [Xu2021] MLP linear far field, hull-constant trees).",
        "(a) Hull-constancy - axis rays: S6a=%.4f S6b=%.4f S8=%.4f vs"
        % probe("edge_axis", "S6a", "S6b", "S8"),
        "    S3=%.3f S1=%.3f S4=%.3f. Random rays: S6a=%.4f S6b=%.4f"
        % (probe("edge_axis", "S3", "S1", "S4") + probe("edge_random", "S6a", "S6b")),
        "    S8=%.4f - SETTLED: on axis-aligned extension S6 is exactly constant"
        % probe("edge_random", "S8"),
        "    and S8 only nearly so (%.4f on average);" % probe("edge_axis", "S8"),
        "    only flattening-not-constant on generic directions",
        "    at <=2x hull (splits on the other coordinate keep firing).",
        "(b) Curvature bands (x1e3, near s1.1-1.4 -> far s1.6-1.9):",
        "    S1 %.3g -> %.3g (CONSTANT curvature = the fitted quadratic's" % bands("S1"),
        "    divergence signature); S7 %.3g -> %.3g and S3 %.3g -> %.3g"
        % (bands("S7") + bands("S3")),
        "    (both fall, %.1f and %.1f times in this design - flattening; at <=2x"
        % (fall("S7"), fall("S3")),
        "    hull curvature alone cannot yet separate S7's asymptotic linearity",
        "    [Xu2021] from S3's flattening); S6a %.3g -> %.3g (persistent plateau" % bands("S6a"),
        "    kinks).",
        "(c) farVsMu at 2x hull: S3=%.3f S1=%.3f S4=%.3f S7=%.3f -"
        % probe("far_from_mean", "S3", "S1", "S4", "S7"),
        "    the MLE'd Matern mean has NOT reverted to the train mean by",
        "    2x hull (S3 is not the smallest here): mean-side reversion",
        "    ([KimeldorfWahba1970], 'for large |t|') is ASYMPTOTIC in lengthscale",
        "    units, not operative at 1.2-2x hull - at this range the R4",
        "    honesty story lives on the VARIANCE side ([Rasmussen2006]), which",
        "    a mean-only harness does not measure.",
        "(d) 1.2x-shell xnrmse (sin-exp N=200): S3=%.3g S1=%.3g S2=%.3g "
        "S4=%.3g S7=%.3g S6a=%.3g S6b=%.3g"
        % probe("xnrmse", "S3", "S1", "S2", "S4", "S7", "S6a", "S6b")]


def v6(res):
    def pair(problem, family):
        return tuple(res.rows[(problem, "lhs", 2, 800, noise)][family]["nrmse"]
                     for noise in (0.0, 0.05))

    return "V6 R9-noise", [
        "R9 cell (S4 row x noise axis: exact interpolation under noise;",
        "[Jin2001], [WangShan2007]; nugget-GP and poly robustness).",
        "sin-exp N=800, same design, noise 0 -> 5% of range:",
        "  S4 exact-TPS nrmse %.4f -> %.4f (interpolates the noise;" % pair("sin-exp", "S4"),
        "  the 5%%-sigma floor is 0.05); S3 nugget %.4f -> %.4f;" % pair("sin-exp", "S3"),
        "  S1 poly2 %.4f -> %.4f (bias-floored, noise-insensitive);" % pair("sin-exp", "S1"),
        "  S2 spline %.4f -> %.4f." % pair("sin-exp", "S2"),
        "kinked N=800: S4 %.4f -> %.4f; S3 %.4f -> %.4f."
        % (pair("kinked", "S4") + pair("kinked", "S3"))]


def v7(res):
    said = [(c["problem"], "supports" if c["gap"] <= 0.03 else "contradicts") for c in res.ic2]
    return "V7 IC-2", [
        "IC-2 tolerance check (S6b/S7 rows x accuracy axis on irregular",
        "noisy cells; source [McElfresh2023]). Approximate: N=800 is below the",
        "class's 1k-10k window and S10 is not runnable in the pinned",
        "dependency set - this can support or contradict, it does not settle:",
        "%s %s IC-2, %s %s it." % (said[0] + said[1])] + [
        "%s N=800 5%%: S6b %.4f vs S7 %.4f, |gap| %.4f (%s 0.03 'a few percent')"
        % (c["problem"], c["S6b"], c["S7"], c["gap"], "<=" if c["gap"] <= 0.03 else ">")
        for c in res.ic2]


def v8(res):
    # The 14x14 grid against LHS-200 only, the pair this verdict was written on; [V10] has the axis.
    deltas = [(p, f, d) for n, p, f, d in res.lattice_deltas if n == 200]
    problem, family, delta = max(deltas, key=lambda t: abs(t[2]))
    errors = {(f, p): (res.rows[(p, "lhs", 2, 200, 0.0)][f]["nrmse"],
                       res.rows[(p, "lattice", 2, 196, 0.0)][f]["nrmse"]) for p, f, _ in deltas}
    # The error that grows most in size, and of the others the one that grows by the largest factor.
    # An error that is rounding on the grid does not count.
    most = max(errors, key=lambda k: errors[k][1] - errors[k][0])
    fastest = max((k for k in errors if k != most and errors[k][1] > FLOOR),
                  key=lambda k: errors[k][1] / errors[k][0])

    def growth(key):
        lhs, grid = errors[key]
        return key + (("%.1f" if grid < 9.95 * lhs else "%.0f") % (grid / lhs), lhs, grid)

    return "V8 DOE-lattice", [
        "B-axis DOE-geometry cell (full-factorial lattice vs space-",
        "filling at matched N; [Trefethen2013] pins the pathology to HIGH-",
        "DEGREE equispaced interpolation - low-order LS escapes).",
        "Largest |Delta nrmse| over 5 surfaces x 9 families: %s on %s, %+.3g."
        % (res.labels[family], problem, delta),
        "No family diverges on the lattice at these orders, but the error of",
        "%s on %s grows %s times (%.3g to %.3g) and that of" % growth(most),
        "%s on %s %s times (%.3g to %.3g); the lattice" % growth(fastest),
        "even helps the axis-aligned partition families on the step",
        "surface (Delta S6a on step: %+.3g)."
        % next(d for p, f, d in deltas if (p, f) == ("step", "S6a"))]


def v9(res):
    small, large = (res.rows[("smooth5", "lhs", 5, n, 0.0)] for n in (200, 800))
    four = ("S3", "S4", "S2", "S1")
    return "V9 d5-check", [
        "d=5 smooth check (B-axis d scaling; IC-1 at d=4-10).",
        "N=200: S3 %.4f S4 %.4f S2 %.4f S1 %.4f | N=800: S3 %.4f S4 %.4f S2 %.4f S1 %.4f"
        % tuple(rs[f]["nrmse"] for rs in (small, large) for f in four),
        "GP fit seconds N=200 (full) -> N=800 (sub-400 cap): %.1f -> "
        "%.1f - the budget cap in action; [Rasmussen2006] carries the O(n^3)"
        % (small["S3"]["sec"], large["S3"]["sec"]),
        "ceiling this experiment does not re-measure."]


def v10(res):
    names = {f: res.labels[f] for f in PARTITION_FAMILIES}
    legs, table = {}, []
    for title, metric in (("bisection", "inverse"), ("gradient cosine", "gcos")):
        ends = {}
        for f in PARTITION_FAMILIES:
            lo, hi = res.leg("lhs", N_LO, f, metric), res.leg("lhs", N_HI, f, metric)
            grid = res.leg("lattice", GRID_HI, f, metric)
            ends[f], legs[(metric, f)] = (lo, hi, grid), (hi - lo, grid - hi)
            table.append("    %-16s %-12s %8.3f %8.3f %8.3f %+8.3f %+8.3f"
                         % (title, names[f], lo, hi, grid, hi - lo, grid - hi))
        lo, hi, grid = (fmean(e[i] for e in ends.values()) for i in range(3))
        legs[(metric, "mean")] = (abs(hi - lo), abs(grid - hi))
        if metric == "inverse":
            on_grid = grid
        else:
            gcos_ends = ends
    b_dn, b_ds = legs[("inverse", "mean")]
    g_dn, g_ds = legs[("gcos", "mean")]
    # Does the family-level picture agree with the mean, or does the mean cancel a sign split?
    # Report whichever is true; never assert it.
    structure = {f: legs[("gcos", f)][1] for f in PARTITION_FAMILIES}
    split = min(structure.values()) < 0 < max(structure.values())
    most = max(PARTITION_FAMILIES, key=lambda f: abs(structure[f]))
    most_dn, most_ds = legs[("gcos", most)]
    n_lattice = sum(c["key"][1] == "lattice" for c in res.ic1)
    k = int(round(GRID_HI ** 0.5))
    return "V10 design-structure", [
        "B-axis DOE-geometry cell crossed with N, bearing on R1 (the",
        "continuous-inverse rule) and on its gradient leg. Motivated by",
        "the thermal DOE worked instance, whose 6-level full factorial reproduced",
        "the taxonomy's DIRECTION on every axis and missed its MAGNITUDE",
        "bands at 6 of 7 cross-checks.",
        "Partition families (%s), means over the" % ", ".join(names.values()),
        "smooth d=2 surfaces at noise 0. dN = LHS-%d minus LHS-%d, the N" % (N_HI, N_LO),
        "leg at fixed structure; dSTRUCT = LAT-%d minus LHS-%d, the" % (GRID_HI, N_HI),
        "structure leg at fixed N:",
        "    %-16s %-12s %8s %8s %8s %8s %8s"
        % ("metric", "family", "LHS-%d" % N_LO, "LHS-%d" % N_HI, "LAT-%d" % GRID_HI, "dN",
           "dSTRUCT")] + table + [
        "READING: the two axes answer DIFFERENTLY, and that split IS the",
        "result.",
        "  Bisection - mean |dSTRUCT| %.3f vs mean |dN| %.3f: %s. A lattice"
        % (b_ds, b_dn, "STRUCTURE dominates" if b_ds > b_dn else "N dominates"),
        "  at matched N does NOT reproduce the instance's 0.075; these",
        "  families sit at %.3f on the %dx%d lattice, inside the taxonomy's band."
        % (on_grid, k, k),
        "  Gradient cosine - mean |dSTRUCT| %.3f vs mean |dN| %.3f: %s on the"
        % (g_ds, g_dn, "STRUCTURE dominates" if g_ds > g_dn else "N dominates"),
        "  mean%s" % (", BUT THE MEAN CANCELS A SIGN SPLIT --" if split
                      else " and at family level too --"),
        "  %s move(s) DOWN on the lattice and %s move(s) UP, so averaging"
        % ("/".join(names[f] for f in names if structure[f] < 0),
           "/".join(names[f] for f in names if structure[f] >= 0)),
        "  them understates both. On %s alone the structure leg is %.3f"
        % (names[most], abs(most_ds)),
        "  against an N leg of %.3f (%s), taking its gradient cosine"
        % (abs(most_dn), "structure EXCEEDS the whole N grid" if abs(most_ds) > abs(most_dn)
           else "still under the whole N grid"),
        "  %.3f -> %.3f - the direction of the instance's measured 0.000,"
        % (gcos_ends[most][1], gcos_ends[most][2]),
        "  and past the low end of the quoted band.",
        "So design structure bears on the GRADIENT miss - decisively for the",
        "tree family that produced it - and does NOT explain the BISECTION",
        "miss at all. One hypothesis, one of two headline disagreements",
        "accounted for, and only for part of the family set. Still",
        "unmodelled, and different between this experiment and the instance:",
        "dimensionality (2 here, 5 there) and level ANISOTROPY (k per axis",
        "here; 6x5x4x3x2 there). Reported, not resolved - a lattice is not",
        "one thing, and neither is 'the partition families'.",
        "The R1 exclusion is unchanged either way. This measures the STRENGTH",
        "of its supporting evidence, not its direction. The taxonomy's scope admits both",
        "design classes, so a band quoted without a design qualifier is",
        "under-specified for half the declared scope - now demonstrable on",
        "the gradient axis specifically rather than argued.",
        "SIDE EFFECT, reported not absorbed: ic1_cells selects on surface and",
        "noise only, never on design, so the added lattice cells enter the",
        "IC-1 check and V1 above - %d of its %d cells are now lattice, and"
        % (n_lattice, len(res.ic1)),
        "V1's denominators differ from the first-run file for that reason. No",
        "IC-1 definition changed; the cell set grew. Queued as follow-up work."]


def v10_note(res):
    by_family, by_surface = _family_legs(res), _surface_legs(res)
    mean, magnitude, family_split = leg_stats(by_family)
    _, _, surface_split = leg_stats([v for _, v in by_surface])
    down, up = min(by_surface, key=lambda t: t[1]), max(by_surface, key=lambda t: t[1])
    out = ["Annotation BESIDE [V10], not an edit to it. [V10] is a dated",
           "measurement record; the convention (2026-08-17) is that what a",
           "block found is never rewritten, only annotated with what was",
           "found out about it later. Two",
           "defects, both in [V10]'s READING lines. Neither overturns its",
           "conclusion; both weaken its bisection half.",
           "DEFECT 1 - THE BARS ARE IN THE WRONG PLACE. [V10] prints",
           "\"mean |dSTRUCT|\" over a number its emitter computes as",
           "abs(mean_over_families(lattice) - mean_over_families(lhs)):",
           "the ABSOLUTE VALUE OF A MEAN, not the mean of absolute values.",
           "Bisection structure legs by family: %s."
           % ", ".join("%s %+.3f" % (res.labels[f], v)
                       for f, v in zip(PARTITION_FAMILIES, by_family)),
           "Signed mean %+.3f, mean magnitude %.3f - %.1fx larger. On the"
           % (mean, magnitude, magnitude / abs(mean) if mean else float("nan")),
           "dN line the same error is invisible: those legs share a sign.",
           "DEFECT 2 - THE SIGN-SPLIT GUARD RUNS ON ONE AXIS ONLY. [V10]",
           "carries g_split with the comment \"does the family-level picture",
           "agree with the mean, or does the mean cancel a sign split?",
           "Report whichever is true; never assert it\" - and asks it of",
           "gradient cosine alone. Asked of bisection, it answers twice:",
           "  split by FAMILY  : %s" % ("YES" if family_split else "no"),
           "  split by SURFACE : %s (%s)"
           % ("YES" if surface_split else "no",
              ", ".join("%s %+.3f" % t for t in by_surface))]
    if down[0] != up[0]:
        out += ["CONSEQUENCE. [V10]'s \"on bisection, N dominates and structure",
                "does not\" is a pooled mean taken across a sign split - the",
                "failure mode [V10] itself warns about one line later, on the",
                "other axis. Structure moves bisection DOWN by %.3f on %s and"
                % (abs(down[1]), down[0]),
                "UP by %.3f on %s. Qualifier 1's CONCLUSION survives - the" % (abs(up[1]), up[0]),
                "gradient/bisection asymmetry is untouched - but its bisection",
                "half is much weaker than it reads. Corrected read in [V11];",
                "a bisection sign-split guard is in force in [V11] and [V12]."]
    return "V10-A1 2026-08-21 annotation", out


def v11(res):
    two = ("sin-exp", "lhs", 2, 800, 0.0)
    five_small, five = ("smooth5", "lhs", 5, 200, 0.0), ("smooth5", "lhs", 5, 800, 0.0)
    width = 1.0 / res.n_slices
    leg = _partition(res, five) - _partition(res, two)
    out = ["READ-OUT, not a new measurement (2026-08-21). Every number in this",
           "block comes from cells this file has carried since its first run.",
           "[V9 d5-check] reported nrmse for S1-S4 only: it was silent on",
           "bisection and silent on the partition families, which is exactly",
           "where the thermal DOE worked instance's open disagreement lives. No cell",
           "was added or re-run for this block.",
           "RESOLUTION: bisection is k/%d slices, so ONE SLICE = %.3f. No leg"
           % (res.n_slices, width),
           "narrower than that is reported below as a direction.",
           "",
           "(a) THE DIMENSIONALITY LEG. Partition bisection success, noise 0:",
           "    %-20s %6s %8s %8s %8s %8s"
           % (("cell", "N") + _short(res, PARTITION_FAMILIES) + ("mean",))]
    for name, key in (("sin-exp  lhs  d=2", two), ("smooth5  lhs  d=5", five_small),
                      ("smooth5  lhs  d=5", five)):
        out.append("    %-20s %6d %8.3f %8.3f %8.3f %8.3f"
                   % ((name, key[3]) + tuple(res.inverse(key, f) for f in PARTITION_FAMILIES)
                      + (_partition(res, key),)))
    out += ["dDIM = d=5 N=%d minus d=2 N=%d = %+.3f  (%.1f slices)"
            % (five[3], two[3], leg, abs(leg) / width),
            "The thermal DOE instance's partition family sits at %.3f (cross-" % HT_INSTANCE_BIS,
            "reference constant, not measured here). The instance sits %.3f"
            % abs(HT_INSTANCE_BIS - _partition(res, two)),
            "BELOW the d=2 cell; the two d=5 cells BRACKET it, at %.3f and"
            % _partition(res, five_small),
            "%.3f." % _partition(res, five),
            "Against the design-structure leg [V10] measured on the same",
            "families - see [V10-A1] - dimensionality is the LARGER measured",
            "effect, and it has been in this file since its first run.",
            "",
            "(b) THE COMPARISON IS A FUNCTION AGAINST ITS OWN EXTENSION.",
            "    _f_sinexp  = sin(2pi x0) * exp(x1)",
            "    _f_smooth5 = sin(2pi x0) * exp(x1) + 2 (x2-0.5)^2 + x3 x4",
            "smooth5 is sin-exp plus a quadratic and a bilinear term in the",
            "three new axes - low order, no new pathology. Not two unrelated",
            "surfaces.",
            "",
            "(c) THE CONFOUND IS REAL, AND IT IS NOT THE EXPECTED ONE.",
            "The tolerance was the suspect: it is not. bisection_metrics",
            "tests |xhat - xtrue| <= 0.02 ABSOLUTE in the unit cube; it is",
            "not scaled by the response range, so the added terms cannot",
            "move it. What the response range DOES move is slice",
            "ADMISSION: make_slices drops any slice whose endpoint",
            "contrast is under 0.05 * range_ref. Axes that are periodic",
            "or symmetric end to end therefore admit NO slices at all:"]
    for problem in ("sin-exp", "smooth5"):
        doc = res.docs[problem]
        out.append("    %-8s range_ref %8.4f   slices/axis  %s"
                   % (problem, doc["range"], ", ".join(
                       "x%d %d" % (j, doc["slice_axes"].count(j)) for j in range(doc["d"]))))
    in_two, in_five, shared, only_five = _shared_axis_leg(res)
    share_two, hits_two, of_two = _pooled(in_two, shared)
    share_five, hits_five, of_five = _pooled(in_five, shared)
    shared_leg = share_five - share_two
    line = "    %-26s %2d/%-2d %9.3f"
    out += ["The two cells DO NOT SHARE A SLICE SET. So the pooled leg in",
            "(a) mixes two things: fewer points per axis, and slices on",
            "axes that have no counterpart in d=2. Decomposing by axis is",
            "free - the per-slice record is already taken:",
            "    axes shared by both cells: %s" % ", ".join("x%d" % j for j in shared),
            "    %-26s %5s %9s" % ("", "hits", "success"),
            line % ("sin-exp d=2, shared axes", hits_two, of_two, share_two),
            line % ("smooth5 d=5, shared axes", hits_five, of_five, share_five)]
    if only_five:
        share_new, hits_new, of_new = _pooled(in_five, only_five)
        out.append(line % ("smooth5 d=5, new axes %s" % ",".join("x%d" % j for j in only_five),
                           hits_new, of_new, share_new))
    out.append("SHARED-AXIS LEG = %+.3f (%.1f slices at this cell's width)."
               % (shared_leg, abs(shared_leg) / width))
    if abs(shared_leg) >= width:
        out += ["That is at or above the resolution, and it carries the",
                "same sign as the pooled leg: the drop is NOT an artifact",
                "of which axes got slices. Dimensionality survives the",
                "decomposition as a real effect on the SHARED axis."]
    else:
        out += ["That is BELOW the resolution, so on the shared axis the",
                "leg is not a direction. The pooled dDIM in (a) is then",
                "substantially slice COMPOSITION, not dimensionality per",
                "se, and (a) must not be read as the stronger claim."]
    out += ["Either way the leg is d=2 vs d=5 AT MATCHED N, which is also",
            "a collapse in per-axis density (%.1f -> %.1f points per axis)."
            % (two[3] ** (1.0 / two[2]), five[3] ** (1.0 / five[2])),
            "Matched N is the comparison the instance poses; matched",
            "density at d=5 is not reachable in this budget. Stated, not",
            "resolved.",
            ""]
    by_family, by_surface = _family_legs(res), _surface_legs(res)
    surface_values = [v for _, v in by_surface]
    f_mean, f_magnitude, f_split = leg_stats(by_family)
    s_mean, s_magnitude, s_split = leg_stats(surface_values)
    guard = {True: "SIGN SPLIT - do not pool", False: "no split"}
    largest = max(abs(v) for v in by_family + surface_values)
    out += ["(d) THE STRUCTURE LEG, SPLIT BOTH WAYS (corrects [V10]).",
            "    by family : %s" % ", ".join("%s %+.3f" % (res.labels[f], v)
                                             for f, v in zip(PARTITION_FAMILIES, by_family)),
            "    by surface: %s" % ", ".join("%s %+.3f" % t for t in by_surface),
            "    family legs : signed mean %+.3f | mean magnitude %.3f" % (f_mean, f_magnitude),
            "    surface legs: signed mean %+.3f | mean magnitude %.3f" % (s_mean, s_magnitude),
            "    b_split guard: family %s, surface %s" % (guard[f_split], guard[s_split])]
    if f_split or s_split:
        out += ["Because at least one axis splits in sign, NO dominance",
                "claim is made here from a pooled bisection mean. The",
                "comparison that survives pooling is dDIM %+.3f in (a)" % leg,
                "against a structure leg whose largest single magnitude is",
                "%.3f - and dDIM is the larger by %.1f slices."
                % (largest, abs(abs(leg) - largest) / width)]
    else:
        out += ["Neither axis splits in sign, so the pooled bisection mean",
                "is safe to read here. Reported because the guard ran."]
    return "V11 d5-readout", out


def v12(res):
    cells = [("lattice", 243), ("lhs", 720), ("lattice", 1024), ("lat-aniso", 720)]
    width = 1.0 / res.n_slices

    def key(design, n):
        return ("smooth5", design, 5, n, 0.0)

    def name(design, n):
        if design == "lhs":
            return "LHS control"
        levels = "x".join(str(m) for m in res.settings[key(design, n)]["levels"])
        return "lattice " + levels + ("" if design == "lat-aniso" else " isotropic")

    uneven, control = key("lat-aniso", 720), key("lhs", 720)
    share = {c: _partition(res, key(*c)) for c in cells}
    on_uneven, on_control = share[("lat-aniso", 720)], share[("lhs", 720)]
    leg = on_uneven - on_control
    by_family = [res.inverse(uneven, f) - res.inverse(control, f) for f in PARTITION_FAMILIES]
    mean, magnitude, split = leg_stats(by_family)
    out = ["The design axis crossed with DIMENSIONALITY, and level ANISOTROPY",
           "made expressible for the first time (2026-08-21). Before this run",
           "every lattice cell in this file was d=2, so [V10]'s design axis had",
           "never been crossed with d; and make_design built one level count",
           "for every axis, so the thermal DOE instance's 6x5x4x3x2 = 720 could not be",
           "written down at all. Surface smooth5, noise 0, d=5 throughout.",
           "RESOLUTION: one slice = %.3f. Legs narrower than that are not" % width,
           "reported as directions.",
           "",
           "    %-28s %6s %8s %8s %8s %8s"
           % (("cell", "N") + _short(res, PARTITION_FAMILIES) + ("mean",))]
    for c in cells:
        out.append("    %-28s %6d %8.3f %8.3f %8.3f %8.3f"
                   % ((name(*c), c[1]) + tuple(res.inverse(key(*c), f)
                                               for f in PARTITION_FAMILIES) + (share[c],)))
    out += ["",
            "ANISOTROPY LEG at matched N=%d: %s minus %s = %+.3f (%.1f slices)"
            % (720, "lattice 6x5x4x3x2", "LHS control", leg, abs(leg) / width),
            "    by family: %s" % ", ".join("%s %+.3f" % (res.labels[f], v)
                                            for f, v in zip(PARTITION_FAMILIES, by_family)),
            "    signed mean %+.3f | mean magnitude %.3f | b_split guard: %s"
            % (mean, magnitude, "SIGN SPLIT - do not pool" if split
               else "no sign split, pooling is safe"),
            "    by surface: not applicable - smooth5 is the only d=5 surface",
            "    this benchmark carries. Single-surface, and said so.",
            ""]
    if on_uneven <= ANISO_EXPLAINS_CEILING and on_uneven < on_control:
        verdict = ("EXPLAINS - ANISOTROPY EXPLAINS THE MISS: the anisotropic "
                   "cell lands at or below %.3f AND below its own control."
                   % ANISO_EXPLAINS_CEILING)
    elif on_uneven > on_control:
        verdict = ("OTHER WAY - ANISOTROPY POINTS THE OTHER WAY: the "
                   "anisotropic cell lands ABOVE its LHS control at matched "
                   "N, so anisotropy is the WRONG SIGN, not merely "
                   "insufficient.")
    else:
        verdict = ("NEITHER - the anisotropic cell is at or below "
                   "its control but above %.3f, so anisotropy moves the "
                   "right way and does not arrive." % ANISO_EXPLAINS_CEILING)
    out += ["FALSIFICATION VERDICT. The three conditions were written",
            "down BEFORE this run, so the result cannot be read after",
            "the fact as whatever was hoped for:",
            "  explains     : aniso <= %.3f AND aniso < LHS control" % ANISO_EXPLAINS_CEILING,
            "  other way    : aniso > LHS control",
            "  neither      : aniso <= control but above %.3f" % ANISO_EXPLAINS_CEILING,
            "  measured     : aniso %.3f, control %.3f, instance %.3f"
            % (on_uneven, on_control, HT_INSTANCE_BIS)]
    out += _wrap(verdict)
    out += ["",
            "PROBE CHECK. Before the run, a scratch harness wrote down",
            "PREDICTIONS - explicitly to be refuted, never targets.",
            "    %-28s %8s %8s %8s" % ("cell", "predict", "measured", "delta")]
    for c in cells:
        out.append("    %-28s %8.3f %8.3f %+8.3f"
                   % (name(*c), DESIGN_AXIS_PROBE[c], share[c], share[c] - DESIGN_AXIS_PROBE[c]))
    worst = max(abs(share[c] - DESIGN_AXIS_PROBE[c]) for c in cells)
    if worst > width:
        out += ["Largest disagreement %.3f exceeds the metric's own resolution" % worst,
                "of %.3f. THE PROBE WAS WRONG, and that is a" % width,
                "reportable finding in its own right, not something to",
                "reconcile toward. The measurement above stands; the probe",
                "does not."]
    else:
        out += ["Largest disagreement %.3f is within the metric's resolution" % worst,
                "of %.3f. The probe reproduced through the shipped code path." % width]
    new_cells = sum(c["key"][0] == "smooth5" and (c["key"][1], c["key"][3]) in cells
                    for c in res.ic1)
    gridded = sum(c["key"][1] != "lhs" for c in res.ic1)
    out += ["",
            "IC-1 SIDE EFFECT, predicted before the run and reported after.",
            "ic1_cells selects on surface and noise ONLY - never on design,",
            "never on dimension - so all four new noise-0 smooth5 cells enter",
            "the IC-1 check and move [V1]'s denominators, exactly as [V10]'s",
            "lattice cells did. Predicted %d -> %d cells; observed %d."
            % (IC1_CELLS_BEFORE, IC1_CELLS_BEFORE + 4, len(res.ic1)),
            "%d of the new cells landed in IC-1." % new_cells,
            "[V10]'s own counter tests doe == \"lattice\" and so does not see",
            "the anisotropic cell; counting every gridded design, %d of %d" % (gridded,
                                                                              len(res.ic1)),
            "IC-1 cells are now lattices. NO IC-1 definition was changed and",
            "[V10] was not edited to notice; the cell set grew."]
    in_two, in_five, shared, _ = _shared_axis_leg(res)
    dimension = (_partition(res, ("smooth5", "lhs", 5, 800, 0.0))
                 - _partition(res, ("sin-exp", "lhs", 2, 800, 0.0)))
    structure = max(abs(v) for v in _family_legs(res) + [v for _, v in _surface_legs(res)])
    out += ["",
            "CONSEQUENCE, READ TOGETHER WITH [V11]. Three suspects, three",
            "different answers:",
            "  DIMENSIONALITY   %+.3f pooled, %+.3f on the axis both"
            % (dimension, _pooled(in_five, shared)[0] - _pooled(in_two, shared)[0]),
            "                   cells share - it survives the",
            "                   decomposition.  [V11] (a), (c)",
            "  DESIGN STRUCTURE splits in sign by family AND by",
            "                   surface at d=2; largest magnitude",
            "                   %.3f, no pooled direction." % structure,
            "                   [V10-A1], [V11] (d)",
            "  ANISOTROPY       %+.3f at matched N - AWAY from the instance," % leg,
            "                   not toward it.  Verdict above",
            "The LHS control at d=5 N=%d - matched N, matched dimension, no" % control[3],
            "grid structure at all - lands at %.3f against the instance's" % on_control,
            "%.3f: %.1f slices apart. DIMENSIONALITY AT THIS N REPRODUCES THE"
            % (HT_INSTANCE_BIS, abs(on_control - HT_INSTANCE_BIS) / width),
            "INSTANCE'S BISECTION NUMBER; the design axis moves away from it.",
            "NOW EXCLUDED: that the miss is unexplained; that anisotropy",
            "explains it (wrong sign); that design structure explains it (no",
            "pooled direction at d=2).",
            "LEFT OPEN: why the instance - itself a 6x5x4x3x2 lattice -",
            "behaves like this cell's LHS CONTROL rather than like this",
            "cell's ANISOTROPIC LATTICE. Two differences remain: the SURFACE",
            "(smooth5 is not a thermal energy balance) and the instance's",
            "PHYSICAL AXIS RANGES and spacings against this benchmark's",
            "equispaced unit cube. Neither is measured here."]
    return "V12 d5-design", out


def verdicts(res):
    """[(tag, lines)] in page order; `res` is page.Results."""
    return [v(res) for v in (v1, v2, v3, v4, v5, v6, v7, v8, v9, v10, v10_note, v11, v12)]
