"""The falsifier benchmark's tables, pages and runner hold together, and its numbers repeat.

Nothing here runs the benchmark in full. The tables are held to each other, to their page, to the
page of an earlier run on another platform, and to a fresh run of the two families that take
milliseconds, and of one row each of the Gaussian process and the neural network. CI's `benchmark`
job reruns every family at the smallest settings of the problems a change touches
(`falsifier_benchmark.py --short`). The tables on error bands and on directions have a test file of
their own.

Each check is also shown to fail: on a changed digit, a deleted row, two families' rows swapped, a
changed seed, a changed function and a value just outside its tolerance.
"""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("sklearn")

REPO = Path(__file__).resolve().parents[1]
BENCH = REPO / "examples" / "falsifier-benchmark"
RESULTS = BENCH / "results"

#: The page the one-file version of the benchmark printed on Linux. It is kept as a record.
EARLIER_PAGE = BENCH / "falsifier_results.txt"
EARLIER_SHA256 = "f6c1b6cd2e7d856929ac0e63ffb0b2c924b096063d8449071f189c27d15c4f6a"

spec = importlib.util.spec_from_file_location("falsifier_benchmark", BENCH / "falsifier_benchmark.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

from shared import families, inputs, metrics, page, scalar, streams, tables, verdicts  # noqa: E402

NAMES = runner.problem_names()
PROBLEMS = {name: runner.load_problem(name) for name in NAMES}
#: The problems with one number as output. What holds for their tables alone is tested on them alone.
SCALAR = [name for name in NAMES if isinstance(PROBLEMS[name], scalar.ScalarProblem)]
TABLES = {name: tables.read(RESULTS / (name + ".json")) for name in NAMES}


@pytest.fixture
def scratch(tmp_path):
    """A copy of the benchmark's folder that a test may spoil."""
    copy_of = tmp_path / "falsifier-benchmark"
    shutil.copytree(BENCH, copy_of, ignore=shutil.ignore_patterns("__pycache__"))
    return copy_of


def run_in(folder, *args):
    return subprocess.run([sys.executable, "-B", "falsifier_benchmark.py", *args], cwd=folder,
                          capture_output=True, text=True, timeout=600)


def reseal(path, change):
    """Edit a table the way a careful hand would: change it, then give it a matching digest."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    change(doc)
    tables.write(path, doc)


# --------------------------------------------------------------------------- #
# the tables, and the page written from them
# --------------------------------------------------------------------------- #
def test_tables_and_pages_are_in_order():
    """One table per problem, each complete and sealed; every page is what the tables give."""
    assert runner.check(NAMES) == []


@pytest.mark.parametrize("name", SCALAR)
def test_a_table_describes_its_problem(name):
    problem, doc = PROBLEMS[name], TABLES[name]
    assert (doc["problem"], doc["formula"], doc["d"], doc["stream"]) == (
        name, problem.formula, problem.d, problem.stream)
    assert doc["settings"] == [problem._described(s) for s in problem.settings]
    assert set(problem.short) <= set(problem.settings)
    assert doc["families"] == families.FAM_LABEL
    assert {k: doc[k] for k in inputs.SIZES} == inputs.SIZES
    assert doc["data_error"] == scalar.DATA_ERROR and len(doc["slice_axes"]) == doc["n_slices"]
    for row in doc["rows"]:
        assert row["seed"] == streams.SEED
        assert [row[c] for c in ("bis", "ns", "wr")] == [row["slices"].count(x) for x in "hnw"]
        assert len(row["slices"]) == doc["n_slices"]
        at_probe = problem.probe is not None and (row["design"], row["n"], row["noise"]) == (
            problem.probe.design, problem.probe.n, problem.probe.noise)
        assert at_probe == all(c in row for c in metrics.PROBE)
        assert (row["gcos"] is None) == (row["grel"] is None) == (problem.gradient is None)


def test_no_two_problems_share_a_random_stream():
    """But one that takes the function of another takes its stream too, so that the first training draw
    is the same in both."""
    of_function = {}
    for name, doc in TABLES.items():
        of_function.setdefault(doc.get("function_of", name), set()).add(doc["stream"])
    used = [stream for group in of_function.values() for stream in group]
    assert len(set(used)) == len(used) == len(of_function), of_function


def test_the_page_module_states_the_same_facts_as_the_code_it_does_not_import():
    """page.py and verdicts.py need only the standard library, so they restate a few constants."""
    assert page.GRIDS == tuple((n,) + inputs.lattice_size(n, 2) for n in (50, 200, 800))
    assert verdicts.PROBE == metrics.PROBE
    probe = PROBLEMS["sin-exp"].probe
    assert verdicts.PROBE_KEY == ("sin-exp", probe.design, 2, probe.n, probe.noise)
    assert set(page.PROBLEMS) <= set(NAMES)


def test_the_pinned_versions_are_the_ones_the_tables_were_made_with():
    lines = (BENCH / "requirements.txt").read_text(encoding="utf-8").splitlines()
    pinned = dict(ln.split("==") for ln in lines if ln and not ln.startswith("#"))
    for name, doc in TABLES.items():
        assert {k: doc["run"][k] for k in pinned} == pinned, name
        assert doc["run"]["threads"] == 2, name


@pytest.mark.parametrize("name", NAMES)
def test_one_changed_digit_is_refused(name, tmp_path):
    """Every 97th digit of the file in turn, more of them in a small file, whatever they belong to."""
    text = (RESULTS / (name + ".json")).read_text(encoding="utf-8")
    places = [m.start() for m in re.finditer(r"\d", text)]
    places = places[::max(1, min(97, len(places) // 60))]
    assert len(places) > 50
    path = tmp_path / (name + ".json")
    for i in places:
        path.write_text(text[:i] + str((int(text[i]) + 1) % 10) + text[i + 1:], encoding="utf-8",
                        newline="\n")
        with pytest.raises(tables.TableError):
            tables.read(path)


def test_a_changed_digit_with_a_matching_seal_still_differs_from_the_page(scratch):
    def change(doc):
        doc["rows"][13]["nrmse"] *= 1.1
    reseal(scratch / "results" / "kinked.json", change)
    done = run_in(scratch, "--check")
    assert done.returncode == 1 and "results/page.txt is not what the tables give" in done.stdout


def test_a_changed_digit_on_the_page_is_reported(scratch):
    path = scratch / "results" / "page.txt"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("0.647", "0.648", 1), encoding="utf-8", newline="\n")
    done = run_in(scratch, "--check")
    assert done.returncode == 1 and "results/page.txt is not what the tables give" in done.stdout


def test_a_problem_without_a_table_is_reported(scratch):
    module = scratch / "problems" / "other_step.py"
    text = (scratch / "problems" / "step.py").read_text(encoding="utf-8")
    module.write_text(text.replace('name="step"', 'name="other-step"'), encoding="utf-8")
    done = run_in(scratch, "--check")
    assert done.returncode == 1 and "other-step.json: no such table" in done.stdout


def test_a_deleted_row_is_refused_even_with_a_matching_seal(tmp_path):
    path = tmp_path / "step.json"
    shutil.copy(RESULTS / "step.json", path)
    reseal(path, lambda doc: doc["rows"].pop(40))
    with pytest.raises(tables.TableError, match="not one per setting and family"):
        tables.read(path)


# --------------------------------------------------------------------------- #
# against the page of the earlier run
# --------------------------------------------------------------------------- #
def rows_of_page(text):
    """{(problem, design, N, noise, family): {column: what the page printed}}."""
    out, setting, probe = {}, None, False
    for line in text.splitlines():
        head = re.match(r"--- surface=(\S+)\s+DOE=(\S+)\s+d=\d+\s+N=(\d+)\s+noise=(\S+) ---", line)
        words = line.split()
        if head:
            noise = float(head[4].rstrip("%")) / 100
            setting = (head[1], head[2], int(head[3]), noise)
        elif not words:
            setting, probe = None, False
        elif words[:2] == ["family", "dEdgeAx"]:
            probe = True
        elif setting and words[0] != "family":
            values = dict(zip(("config", "nrmse", "bis", "nswr", "gcos", "grel", "xnrmse", "rough"),
                              words[-9:-1]))
            values["bis"] = values["bis"].split("/")[0]
            values["ns"], values["wr"] = values.pop("nswr").split("/")
            out[setting + ("S" + words[0][1:],)] = values
        elif probe:
            out[("sin-exp", "lhs", 200, 0.0, "S" + words[0][1:])].update(
                zip(metrics.PROBE, words[-5:]))
    return out


def outside_of_page(docs, printed):
    """What the page does not repeat: (graded values outside the tolerance, values of any family
    outside the outer limit, how many were compared)."""
    found, far, compared = set(), set(), 0
    for name, doc in docs.items():
        for row in doc["rows"]:
            key = (name,) + tables.row_key(row)
            family = row["family"]
            for column, old in printed[key].items():
                compared += 1
                new = row[column]
                if column == "config" or new is None:
                    same = old == ("--" if new is None else new)
                elif column in tables.COUNTS:
                    same = tables._agrees(family, column, new, int(old))
                else:
                    shown = ("%.3f" if column == "gcos" else "%.3g") % new
                    half = 0.0 if family in tables.PRINT_PRECISION else tables._half_unit(float(old))
                    room = (tables.FLOOR * tables.METRICS.get(column, 0.0)
                            if family in tables.PRINT_PRECISION
                            else tables.allowed(family, column, float(old)) + half)
                    same = shown == old or abs(new - float(old)) <= room
                    if not tables._within_outer_limit(column, new, float(old)):
                        far.add(key + (column,))
                if not same and family not in tables.UNGRADED:
                    found.add(key + (column,))
    return found, far, compared


@pytest.fixture(scope="module")
def earlier():
    data = EARLIER_PAGE.read_bytes()
    assert hashlib.sha256(data).hexdigest() == EARLIER_SHA256, (
        "falsifier_results.txt is the record of an earlier run; a change needs a dated note at its top")
    return data.decode("utf-8")


def test_the_tables_repeat_the_page_of_the_earlier_run(earlier):
    """Two platforms, one set of numbers: every graded value agrees within the tolerance except
    the ones a problem declares, and every declared one is needed. Those, and S7, stay within the
    outer limit."""
    declared = {(name,) + entry for name in page.PROBLEMS for entry in PROBLEMS[name].platform_sensitive}
    found, far, compared = outside_of_page({n: TABLES[n] for n in page.PROBLEMS}, rows_of_page(earlier))
    assert compared == 459 * 9 + 9 * 5
    assert found == declared
    assert far == set()


@pytest.mark.parametrize("name, key, times", [
    ("sin-exp", ("lhs", 200, 0.0, "S7"), 20.0),
    ("quad-int", ("lattice", 49, 0.0, "S3"), 1000.0),
])
def test_an_error_far_from_the_earlier_page_is_noticed_where_nothing_is_graded(name, key, times, earlier):
    """S7, and a value the problem declares: neither has a tolerance, so only the outer limit sees it."""
    docs = copy.deepcopy({n: TABLES[n] for n in page.PROBLEMS})
    for row in docs[name]["rows"]:
        if tables.row_key(row) == key:
            row["nrmse"] *= times
    before, _, _ = outside_of_page({n: TABLES[n] for n in page.PROBLEMS}, rows_of_page(earlier))
    after, far, _ = outside_of_page(docs, rows_of_page(earlier))
    assert after == before and far == {(name,) + key + ("nrmse",)}


@pytest.mark.parametrize("pair", [("S1", "S6a"), ("S3", "S4"), ("S6a", "S6b"), ("S2", "S5")])
@pytest.mark.parametrize("name", page.PROBLEMS)
def test_two_families_with_swapped_results_are_noticed(name, pair, earlier):
    """In every problem, so also where nothing is recomputed and seal and page were rewritten."""
    docs = copy.deepcopy({n: TABLES[n] for n in page.PROBLEMS})
    first, second = pair
    for row in docs[name]["rows"]:
        row["family"] = {first: second, second: first}.get(row["family"], row["family"])
    before, _, _ = outside_of_page({n: TABLES[n] for n in page.PROBLEMS}, rows_of_page(earlier))
    after, _, _ = outside_of_page(docs, rows_of_page(earlier))
    assert {k for k in after - before if k[0] == name and k[4] in pair}


def verdict_lines(text):
    """{verdict: its lines} of a page, its tag line first."""
    out, tag = {}, None
    for line in text.splitlines():
        head = re.match(r"\[(V\d+(?:-A\d+)?)\b", line)
        if head:
            tag = head[1]
            out[tag] = []
        elif line.startswith("total wall:"):
            tag = None
        if tag:
            out[tag].append(line)
    return out


#: The lines of [V12] whose words changed after the earlier page was printed; a note at the top of
#: that page maps them. They are the only ones.
REWORDED = (
    "  FALSIFICATION VERDICT. The three conditions were written",
    "  down BEFORE this run, so the result cannot be read after",
    "    explains     : aniso <= 0.100 AND aniso < LHS control",
    "    other way    : aniso > LHS control",
    "    neither      : aniso <= control but above 0.100",
    "    OTHER WAY - ANISOTROPY POINTS THE OTHER WAY: the anisotropic cell",
    "  PROBE CHECK. Before the run, a scratch harness wrote down",
    "  PREDICTIONS - explicitly to be refuted, never targets.",
    "                     not toward it.  Verdict above",
)


#: How many numbers in the words of each verdict are not those of the earlier page: measured ones,
#: which moved a little between the two runs. A limit, a prediction and a number quoted from
#: elsewhere were not measured here, so one that changes adds to the count. After a new full run,
#: count again.
MOVED = {"V1": 20, "V3": 1, "V4": 2, "V5": 8, "V7": 4, "V8": 1, "V9": 2, "V10": 2, "V11": 11, "V12": 2}


def test_the_verdicts_say_what_they_said_on_the_earlier_page(earlier):
    """The same verdicts, conditions and choices of words. Only the labels of the families differ,
    and as many numbers as MOVED says."""
    number = r"[-+]?\d+(?:\.\d+)?(?:e[-+]\d+)?"

    def relabeled(line):
        return re.sub(r"\bB(\d+[ab]?)\b", r"S\1", line)       # the earlier page's family labels

    def words(line):
        return re.sub(number, "#", relabeled(line))

    new, old = verdict_lines((RESULTS / "page.txt").read_text(encoding="utf-8")), verdict_lines(earlier)
    assert list(new) == list(old) and len(new) == 13
    reworded = []
    for tag in new:
        assert len(new[tag]) == len(old[tag]), tag
        reworded += [a for a, b in zip(new[tag], old[tag]) if words(a).split() != words(b).split()]
    assert tuple(reworded) == REWORDED                      # letter for letter, so their numbers too
    moved = {tag: sum(x != y for a, b in zip(new[tag], old[tag]) if a not in REWORDED
                      for x, y in zip(re.findall(number, a), re.findall(number, relabeled(b))))
             for tag in new}
    assert {tag: n for tag, n in moved.items() if n} == MOVED


def both_pages(earlier):
    return (RESULTS / "page.txt").read_text(encoding="utf-8"), earlier


def words_of(text, tag):
    """What a page says in one verdict, as one line and under today's labels."""
    return re.sub(r"\bB(\d)", r"S\1", " ".join(" ".join(verdict_lines(text)[tag]).split()))


def test_v3_tells_the_three_partition_families_apart(earlier):
    """It once called the gradients of all three 0-or-spike. Measured here at its own setting and points:
    those of the boosted trees mostly are. The forest has many more steps, and smaller ones. S8 has a
    slope everywhere, and jumps."""
    for text in both_pages(earlier):
        assert ("gradients are mostly 0-or-spike on S6b; S6a has many small steps instead, and S8, "
                "weighted by distance, has slopes but jumps where its nearest points change; the "
                "cosine loss") in words_of(text, "V3")
        below_the_notes = " ".join(text[text.index("FALSIFIER BENCHMARK"):].split())
        assert "inside a leaf (gcos contribution 0, grel 1) or a spike across a split" in below_the_notes
    problem = PROBLEMS["sin-exp"]
    fx = inputs.build_fixture(problem)
    X, y = inputs.training_data(problem, scalar.Setting("lhs", 200), fx["range"])
    config = {r["family"]: r["config"] for r in TABLES["sin-exp"]["rows"]
              if tables.row_key(r)[:3] == ("lhs", 200, 0.0)}
    points, true = fx["gradient"], np.linalg.norm(problem.gradient(fx["gradient"]), axis=1)
    lines = [np.insert(np.full((2001, 1), at), axis, np.linspace(0, 1, 2001), axis=1)
             for axis in (0, 1) for at in np.linspace(0.05, 0.95, 10)]
    size, steps = {}, {}
    for family, _, configs in families.family_registry(2, False):
        if family in verdicts.PARTITION_FAMILIES:
            model = dict(configs)[config[family]]().fit(X, y)
            size[family] = np.linalg.norm([(model.predict(points + e) - model.predict(points - e)) / 2e-3
                                           for e in 1e-3 * np.eye(2)], axis=0)
            step = np.abs(np.concatenate([np.diff(model.predict(line)) for line in lines])) / fx["range"]
            steps[family] = step[step > 1e-12]
    extreme = {f: np.mean((size[f] < 1e-9) | (size[f] > 5 * true)) for f in size}
    assert extreme["S6b"] > 0.85 and extreme["S6a"] < 0.4 and extreme["S8"] < 0.2
    assert len(steps["S6a"]) > 4 * len(steps["S6b"])
    assert np.median(steps["S6a"]) < np.median(steps["S6b"]) / 3
    assert config["S8"] == "dist" and size["S8"].min() > 1e-6
    assert steps["S8"].max() > 100 * np.median(steps["S8"])


def test_v5_says_no_more_than_its_numbers(earlier):
    """Two of its sentences once did. On both pages only what does not move is called constant, and
    each factor is the one between the two numbers printed before it."""
    probe = {r["family"]: r for r in TABLES["sin-exp"]["rows"] if r.get("edge_axis") is not None}
    assert probe["S6a"]["edge_axis"] == probe["S6b"]["edge_axis"] == 0 < probe["S8"]["edge_axis"]
    for text in both_pages(earlier):
        said = words_of(text, "V5")
        assert "axis rays: S6a=0.0000 S6b=0.0000 S8=0.0285 vs" in said
        assert "S6 is exactly constant and S8 only nearly so (0.0285 on average)" in said
        falls = re.search(r"S7 (\S+) -> (\S+) and S3 (\S+) -> (\S+) \(both fall, (\S+) and (\S+) times", said)
        assert falls, said
        near_7, far_7, near_3, far_3, fall_7, fall_3 = map(float, falls.groups())
        assert (fall_7, fall_3) == (round(near_7 / far_7, 1), round(near_3 / far_3, 1))


def with_numbers(*changes):
    """The page's numbers, with some errors replaced: (problem, key of the row, error)."""
    docs = copy.deepcopy({n: TABLES[n] for n in page.PROBLEMS})
    for name, key, error in changes:
        row, = (r for r in docs[name]["rows"] if tables.row_key(r) == key)
        row["nrmse"] = error
    return page.Results(docs)


def test_v7_says_on_each_problem_what_the_gap_there_says(earlier):
    """It once said "supports" for both. The same has to hold for other numbers than today's."""
    def verbs(said):
        gaps = re.findall(r"(\S+) N=800 5%: S6b (\S+) vs S7 (\S+), \|gap\| (\S+) \((<=|>) 0\.03 ", said)
        return {problem: "supports" if float(gap) <= 0.03 else "contradicts" for problem, _, _, gap, _ in gaps}

    def sentence(found):
        (a, x), (b, y) = found.items()
        return "this can support or contradict, it does not settle: %s %s IC-2, %s %s it. " % (a, x, b, y)

    today = {"kinked": "supports", "step": "contradicts"}
    for text in both_pages(earlier):
        assert verbs(words_of(text, "V7")) == today
        assert sentence(today) in words_of(text, "V7")
    for trees, kinked, step in ((0.05, "contradicts", "supports"), (0.035, "supports", "supports"),
                                (0.3, "contradicts", "contradicts")):
        res = with_numbers(("kinked", ("lhs", 800, 0.05, "S6b"), trees),
                           ("step", ("lhs", 800, 0.05, "S6b"), trees))
        said = " ".join(verdicts.v7(res)[1])
        assert verbs(said) == {"kinked": kinked, "step": step} and sentence(verbs(said)) in said


def test_v8_names_the_errors_that_grow_on_the_grid(earlier):
    """It once said that no family collapses there. None diverges: with more points on the grid no error
    grows, rounding aside. But against the Latin hypercube one error grows most in size, and another by
    a larger factor."""
    error = {(name,) + tables.row_key(r): r["nrmse"] for name in page.PROBLEMS for r in TABLES[name]["rows"]}
    flat = [name for name in page.PROBLEMS if TABLES[name]["d"] == 2]
    for name in flat:
        for family in families.FAM_LABEL:
            few, many = (error[name, "lattice", n, 0.0, family] for n in (49, 784))
            assert many <= max(few, tables.FLOOR), (name, family)
    grown = {(f, name): (error[name, "lhs", 200, 0.0, f], error[name, "lattice", 196, 0.0, f])
             for name in flat for f in families.FAM_LABEL if error[name, "lattice", 196, 0.0, f] > tables.FLOOR}
    in_size = max(grown, key=lambda k: grown[k][1] - grown[k][0])
    by_factor = max(grown, key=lambda k: grown[k][1] / grown[k][0])
    assert (in_size, by_factor) == (("S7", "step"), ("S3", "sin-exp"))

    pattern = r"(\S+) on (\S+) (?:grows )?(\S+) times \((\S+) to (\S+)\)"
    for text in both_pages(earlier):
        said, printed = words_of(text, "V8"), rows_of_page(text)
        assert "No family diverges on the lattice at these orders, but the error of S7 on step grows" in said
        found = re.findall(pattern, said)
        assert [(f, p) for f, p, *_ in found] == [in_size, by_factor]
        for family, name, times, lhs, grid in found:
            assert lhs == printed[name, "lhs", 200, 0.0, family]["nrmse"]
            assert grid == printed[name, "lattice", 196, 0.0, family]["nrmse"]
            assert float(times) == float("%.2g" % (float(grid) / float(lhs))) > 1

    # Other numbers, other names: rounding does not count, and one error is not named twice.
    said = " ".join(verdicts.v8(with_numbers(
        ("linear", ("lhs", 200, 0.0, "S1"), 1e-16), ("linear", ("lattice", 196, 0.0, "S1"), 9e-13),
        ("kinked", ("lhs", 200, 0.0, "S5"), 0.001), ("kinked", ("lattice", 196, 0.0, "S5"), 0.5)))[1])
    assert [q[:3] for q in re.findall(pattern, said)] == [("S5", "kinked", "500"), ("S3", "sin-exp", "30")]


# --------------------------------------------------------------------------- #
# the tolerance
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("family, column, old, inside, outside", [
    ("S1", "nrmse", 0.0123, 0.01234, 0.01236),              # half a unit in the third digit
    ("S6b", "fold_std", 0.0123, 0.01234, 0.01236),
    ("S6m", "nrmse", 0.0123, 0.01234, 0.01236),
    ("S8", "gcos", 0.647, 0.6474, 0.6476),
    ("S8", "bis", 10, 10, 11),
    ("S3", "nrmse", 0.02, 0.0201, 0.0203),                  # 1 %, and one slice
    ("S5", "bis", 10, 11, 12),
    ("S6Q", "coverage", 0.9, 0.908, 0.91),
    ("S3", "width", 0.2, 0.2019, 0.2021),
    ("S6a", "slices", "h" * 20, "h" * 18 + "ww", "h" * 17 + "www"),
    ("S6a", "fold_std", 0.02, 0.0299, 0.0301),              # half
    ("S8", "fold_std", 0.02, 0.0101, 0.0099),
    ("S4", "nrmse", 1e-16, 9e-10, 1.1e-9),                  # rounding
    ("S3", "grel", 2.312e-6, 2.364e-6, 3.4e-6),             # and what it leaves of a slope
    ("S7", "nrmse", 0.02, 0.119, 0.121),                    # the outer limit
    ("S7", "rough", 0.02, 0.0034, 0.0033),
    ("S7", "wrong_way", 0.05, 0.299, 0.301),
    ("S7", "worst_sweep", 0.0, 9e-10, 1.1e-9),              # no travel stays none
    ("tree", "peak", 5.0, 5.04, 5.06),                      # a family and a column not known here
    ("tree", "peak", 5e-12, 5.04e-12, 5.06e-12),
    ("tree", "modes", 7, 7, 8),
])
def test_each_tolerance_ends_where_the_readme_says(family, column, old, inside, outside):
    def differs(value):
        row = {"design": "lhs", "n": 50, "noise": 0.0, "family": family, column: old}
        return bool(tables.differences([{**row, column: value}], [row])[0])
    assert (differs(inside), differs(outside)) == (False, True)


#: The columns that measure an error or a shape.
MEASURED = {"nrmse", "grel", "xnrmse", "rough", *metrics.PROBE}


def objections(family, times, declared=False):
    """The columns in which a comparison objects when that one value of a row is `times` as large, or
    is another text or count. The row is one that has every column."""
    row = next(r for r in TABLES["sin-exp"]["rows"] if tables.row_key(r) == ("lhs", 200, 0.0, family))
    found = set()
    for column in set(row) - {"design", "n", "noise", "family", "sec"}:
        value = row[column]
        other = ("?" * len(value) if isinstance(value, str) else value + 2 if isinstance(value, int)
                 else value * times or 1.0)
        outside, shown = tables.differences([{**row, column: other}], [row],
                                            [tables.row_key(row) + (column,)] if declared else ())
        assert len(outside) + len(shown) == 1, column        # said in one way or the other
        found |= {entry[1] for entry in outside}
    return found


@pytest.mark.parametrize("family", [f for f in families.FAM_LABEL if f != "S7"])
def test_every_column_of_every_family_but_s7_is_graded(family):
    assert objections(family, 2.0) == MEASURED | {
        "fold_std", "gcos", "config", "seed", "slices", "bis", "ns", "wr"}


@pytest.mark.parametrize("family, declared", [("S7", False), ("S3", True)])
def test_a_value_without_a_tolerance_has_the_outer_limit(family, declared):
    """Twice the number is shown. Ten times, or a tenth, is outside in the measured columns."""
    assert objections(family, 2.0, declared) == set()
    assert objections(family, 10.0, declared) == objections(family, 0.1, declared) == MEASURED


# --------------------------------------------------------------------------- #
# against a fresh run
# --------------------------------------------------------------------------- #
def only(monkeypatch, *keep):
    """Limit the scalar problems to some families, so that a run takes a second."""
    full = scalar.family_registry
    monkeypatch.setattr(scalar, "family_registry",
                        lambda d, noisy: [f for f in full(d, noisy) if f[0] in keep])


@pytest.mark.parametrize("name", SCALAR)
def test_two_fast_families_give_their_rows_again_at_every_setting(name, monkeypatch):
    """S1 and S8 see every design, every noise draw and every evaluation point, so this holds the
    function, the seed and the random streams of a problem, not only two families."""
    only(monkeypatch, "S1", "S8")
    problem = PROBLEMS[name]
    fresh = problem.table(problem.settings)
    outside, _ = tables.differences(fresh["rows"], TABLES[name]["rows"], problem.platform_sensitive)
    assert len(fresh["rows"]) == 2 * len(problem.settings)
    assert outside == []
    assert fresh["range"] == pytest.approx(TABLES[name]["range"], rel=1e-12)
    assert fresh["slice_axes"] == TABLES[name]["slice_axes"]


@pytest.mark.parametrize("name, setting, family", [
    # It trains on 400 points at most. No short setting has more, so this row holds the cap and the draw.
    ("kinked", ("lhs", 800, 0.0), "S3"),
    # It has the outer limit only. A network with 8 units a layer, not 64, is far beyond it on a plane.
    ("linear", ("lattice", 49, 0.0), "S7"),
])
@pytest.mark.filterwarnings("ignore::sklearn.exceptions.ConvergenceWarning")
def test_a_slow_family_repeats_one_row(name, setting, family, monkeypatch):
    only(monkeypatch, family)
    problem = PROBLEMS[name]
    fresh = problem.table([s for s in problem.settings if (s.design, s.n, s.noise) == setting])
    outside, _ = tables.differences(fresh["rows"], TABLES[name]["rows"], problem.platform_sensitive)
    assert len(fresh["rows"]) == 1 and outside == []


@pytest.mark.parametrize("name", SCALAR)
@pytest.mark.parametrize("module", [streams, families])
def test_a_changed_seed_is_noticed(name, module, monkeypatch):
    """The seed of the inputs, and the seed of the folds."""
    only(monkeypatch, "S1", "S8")
    monkeypatch.setattr(module, "SEED", 1)
    problem = PROBLEMS[name]
    fresh = problem.table(problem.short)
    outside, _ = tables.differences(fresh["rows"], TABLES[name]["rows"], problem.platform_sensitive)
    assert outside


def test_the_short_mode_passes_and_a_changed_function_turns_it_red(monkeypatch, capsys):
    """Through the runner's own comparison and exit code, with the two fast families."""
    only(monkeypatch, "S1", "S8")
    assert runner.main(["--short", "--problem", "sin-exp", "kinked"]) == 0
    problem = PROBLEMS["kinked"]
    # The crease moves by two parts in a hundred of an axis.
    moved = scalar.ScalarProblem(**{**vars(problem), "value": lambda X: (
        np.abs(X[:, 0] - 0.47) + 0.5 * np.abs(X[:, 1] - 0.6))})
    monkeypatch.setattr(runner, "load_problem", lambda name: moved)
    assert runner.main(["--short", "--problem", "kinked"]) == 1
    assert "OUTSIDE lhs N=50 noise=0 S8 nrmse" in capsys.readouterr().out


def test_a_comparison_says_when_a_library_has_another_version(monkeypatch, capsys):
    """Some families move with scikit-learn, so a red comparison has to name the versions."""
    only(monkeypatch, "S1", "S8")
    here = {**TABLES["step"]["run"], "scikit-learn": "9.9"}
    monkeypatch.setattr(runner, "environment", lambda threads, seconds: here)
    assert runner.main(["--short", "--problem", "step"]) == 0
    said = [ln for ln in capsys.readouterr().out.splitlines() if "other version" in ln]
    assert said == ["  other version: scikit-learn 9.9 here, %s in the table"
                    % TABLES["step"]["run"]["scikit-learn"]]


#: The root-mean-square error a family may leave on its own noise-free training values, as a share
#: of their range. S1 represents the function and S3 and S4 interpolate it, so they leave rounding;
#: the others smooth or average, and get about twice what their worst configuration was measured at
#: (S7 more, because its optimizer can end elsewhere).
TRAINING_ERROR = {"S1": 1e-9, "S2": 0.04, "S3": 1e-5, "S4": 1e-9, "S5": 0.03, "S6a": 0.1,
                  "S6b": 0.2, "S7": 0.02, "S8": 0.08}


@pytest.mark.filterwarnings("ignore::sklearn.exceptions.ConvergenceWarning")
def test_every_family_reproduces_its_own_training_data():
    """Every configuration of every family, on a quadratic at 50 points. A family fitted to the
    same values in another order does not pass."""
    problem = PROBLEMS["quad-int"]
    X, y = inputs.training_data(problem, problem.settings[0], 1.0)
    spread = float(y.max() - y.min())
    seen = []
    for family, _, configurations in families.family_registry(problem.d, False):
        for config, make in configurations:
            seen.append((family, config))
            error = metrics.rmse(make().fit(X, y).predict(X), y) / spread
            wrong = metrics.rmse(make().fit(X, y[::-1].copy()).predict(X), y) / spread
            assert error <= TRAINING_ERROR[family] < wrong, (family, config, error, wrong)
    assert {f for f, _ in seen} == set(TRAINING_ERROR) and len(seen) == 17


# --------------------------------------------------------------------------- #
# the runner
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("paths, expected", [
    (["problems/smooth5.py"], ["smooth5"]),
    (["problems/sin_exp.py"], ["sin-exp", "sin-exp-bands"]),     # and what takes its function
    (["problems/sin_exp_bands.py"], ["sin-exp-bands"]),
    (["results/sin-exp.json", "problems/step.py"], ["sin-exp", "step", "step-monotone"]),
    (["shared/families.py"], NAMES),
    (["falsifier_benchmark.py"], NAMES),
    (["requirements.txt"], NAMES),
    (["problems/__init__.py"], NAMES),
    (["shared/points.csv"], NAMES),
    (["problems/sin_exp_points.npz"], NAMES),
    (["a-new-folder/a-new-kind.of-file"], NAMES),
    (["README.md", "falsifier_results.txt", "results/page.txt", "Run-Falsifier.bat"], []),
    (["results/bands.txt", "results/monotone.txt"], []),
    (["results/sin-exp.txt"], []),
    ([], []),
])
def test_a_change_names_the_problems_it_can_move(paths, expected):
    assert runner.touched(paths, NAMES) == expected


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
def test_changed_from_sees_committed_uncommitted_and_new_files(scratch):
    def git(*args):
        done = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                               "-c", "core.autocrlf=false", *args], cwd=scratch,
                              capture_output=True, text=True)
        assert done.returncode == 0, done.stderr

    def listed(ref="base"):
        return run_in(scratch, "--list", "--changed-from", ref)

    git("init", "-q")
    git("add", ".")
    git("commit", "-q", "-m", "base")
    git("tag", "base")
    assert listed().stdout.split() == []
    with (scratch / "problems" / "smooth5.py").open("a", encoding="utf-8") as fh:
        fh.write("\n# a change\n")
    assert listed().stdout.split() == ["smooth5"]
    git("commit", "-q", "-a", "-m", "a change")
    assert listed().stdout.split() == ["smooth5"]
    shutil.copy(scratch / "problems" / "step.py", scratch / "problems" / "made_up.py")
    assert listed().stdout.split() == ["made-up", "smooth5"]
    unknown = listed("no-such-revision")
    assert unknown.returncode != 0 and unknown.stdout == "", "an unreadable change is not an empty one"


