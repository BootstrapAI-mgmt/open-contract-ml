"""The falsifier benchmark: families of scalar surrogates on small analytic problems.

    python falsifier_benchmark.py                    run every problem, write its table and page
    python falsifier_benchmark.py --problem kinked   the same for one problem (or several)
    python falsifier_benchmark.py --short            run the short settings, compare, write nothing
    python falsifier_benchmark.py --compare          run everything, compare, write nothing
    python falsifier_benchmark.py --check            no run: are tables and pages in order?

Each problem is one module in problems/ and one table in results/. This file chooses the problems,
runs them on two threads and writes or compares what comes out; what a family, a metric or a
design is lives in shared/. README.md explains the tables, the tolerance and how to add a problem.
"""

from __future__ import annotations

import argparse
import datetime
import importlib
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
#: Files here that no number depends on. The pages in results/ are the others.
DOCUMENTS = ("README.md", "Run-Falsifier.bat", "falsifier_results.txt")

if str(HERE) not in sys.path:            # so that the file can also be loaded from elsewhere
    sys.path.insert(0, str(HERE))

from shared import page, page_bands, page_monotone, tables   # noqa: E402  (standard library only)

#: The pages in results/ that are written from several tables. Any other table has a page of its own.
PAGES = {"page.txt": page, "bands.txt": page_bands, "monotone.txt": page_monotone}


def note(line):
    print(line, file=sys.stderr, flush=True)


# ----------------------------------------------------------------------------
# Which problems
# ----------------------------------------------------------------------------
def problem_names():
    """Every problem there is, from the file names in problems/; nothing is imported."""
    return sorted(p.stem.replace("_", "-") for p in (HERE / "problems").glob("*.py")
                  if p.stem != "__init__")


def load_problem(name):
    module = importlib.import_module("problems." + name.replace("-", "_"))
    if module.PROBLEM.name != name:
        raise ValueError("problems/%s.py names its problem %r" % (name.replace("-", "_"),
                                                                 module.PROBLEM.name))
    return module.PROBLEM


def touched(paths, names):
    """The problems a change to `paths` (relative to this folder) can move the numbers of.

    A problem's module and its table touch that problem, and the module also every problem that uses
    its function: those have its name and a hyphen in front. A document, the launcher or a page
    touches none. Any other file touches all of them, a data file too: it is shared, or it chooses
    and compares the rest.
    """
    out = set()
    for path in map(Path, paths):
        name = path.stem.replace("_", "-")
        own = path.as_posix() in ("problems/%s.py" % path.stem, "results/%s.json" % path.stem)
        a_page = path.as_posix() == "results/%s.txt" % path.stem
        if own and name in names:
            out.add(name)
            if path.suffix == ".py":
                out.update(n for n in names if n.startswith(name + "-"))
        elif not a_page and path.as_posix() not in DOCUMENTS:
            out.update(names)
    return sorted(out)


def changed_paths(ref):
    """Files here that differ from the merge base with `ref`, committed or not. A git command that
    fails stops the run: an unreadable change is not an empty one."""
    def git(*args):
        done = subprocess.run(["git", "-C", str(HERE), *args], capture_output=True, text=True)
        if done.returncode:
            raise SystemExit("git %s: %s" % (" ".join(args), done.stderr.strip()))
        return done.stdout.split("\n")

    base = git("merge-base", ref, "HEAD")[0]
    paths = git("diff", "--name-only", "--relative", base, "--", ".")
    paths += git("ls-files", "--others", "--exclude-standard", "--", ".")
    return [p for p in paths if p]


# ----------------------------------------------------------------------------
# Running, writing, comparing
# ----------------------------------------------------------------------------
def environment(threads, seconds):
    import numpy
    import scipy
    import sklearn
    return {"date": datetime.date.today().isoformat(), "python": platform.python_version(),
            "numpy": numpy.__version__, "scipy": scipy.__version__,
            "scikit-learn": sklearn.__version__, "system": platform.system(),
            "threads": threads, "seconds": round(seconds, 1)}


def run(problem, settings, threads):
    """The table of one problem at the given settings, from a fresh run."""
    t0 = time.perf_counter()
    doc = {"format": tables.FORMAT, **problem.table(settings, note)}
    doc["run"] = environment(threads, time.perf_counter() - t0)
    return doc


def with_own_page(names):
    """The problems that are on none of PAGES."""
    return [n for n in names if not any(n in module.PROBLEMS for module in PAGES.values())]


