"""What the pages on several training draws share: the rows by setting, and how a page begins.

It needs only the standard library, as the pages do.
"""

from __future__ import annotations

from statistics import fmean

from .page import BAR, environment


def by_setting(docs, problems):
    """{setting: {family: its rows, one per draw}}, in the order of the tables. A setting is
    (function, N, noise at x0 = 0, noise at x0 = 1)."""
    out = {}
    for name in problems:
        doc = docs[name]
        for r in doc["rows"]:
            setting = doc["function_of"], r["n"], r["noise"], r.get("noise_to", r["noise"])
            out.setdefault(setting, {}).setdefault(r["family"], []).append(r)
    return out


def mean(rows, column):
    return fmean(r[column] for r in rows)


def in_words(setting):
    """kinked, N=50, 5 % noise"""
    function, n, low, high = setting
    if low != high:
        noise = "noise from %g to %g %%" % (100 * low, 100 * high)
    else:
        noise = "%g %% noise" % (100 * low) if low else "no noise"
    return "%s, N=%d, %s" % (function, n, noise)


def where(settings, chosen):
    """" (quad-int 6)": the functions of the chosen settings, with how many of each; nothing where
    that is none of them or all."""
    if not 0 < len(chosen) < len(settings):
        return ""
    functions = [s[0] for s in chosen]
    return " (%s)" % ", ".join("%s %d" % (f, functions.count(f)) for f in dict.fromkeys(functions))


def title(*lines):
    return [BAR, *lines, BAR]


def head(docs, problems, *lines):
    """The first lines of a page: its title, the libraries of the runs, and where its numbers are."""
    runs = {}
    for name in problems:
        runs.setdefault(environment(docs[name]["run"]), []).append(name)
    out = title(lines[0])
    out += [env + ("" if len(runs) == 1 else " | " + ", ".join(names)) for env, names in runs.items()]
    total = sum(docs[name]["run"]["seconds"] for name in problems)
    return out + [*lines[1:], "tables: results/<problem>.json for " + ", ".join(problems) + ";",
                  "this page is written from them by falsifier_benchmark.py and holds no number they do",
                  "not. They took %.1f minutes." % (total / 60.0), ""]


def wrapped(sentences, width=92):
    """Sentences as the lines of a list, each with a dash in front."""
    out = []
    for sentence in sentences:
        line = "-"
        for word in sentence.split():
            if len(line) + 1 + len(word) > width:
                out.append(line)
                line = " "
            line += " " + word
        out.append(line)
    return out