def test_a_new_problem_changes_no_file_that_is_there(scratch):
    """Add a problem the way README.md says, run it with all nine families, and look at the rest."""
    def files():
        return {p.relative_to(scratch).as_posix(): p.read_bytes()
                for p in scratch.rglob("*") if p.is_file() and "__pycache__" not in p.parts}

    before = files()
    (scratch / "problems" / "made_up.py").write_text(
        '"""made-up: a saddle."""\n'
        "import numpy as np\n"
        "from shared.scalar import ScalarProblem, Setting\n"
        "PROBLEM = ScalarProblem(name='made-up', formula='x0*x1', d=2, stream=6,\n"
        "                        value=lambda X: X[:, 0] * X[:, 1],\n"
        "                        gradient=lambda X: X[:, ::-1].copy(),\n"
        "                        settings=(Setting('lhs', 30),), short=(Setting('lhs', 30),))\n",
        encoding="utf-8", newline="\n")
    done = run_in(scratch, "--problem", "made-up")
    assert done.returncode == 0, done.stderr
    after = files()
    assert set(after) - set(before) == {"problems/made_up.py", "results/made-up.json",
                                        "results/made-up.txt"}
    assert {k: after[k] for k in before} == before
    assert after["results/made-up.txt"].decode("utf-8").count("\n  S") == 9
    checked = run_in(scratch, "--check")
    assert checked.returncode == 0, checked.stdout
    short = run_in(scratch, "--short", "--problem", "made-up")
    assert short.returncode == 0, short.stdout + short.stderr


