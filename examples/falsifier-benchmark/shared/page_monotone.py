"""The page on directions, results/monotone.txt, written from its three tables alone."""

from __future__ import annotations

from . import draws
from .draws import mean
from .tables import FLOOR

PROBLEMS = ("linear-monotone", "quad-int-monotone", "step-monotone")

HOW_TO_READ = """HOW TO READ THIS
  wrong way   : along a line through the inputs on which one input goes from 0 to 1, how far the
                prediction travels against the direction of the true function, in %% of the output
                range; mean over %(n_sweeps)d such lines and the training draws
  worst line  : the most any one line of any draw travels the wrong way, in %% of the range
  least slope : S1 only: the smallest slope of the fitted quadratic over the whole square, counted in
                the right direction, in ranges per unit of the input, least of the draws. A slope of a
                quadratic is linear in the inputs, so it is smallest at a corner: where the least one
                is not below 0, the prediction goes the right way everywhere, not only on the lines.
  nrmse       : the error against the true function at 2,000 random points, over the output range,
                mean of the draws
  config      : the configurations five-fold cross-validation picked, one per draw
  A travel of less than one part in 1e9 of the range is rounding and counts as none.
  Every family of a draw gets the same training data, and a configuration is picked for each as in
  the main tables. Only S6m is also told the direction: scikit-learn grows each of its trees so that
  the prediction never goes against it. S6m is S6b with nothing else changed."""


def _direction(function, direction):
    return "%s (%s)" % (function, ", ".join("%s with x%d" % ("rises" if d > 0 else "falls", i)
                                            for i, d in enumerate(direction)))


def goes_wrong(rows):
    """Does a prediction go the wrong way by more than rounding on any line of any draw?"""
    return max(r["worst_sweep"] for r in rows) > FLOOR


def _picks(rows):
    names = [r["config"] for r in rows]
    return ", ".join("%s x%d" % (name, names.count(name)) for name in dict.fromkeys(names))


def _rows(settings, docs, labels):
    direction = {docs[p]["function_of"]: docs[p]["direction"] for p in PROBLEMS}
    out = []
    for setting, families in settings.items():
        where = _direction(setting[0], direction[setting[0]])
        out += ["--- %s ---" % draws.in_words((where, *setting[1:])),
                "  %-16s%8s%11s%12s%13s  %s" % ("family", "nrmse", "wrong way", "worst line",
                                                "least slope", "config")]
        for family, rows in families.items():
            slopes = [round(r["least_slope"], 3) + 0.0 for r in rows if r["least_slope"] is not None]
            out.append("  %-16s%8.4f%11.3f%12.3f%13s  %s" % (
                labels[family], mean(rows, "nrmse"), 100 * mean(rows, "wrong_way"),
                100 * max(r["worst_sweep"] for r in rows),
                "%.3f" % min(slopes) if slopes else "--", _picks(rows)))
        out.append("")
    return out


def _summary(settings, labels):
    out = draws.title("WRONG-WAY TRAVEL BY FAMILY AND SETTING, in % of the output range, mean of the draws",
                      "and at how many settings it is more than rounding on any line of any draw")
    keys = list(settings)
    for name, texts in (("function", [s[0] for s in keys]), ("N", ["%d" % s[1] for s in keys]),
                        ("noise", ["%g %%" % (100 * s[2]) for s in keys])):
        out.append("  %-16s" % name + "".join(t.rjust(9) for t in texts))
    for family, label in labels.items():
        line = "  %-16s" % label + "".join(
            ("%.3f" % (100 * mean(settings[s][family], "wrong_way"))).rjust(9) for s in keys)
        count = sum(goes_wrong(settings[s][family]) for s in keys)
        out.append(line + ("%d of %d" % (count, len(keys))).rjust(9))
    return out + [""]


def what_came_out(settings, labels):
    """The results in sentences, every number and count of them taken from the rows."""
    keys, out = list(settings), []
    wrong = {f: [s for s in keys if goes_wrong(settings[s][f])] for f in labels}
    kept = [labels[f] for f in labels if not wrong[f]]
    out.append("%s the direction at all %d settings, on every line of every draw." % (
        " and ".join(kept) + (" keep" if len(kept) > 1 else " keeps") if kept else "No family keeps",
        len(keys)))
    others = ["%s at %d" % (labels[f], len(wrong[f])) for f in labels if wrong[f]]
    if others:
        out.append("The other families go the wrong way somewhere: %s of the %d settings." % (
            ", ".join(others), len(keys)))
    fits = [r for s in keys for r in settings[s]["S1"]]
    proved = sum(r["least_slope"] >= -FLOOR for r in fits)
    out.append("The slopes of the fitted quadratic, %s, at the corners show that it keeps the direction "
               "over the whole square in %d of its %d fits." % (labels["S1"], proved, len(fits)))
    error = {f: {s: mean(settings[s][f], "nrmse") for s in keys} for f in ("S1", "S6b", "S6m")}
    lower = {f: [s for s in keys if error["S6m"][s] < error[f][s]] for f in ("S6b", "S1")}
    out.append("%s has a lower error than %s at %d of the %d settings%s, and than %s at %d%s." % (
        labels["S6m"], labels["S6b"], len(lower["S6b"]), len(keys), draws.where(keys, lower["S6b"]),
        labels["S1"], len(lower["S1"]), draws.where(keys, lower["S1"])))
    return out


def render(docs):
    """results/monotone.txt, from its three tables ({problem: table})."""
    settings, first = draws.by_setting(docs, PROBLEMS), docs[PROBLEMS[0]]
    per_draw = len({r["seed"] for r in first["rows"]})
    out = draws.head(
        docs, PROBLEMS, "DIRECTIONS - where the true function only rises, or only falls, does the prediction?",
        "%d settings of three functions | %d training draws each, Latin hypercubes | %d lines of %d points,"
        % (len(settings), per_draw, first["n_sweeps"], first["n_points"]),
        "%d along each input" % (first["n_sweeps"] // first["d"]))
    out += _rows(settings, docs, first["families"]) + _summary(settings, first["families"])
    out += draws.title("WHAT CAME OUT") + draws.wrapped(what_came_out(settings, first["families"])) + [""]
    return "\n".join(out + (HOW_TO_READ % first).splitlines()) + "\n"
