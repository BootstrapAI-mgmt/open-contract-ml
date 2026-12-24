"""The page on error bands, results/bands.txt, written from its three tables alone."""

from __future__ import annotations

from . import draws
from .draws import mean

PROBLEMS = ("quad-int-bands", "sin-exp-bands", "kinked-bands")

#: The kinds of noise, by what a setting has at x0 = 0 and at x0 = 1.
KINDS = (("none", lambda low, high: high == 0), ("even", lambda low, high: low == high > 0),
         ("growing", lambda low, high: low < high))

HOW_TO_READ = """HOW TO READ THIS
  inside  : the share of the new observations that lie in the band, mean of the training draws; a
            90 % band is meant to hold 0.9 of them. lowest and highest: the single draws.
            x0<1/4 and x0>3/4: the same, over the new points in the first and in the last quarter of
            x0. Where the noise grows, the first is the quiet quarter and the last the loud one.
  width   : the mean width of the band, in % of the output range
  score   : the interval score, in % of the output range: the width, and 20 times the distance by
            which an observation misses the band. It charges for a wide band and for misses alike;
            lower is better.
  nrmse   : the error of the prediction itself against the true function, over the output range
  An observation that misses a band by less than one part in 1e9 of the range is counted as inside.
  Noise is added to the training values and to the new observations alike, with the same standard
  deviation at the same x0. Every family of a draw gets the same training data and is judged on the
  same new observations.
  S1's band is the classical prediction interval of a least-squares fit, S3's the middle of its own
  predictive distribution, and S6Q's the quantiles of the training outputs that share leaves with
  the query. S1 and S3 take the noise to be the same everywhere; S6Q lets it differ from leaf to
  leaf."""


def _rows(settings, labels):
    out = []
    for setting, families in settings.items():
        out += ["--- %s ---" % draws.in_words(setting),
                "  %-16s%8s%8s%9s%8s%8s%8s%8s%9s" % ("family", "inside", "lowest", "highest", "x0<1/4",
                                                     "x0>3/4", "width", "score", "nrmse")]
        for family, rows in families.items():
            inside = [r["coverage"] for r in rows]
            out.append("  %-16s%8.3f%8.3f%9.3f%8.3f%8.3f%8.2f%8.2f%9.4f" % (
                labels[family], mean(rows, "coverage"), min(inside), max(inside),
                mean(rows, "coverage_low_x0"), mean(rows, "coverage_high_x0"),
                100 * mean(rows, "width"), 100 * mean(rows, "score"), mean(rows, "nrmse")))
        out.append("")
    return out


def _by_noise(settings, labels):
    out = draws.title("THE SAME BY KIND OF NOISE: the lowest and the highest of the settings' means")
    columns = (("inside", "coverage", 1), ("x0<1/4", "coverage_low_x0", 1),
               ("x0>3/4", "coverage_high_x0", 1), ("width", "width", 100), ("score", "score", 100))
    out.append("  %-16s%-8s" % ("family", "noise") + "".join(c[0].rjust(17) for c in columns))
    for family, label in labels.items():
        for kind, belongs in KINDS:
            line = "  %-16s%-8s" % (label, kind)
            for _, column, unit in columns:
                values = [unit * mean(families[family], column) for setting, families in settings.items()
                          if belongs(*setting[2:])]
                form = "%.3f to %.3f" if unit == 1 else "%.2f to %.2f"
                line += (form % (min(values), max(values))).rjust(17)
            out.append(line)
    return out + [""]


def what_came_out(settings, labels):
    """The results in sentences, every number and count of them taken from the rows."""
    def of(family, column, chosen):
        values = {s: mean(settings[s][family], column) for s in chosen}
        low, high = min(values, key=values.get), max(values, key=values.get)
        return values, low, high

    def share(value):
        return "%.1f %%" % (100 * value)

    out, everywhere = [], list(settings)
    growing = [s for s in settings if s[2] < s[3]]
    for family, label in labels.items():
        inside, low, high = of(family, "coverage", everywhere)
        loud, least, most = of(family, "coverage_high_x0", growing)
        out.append("%s's band holds %s of the new observations at its lowest setting (%s) and %s at "
                   "its highest. Where the noise grows, it holds %s to %s of those in the loud quarter. "
                   "Each is the mean of the draws." % (
                       label, share(inside[low]), draws.in_words(low), share(inside[high]),
                       share(loud[least]), share(loud[most])))
    for one, other in (("S3", "S6Q"), ("S1", "S3")):
        narrow, better = (
            [s for s in settings if mean(settings[s][one], column) < mean(settings[s][other], column)]
            for column in ("width", "score"))
        out.append("%s's band is narrower than %s's at %d of the %d settings and has the lower interval "
                   "score at %d%s." % (labels[one], labels[other], len(narrow), len(settings),
                                       len(better), draws.where(settings, better)))
    spread = {(s, f): (min(r["coverage"] for r in rows), max(r["coverage"] for r in rows))
              for s, families in settings.items() for f, rows in families.items()}
    (s, f), (low, high) = max(spread.items(), key=lambda t: t[1][1] - t[1][0])
    out.append("One training draw says little: at %s, %s's band held %s of the observations in one draw "
               "and %s in another." % (draws.in_words(s), labels[f], share(low), share(high)))
    return out


def render(docs):
    """results/bands.txt, from its three tables ({problem: table})."""
    settings, first = draws.by_setting(docs, PROBLEMS), docs[PROBLEMS[0]]
    per_draw = len({r["seed"] for r in first["rows"]})
    out = draws.head(
        docs, PROBLEMS, "ERROR BANDS - does the band a family gives of itself hold what comes next?",
        "central %g %% bands | %d settings of three functions | %d training draws each, Latin hypercubes"
        % (100 * first["level"], len(settings), per_draw),
        "| %d new observations a draw" % first["n_test"])
    out += _rows(settings, first["families"]) + _by_noise(settings, first["families"])
    out += draws.title("WHAT CAME OUT") + draws.wrapped(what_came_out(settings, first["families"])) + [""]
    return "\n".join(out + HOW_TO_READ.splitlines()) + "\n"