#: A problem whose output is a curve of 21 values, with one family and one metric of its own.
CURVE = '''"""made-up: a decay along a bar, which grows with x0."""
import numpy as np
from shared.scalar import Setting


def curve(X):
    return np.exp(-X[:, :1] * np.linspace(0.0, 1.0, 21))


class PROBLEM:
    name, platform_sensitive = "made-up", ()
    settings = short = (Setting("random", 30),)

    @staticmethod
    def table(settings, note):
        X, T = (np.random.default_rng([0, 7, i]).uniform(size=(30, 2)) for i in (1, 2))
        miss = curve(X).mean(axis=0) - curve(T)
        at = {"design": "random", "n": 30, "noise": 0.0}
        return {"problem": "made-up", "formula": "exp(-x0 s)", "d": 2, "stream": 7,
                "data_error": "none", "families": {"mean": "the mean curve"}, "settings": [at],
                "rows": [{**at, "family": "mean", "curve_error": float(np.sqrt(np.mean(miss ** 2))),
                          "sec": 0.0}]}
'''


def test_a_problem_with_families_of_its_own_is_held_to_its_table(scratch):
    """The comparison knows neither the family nor the column, and still sees a number that is ten
    times too large."""
    (scratch / "problems" / "made_up.py").write_text(CURVE, encoding="utf-8", newline="\n")
    for mode in ((), ("--short",)):
        done = run_in(scratch, "--problem", "made-up", *mode)
        assert done.returncode == 0, done.stdout + done.stderr

    def change(doc):
        doc["rows"][0]["curve_error"] *= 10
    reseal(scratch / "results" / "made-up.json", change)
    done = run_in(scratch, "--short", "--problem", "made-up")
    assert done.returncode == 1
    assert "OUTSIDE random N=30 noise=0 mean curve_error" in done.stdout


def test_listing_and_checking_need_no_package():
    """CI asks which problems a change touches before it installs anything. -S hides what is."""
    for mode in ("--list", "--check"):
        done = subprocess.run([sys.executable, "-S", "-B", "falsifier_benchmark.py", mode], cwd=BENCH,
                              capture_output=True, text=True)
        assert done.returncode == 0, done.stderr


def test_a_file_that_belongs_to_no_problem_is_reported(scratch):
    shutil.copy(scratch / "results" / "step.json", scratch / "results" / "stray.json")
    done = run_in(scratch, "--check")
    assert done.returncode == 1 and "results/stray.json belongs to no problem" in done.stdout