def pages(names):
    """{file name: text} of every page, from the tables in results/."""
    docs = {name: tables.read(RESULTS / (name + ".json")) for name in names}
    out = {file: module.render(docs) for file, module in PAGES.items()}
    out.update({name + ".txt": page.render_problem(docs[name]) for name in with_own_page(names)})
    return out


def write_pages(names):
    for name, text in pages(names).items():
        (RESULTS / name).write_text(text, encoding="utf-8", newline="\n")
        note("wrote results/%s" % name)


def compare(problem, settings, threads):
    """Run the settings afresh and hold them to the table. True when no value is outside."""
    table = tables.read(RESULTS / (problem.name + ".json"))
    fresh = run(problem, settings, threads)
    outside, shown = tables.differences(fresh["rows"], table["rows"], problem.platform_sensitive)
    print("%s: %d rows against results/%s.json (%s): %d values outside the tolerance or the outer "
          "limit, %d that differ and have no tolerance" % (
              problem.name, len(fresh["rows"]), problem.name, page.environment(table["run"]),
              len(outside), len(shown)))
    for library in ("numpy", "scipy", "scikit-learn"):
        if fresh["run"][library] != table["run"][library]:
            print("  other version: %s %s here, %s in the table" % (
                library, fresh["run"][library], table["run"][library]))
    several = "seed" in table["settings"][0]
    for word, entries in (("OUTSIDE", outside), ("shown", shown)):
        for ((design, n, noise, family), draw), column, old, new in entries:
            print("  %-7s %s N=%d noise=%g %s%s %s: table %s, fresh %s"
                  % (word, design, n, noise, "draw=%d " % draw if several else "", family, column,
                     _short(old), _short(new)))
    return not outside


def _short(value):
    return "%.4g" % value if isinstance(value, float) else str(value)


def check(names):
    """Problems found with the committed tables and pages; an empty list when all is in order."""
    found = []
    try:
        for name, text in pages(names).items():
            path = RESULTS / name
            if not path.is_file():
                found.append("results/%s is missing" % name)
            elif path.read_text(encoding="utf-8") != text:
                found.append("results/%s is not what the tables give; run --page" % name)
    except tables.TableError as exc:
        found.append(str(exc))
    expected = {n + ".json" for n in names} | set(PAGES) | {n + ".txt" for n in with_own_page(names)}
    found += ["results/%s belongs to no problem" % p.name for p in sorted(RESULTS.iterdir())
              if p.name not in expected]
    return found


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--problem", nargs="+", metavar="NAME", help="only these problems")
    ap.add_argument("--changed-from", metavar="REF",
                    help="only the problems touched since the merge base with this git revision")
    ap.add_argument("--threads", type=int, default=2, help="threads per fit (default 2)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--short", "--smoke", action="store_true",
                      help="run the short settings and compare them with the tables")
    mode.add_argument("--compare", action="store_true",
                      help="run every setting and compare it with the tables")
    mode.add_argument("--check", action="store_true",
                      help="check tables and pages against each other, without a run")
    mode.add_argument("--page", action="store_true", help="write the pages from the tables")
    mode.add_argument("--list", action="store_true", help="print the names of the problems")
    args = ap.parse_args(argv)

    everything = problem_names()
    names = args.problem or everything
    unknown = sorted(set(names) - set(everything))
    if unknown:
        ap.error("no such problem: %s (there are %s)" % (", ".join(unknown),
                                                         ", ".join(everything)))
    if args.changed_from:
        chosen = touched(changed_paths(args.changed_from), everything)
        names = [n for n in names if n in chosen]

    if args.list:
        print("\n".join(names))
        return 0
    if args.page:
        write_pages(everything)
        return 0
    if args.check:
        found = check(everything)
        print("\n".join(found) or "%d tables and their pages are in order" % len(everything))
        return 1 if found else 0

    if not names:
        print("the change touches no problem; nothing to run")
        return 0
    # Set before numpy and scikit-learn are imported: they size their thread pools on import.
    for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[variable] = str(args.threads)
    if args.short or args.compare:
        good = [compare(p, p.short if args.short else p.settings, args.threads)
                for p in map(load_problem, names)]
        return 0 if all(good) else 1
    for name in names:
        problem = load_problem(name)
        tables.write(RESULTS / (name + ".json"), run(problem, problem.settings, args.threads))
        note("wrote results/%s.json" % name)
    write_pages(everything)
    return 0


if __name__ == "__main__":
    sys.exit(main())
