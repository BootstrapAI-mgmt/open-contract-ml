"""The falsifier benchmark's tables on error bands and on directions hold together and repeat.

They are run on several training draws, and with two families that the main tables do not have. Held
here: each table to its problem and to the main table of the same function, each band and each travel
to a calculation of its own, the fast families to a fresh run of every setting and draw, one row each
of the slow ones, every number to the sums of another full run, and to the rows every number and
sentence of the two pages and every result that README.md states. What the texts say was run is held to
the code.

Each check is also shown to fail: on a band of half the width, on trees without their constraint, on
two families swapped, and on another draw, noise or direction.
"""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import math
import re
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("sklearn")

REPO = Path(__file__).resolve().parents[1]
BENCH = REPO / "examples" / "falsifier-benchmark"

spec = importlib.util.spec_from_file_location("falsifier_benchmark", BENCH / "falsifier_benchmark.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

from shared import bands, draws, families, inputs, metrics, monotone, page_bands  # noqa: E402
from shared import page_monotone, scalar, streams, tables  # noqa: E402

BANDS, DIRECTIONS = page_bands.PROBLEMS, page_monotone.PROBLEMS
NAMES = BANDS + DIRECTIONS
PROBLEMS = {name: runner.load_problem(name) for name in NAMES}
TABLES = {name: tables.read(BENCH / "results" / (name + ".json")) for name in NAMES}
MAIN = {name: tables.read(BENCH / "results" / (PROBLEMS[name].base.name + ".json")) for name in NAMES}
README = " ".join((BENCH / "README.md").read_text(encoding="utf-8").split())


def rows_of(name, **wanted):
    return [r for r in TABLES[name]["rows"] if all(r[k] == v for k, v in wanted.items())]


# --------------------------------------------------------------------------- #
# the tables, their problems and the main tables
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("name", NAMES)
def test_a_table_describes_its_problem(name):
    problem, doc, base = PROBLEMS[name], TABLES[name], PROBLEMS[name].base
    assert (doc["problem"], doc["function_of"], doc["formula"], doc["d"], doc["stream"]) == (
        name, base.name, base.formula, base.d, base.stream)
    assert doc["settings"] == [problem._described(s) for s in problem.settings]
    assert set(problem.short) < set(problem.settings)
    assert doc["n_test"] == inputs.SIZES["n_test"] and doc["range"] == pytest.approx(MAIN[name]["range"])
    if name in BANDS:
        assert doc["families"] == {f: label for f, label, _ in bands.families(base.d, False)}
        assert (doc["level"], doc["data_error"]) == (0.9, bands.DATA_ERROR)
        assert len(doc["settings"]) == 2 * 3 * 10
    else:
        assert list(doc["families"]) == [*families.FAM_LABEL, "S6Q", "S6m"]
        assert (doc["direction"], doc["data_error"]) == (list(problem.direction), scalar.DATA_ERROR)
        assert len(doc["settings"]) == 3 * len(problem.cases)
        assert doc["n_sweeps"] == 40 and doc["n_points"] == 201


def test_the_tables_hold_the_settings_that_were_asked_for():
    """Eighteen settings with a band and nine with a direction, each on every draw."""
    assert len(draws.by_setting(TABLES, BANDS)) == 18
    assert len(draws.by_setting(TABLES, DIRECTIONS)) == 9
    for chosen, per_setting in ((BANDS, 10), (DIRECTIONS, 3)):
        for setting, by_family in draws.by_setting(TABLES, chosen).items():
            for rows in by_family.values():
                assert [r["seed"] for r in rows] == list(range(per_setting)), setting


def test_a_problem_on_the_function_of_another_is_named_after_it():
    """The runner finds what a changed function touches by the names, so the names have to be right."""
    names = runner.problem_names()
    for name in names:
        source = (BENCH / "problems" / (name.replace("-", "_") + ".py")).read_text(encoding="utf-8")
        used = [m.replace("_", "-") for m in re.findall(r"^from problems\.(\w+) import", source, re.M)]
        assert all(name.startswith(other + "-") for other in used), name
        assert bool(used) == (name in NAMES)
    assert runner.touched(["problems/quad_int.py"], names) == [
        "quad-int", "quad-int-bands", "quad-int-monotone"]
    assert runner.touched(["problems/quad_int_bands.py"], names) == ["quad-int-bands"]
    assert runner.touched(["results/quad-int.json"], names) == ["quad-int"]


@pytest.mark.parametrize("name", NAMES)
def test_the_first_draw_is_that_of_the_main_table(name):
    """Same design, same noise, same test points: so the same configuration and the same error, for
    every family that the main table has, and for S1 and S3 wherever the noise is even."""
    main = {(r["n"], r["noise"], r["family"]): r for r in MAIN[name]["rows"] if r["design"] == "lhs"}
    compared = 0
    for row in rows_of(name, seed=0):
        old = main.get((row["n"], row["noise"], row["family"]))
        if old is None or row.get("noise_to", row["noise"]) != row["noise"]:
            continue
        compared += 1
        assert row.get("config", old["config"]) == old["config"]
        agrees = (tables._within_outer_limit("nrmse", row["nrmse"], old["nrmse"])
                  if row["family"] in tables.UNGRADED
                  else tables._agrees(row["family"], "nrmse", row["nrmse"], old["nrmse"]))
        assert agrees, (row, old["nrmse"])
    assert compared == (4 * 2 if name in BANDS else 9 * len(PROBLEMS[name].cases))


@pytest.mark.parametrize("name", DIRECTIONS)
def test_the_true_function_goes_the_way_the_problem_says(name):
    """Every step of a fine grid along every input, and not only ever level."""
    problem, axis = PROBLEMS[name], np.linspace(0.0, 1.0, 201)
    grid = np.stack(np.meshgrid(axis, axis, indexing="ij"), -1)
    value = problem.base.value(grid.reshape(-1, 2)).reshape(201, 201)
    for along, way in enumerate(problem.direction):
        steps = way * np.diff(value, axis=along)
        assert steps.min() >= -1e-12 and steps.max() > 1e-3


# --------------------------------------------------------------------------- #
# the two new families, and the bands, against calculations of their own
# --------------------------------------------------------------------------- #
def sample(name, n=50, low=0.0, high=None, draw=0):
    """(X, y, range) of one training draw."""
    base = PROBLEMS[name].base
    size = inputs.output_range(base)
    return (*inputs.training_data(base, scalar.Setting("lhs", n, low, noise_to=high, draw=draw), size), size)


def test_the_new_families_reproduce_their_own_training_data():
    """As the nine others do: on the values they were fitted to, and not on the same in another order."""
    X, y, _ = sample("quad-int-monotone")
    spread, seen = float(y.max() - y.min()), 0
    for family, _, configurations in (families.QUANTILE_FOREST, families.monotone_trees((1, 1))):
        for config, make in configurations:
            seen += 1
            error = metrics.rmse(make().fit(X, y).predict(X), y) / spread
            wrong = metrics.rmse(make().fit(X, y[::-1].copy()).predict(X), y) / spread
            assert error <= 0.15 < wrong, (family, config, error, wrong)
    assert seen == 3


def test_s6m_is_s6b_with_a_direction_and_nothing_else():
    (_, _, plain), = (f for f in families.family_registry(2, False) if f[0] == "S6b")
    _, _, held = families.monotone_trees((1, -1))
    assert [c for c, _ in plain] == [c for c, _ in held]
    X, y, _ = sample("linear-monotone", low=0.05)
    for (_, make), (_, make_held) in zip(plain, held):
        one, other = make(), make_held()
        assert {**vars(other), "direction": None} == vars(one) and other.direction == [1, -1]
        other.direction = None
        assert np.array_equal(one.fit(X, y).predict(X), other.fit(X, y).predict(X))


def test_the_quantile_forest_gives_the_quantiles_of_its_definition():
    """Written out tree by tree: a training output weighs, on average, one part in the size of the leaf
    it shares with the query."""
    X, y, size = sample("sin-exp-bands", low=0.05, high=0.05)
    model = families.QuantileForest(5).fit(X, y)
    queries = np.random.default_rng(3).uniform(size=(12, 2))
    low, high = model.band(queries, 0.9)
    for query, a, b in zip(queries, low, high):
        weight = np.zeros(len(y))
        for tree in model.rf.estimators_:
            at = tree.apply(X.astype(np.float32)) == tree.apply(query[None].astype(np.float32))[0]
            weight[at] += 1.0 / at.sum() / len(model.rf.estimators_)
        order = np.argsort(y)
        reached = np.cumsum(weight[order])
        assert reached[-1] == pytest.approx(1.0)
        assert [a, b] == [y[order][np.argmax(reached >= q - 1e-9)] for q in (0.05, 0.95)]
    assert np.all(low <= model.predict(queries)) and np.all(model.predict(queries) <= high)
    assert np.mean(high - low) > 0.05 * size


def test_the_interval_of_least_squares_ends_where_a_new_point_would_stand_out():
    """At either end of the interval, a new observation has a deleted residual of exactly the t quantile,
    here worked out from a fit that includes it."""
    from scipy import stats
    X, y, _ = sample("kinked-bands", low=0.05, high=0.05)
    query = np.array([[0.2, 0.9]])

    def terms(Z):
        a, b = Z[:, 0], Z[:, 1]
        return np.stack([np.ones(len(Z)), a, b, a * a, a * b, b * b], axis=1)

    for end in families.PolyLS().fit(X, y).band(query, 0.9):
        design, value = terms(np.vstack([X, query])), np.append(y, end)
        hat = design @ np.linalg.solve(design.T @ design, design.T)
        left, n, k = value - hat @ value, len(value), design.shape[1]
        without = (left @ left - left[-1] ** 2 / (1 - hat[-1, -1])) / (n - k - 1)
        deleted = left[-1] / np.sqrt(without * (1 - hat[-1, -1]))
        assert abs(deleted) == pytest.approx(stats.t.ppf(0.95, n - 1 - k), rel=1e-6)


def test_the_band_of_the_gaussian_process_is_that_of_a_new_observation():
    """The textbook formulas with the kernel it fitted: the noise is in the band."""
    X, y, _ = sample("sin-exp-bands", low=0.05, high=0.05)
    model = families.GPModel(2, True).fit(X, y)
    size, length, noise = (model.kernel_.k1.k1.constant_value, model.kernel_.k1.k2.length_scale,
                           model.kernel_.k2.noise_level)

    def matern(A, B):
        r = np.sqrt(5.0 * (((A[:, None] - B[None]) / length) ** 2).sum(axis=2))
        return size * (1.0 + r + r * r / 3.0) * np.exp(-r)

    queries = np.random.default_rng(4).uniform(size=(20, 2))
    K, k, z = matern(X, X) + (noise + 1e-10) * np.eye(len(X)), matern(queries, X), (y - y.mean()) / y.std()
    middle = y.mean() + y.std() * k @ np.linalg.solve(K, z)
    sd = y.std() * np.sqrt(size + noise - np.einsum("ij,ji->i", k, np.linalg.solve(K, k.T)))
    low, high = model.band(queries, 0.9)
    assert np.allclose(low, middle - 1.6448536 * sd, rtol=1e-6)
    assert np.allclose(high, middle + 1.6448536 * sd, rtol=1e-6)
    assert noise > 1e-4


def test_one_draw_is_not_enough():
    """What shared/bands.py says of the ten draws: how far two of them are apart at one setting."""
    apart = [max(r["coverage"] for r in rows) - min(r["coverage"] for r in rows)
             for cell in draws.by_setting(TABLES, BANDS).values() for rows in cell.values()]
    assert "differ by up to %.2f between two draws" % max(apart) in " ".join(bands.__doc__.split())


def test_what_a_band_is_worth_worked_out_by_hand():
    """Six observations against a band from 0 to 2, on a range of 10: one misses it by 1, one by a
    rounding error, and one by a little more than that. Two lie in the first quarter of x0, three in
    the last."""
    X = np.array([[0.1, 0.5], [0.2, 0.5], [0.5, 0.5], [0.8, 0.5], [0.9, 0.5], [0.95, 0.5]])
    y = np.array([1.0, 3.0, 2.0 + 0.9e-8, -1.1e-8, 0.0, 1.0])
    got = bands.band_metrics(np.zeros(6), np.full(6, 2.0), X, y, 10.0)
    assert (got["coverage"], got["coverage_low_x0"], got["coverage_high_x0"]) == (4 / 6, 1 / 2, 2 / 3)
    assert got["width"] == pytest.approx(0.2)
    assert got["score"] == pytest.approx(0.2 + 20 * 1.0 / 6 / 10)


def test_the_noise_that_grows_goes_from_1_to_9_percent_along_x0():
    """In a straight line, in the standard deviation, whatever x1 is; and the same in what a family is
    fitted to as in the new observations it is judged on."""
    X = np.array([[0.0, 0.9], [0.25, 0.1], [0.5, 0.5], [1.0, 0.3]])
    growing = next(s for s in PROBLEMS["sin-exp-bands"].settings if s.noise_to != s.noise)
    assert inputs.noise_at(growing, X) == pytest.approx([0.01, 0.03, 0.05, 0.09])
    base = PROBLEMS["sin-exp-bands"].base
    size = inputs.output_range(base)
    X, y = inputs.training_data(base, growing, size)
    drawn = streams.rng(base.stream, streams.NOISE, growing.n, draw=growing.draw).standard_normal(len(X))
    assert (y - base.value(X)) / size == pytest.approx((0.01 + 0.08 * X[:, 0]) * drawn)
    X, y = bands.new_observations(base, growing, size)
    left = (y - base.value(X)) / size / (0.01 + 0.08 * X[:, 0])
    parts = [left[(X[:, 0] >= a) & (X[:, 0] < a + 0.25)].std() for a in (0.0, 0.25, 0.5, 0.75)]
    assert parts == pytest.approx([1.0] * 4, abs=0.12), parts
    other = next(s for s in PROBLEMS["sin-exp-bands"].settings if s.draw != growing.draw)
    assert not np.array_equal(X, bands.new_observations(base, other, size)[0])


class Along:
    """A model that is a function of the inputs."""

    def __init__(self, function):
        self.predict = function


def test_the_travel_the_wrong_way_worked_out_by_hand():
    """A plane that rises with x0 and falls with x1, by 3 and by 2: right one way, all wrong the other. And
    a wave that goes up and down by 0.4 of the range on every line along x0."""
    sweeps = [(0, np.array([0.3, 0.3])), (0, np.array([0.8, 0.1])), (1, np.array([0.5, 0.5]))]
    plane = Along(lambda X: 3 * X[:, 0] - 2 * X[:, 1])
    assert monotone.wrong_way(plane, (1, -1), sweeps, 5.0) == (0.0, 0.0)
    assert monotone.wrong_way(plane, (-1, 1), sweeps, 5.0) == pytest.approx(((3 + 3 + 2) / 3 / 5, 3 / 5))
    assert monotone.wrong_way(plane, (1, 1), sweeps, 5.0) == pytest.approx((2 / 3 / 5, 2 / 5))
    wave = Along(lambda X: np.sin(2 * np.pi * X[:, 0]))
    assert monotone.wrong_way(wave, (1, 1), sweeps, 2.0) == pytest.approx((2 * 2 / 3 / 2, 1.0), rel=1e-3)


def test_the_least_slope_is_the_least_in_the_whole_square():
    """Against the slopes at 101 x 101 points, for quadratics that bend in every way."""
    axis = np.linspace(0.0, 1.0, 101)
    X = np.stack(np.meshgrid(axis, axis, indexing="ij"), -1).reshape(-1, 2)
    for seed in range(5):
        c = np.random.default_rng(seed).normal(size=6)

        def value(Z, c=c):
            a, b = Z[:, 0], Z[:, 1]
            return c[0] + c[1] * a + c[2] * b + c[3] * a * a + c[4] * a * b + c[5] * b * b

        slope = np.stack([c[1] + 2 * c[3] * X[:, 0] + c[4] * X[:, 1],
                          c[2] + 2 * c[5] * X[:, 1] + c[4] * X[:, 0]])
        for direction in ((1, 1), (1, -1)):
            least = np.min(slope * np.array(direction)[:, None])
            assert monotone.least_slope(Along(value), direction, 4.0) == pytest.approx(least / 4.0)


# --------------------------------------------------------------------------- #
# against a fresh run
# --------------------------------------------------------------------------- #
def only(monkeypatch, *keep):
    """Limit both kinds of table to some families, so that a run takes seconds."""
    of_bands, of_directions = bands.families, monotone.families
    monkeypatch.setattr(bands, "families", lambda *a: [f for f in of_bands(*a) if f[0] in keep])
    monkeypatch.setattr(monotone, "families", lambda *a: [f for f in of_directions(*a) if f[0] in keep])


def outside(name, settings=None):
    problem = PROBLEMS[name]
    fresh = problem.table(problem.settings if settings is None else settings)
    assert fresh["rows"]
    return tables.differences(fresh["rows"], TABLES[name]["rows"], problem.platform_sensitive)[0]


@pytest.mark.parametrize("name", NAMES)
def test_the_fast_families_give_their_rows_again_at_every_setting_and_draw(name, monkeypatch):
    """So every design, every noise, every new observation and every sweep is held."""
    only(monkeypatch, "S1", "S8")
    assert outside(name) == []


@pytest.mark.parametrize("name, n, noise, draw, family", [
    ("kinked-bands", 50, 0.01, 1, "S3"),
    ("sin-exp-bands", 50, 0.05, 1, "S6Q"),
    ("quad-int-monotone", 50, 0.05, 1, "S6m"),
])
def test_a_slow_family_repeats_one_row(name, n, noise, draw, family, monkeypatch):
    """Not of 200 points for S6m: there the newest scikit-learn gives other trees."""
    only(monkeypatch, family)
    chosen = [s for s in PROBLEMS[name].settings if (s.n, s.noise, s.draw) == (n, noise, draw)]
    assert len(chosen) == 1 and outside(name, chosen) == []


#: The start of the sha256 of each table's rows without their seconds, from another full run.
OTHER_RUN = {
    "quad-int-bands": "ab97b1f061aaad2f", "sin-exp-bands": "619c74514c76cfb8",
    "kinked-bands": "b304cd8db2f43c5c", "linear-monotone": "9029662c8611a37f",
    "quad-int-monotone": "962ae86f2916ad82", "step-monotone": "4198aea8e5a5c8ed",
}


@pytest.mark.parametrize("name", NAMES)
def test_another_full_run_gave_every_number_to_the_last_bit(name):
    """The one check here that reads every row of the slow families. When a table is made anew on
    purpose, hold the old one to it with --compare first; then its new sum goes above."""
    def total(rows):
        numbers = [{k: v for k, v in r.items() if k != "sec"} for r in rows]
        return hashlib.sha256(json.dumps(numbers, sort_keys=True).encode()).hexdigest()[:16]

    rows = copy.deepcopy(TABLES[name]["rows"])
    assert total(rows) == OTHER_RUN[name]
    rows[-1]["nrmse"] = math.nextafter(rows[-1]["nrmse"], 1.0)
    assert total(rows) != OTHER_RUN[name]


@pytest.mark.parametrize("name", NAMES)
def test_another_draw_noise_or_direction_is_noticed(name, monkeypatch):
    """By S1, and in the tables on directions by S8 too: on a jump S1's own misfit hides a little noise."""
    only(monkeypatch, "S1", "S8")
    problem = PROBLEMS[name]
    noisy = [s for s in problem.settings if s.noise > 0][:1]
    assert outside(name, noisy) == []
    with monkeypatch.context() as change:
        change.setattr(streams, "SEED", 1)
        rows = problem.table(noisy)["rows"]
        assert rows[0]["seed"] == 1
        table = [{**r, "seed": 1} for r in TABLES[name]["rows"] if r["seed"] == 0]
        assert tables.differences(rows, table)[0]
    with monkeypatch.context() as change:
        change.setattr(inputs, "noise_at", lambda setting, X: 1.03 * setting.noise)
        assert outside(name, noisy)
    if name in DIRECTIONS:
        turned = monotone.MonotoneProblem(problem.base, tuple(-w for w in problem.direction), problem.cases)
        rows = turned.table(noisy)["rows"]
        assert {e[1] for e in tables.differences(rows, TABLES[name]["rows"])[0]} == {
            "wrong_way", "worst_sweep", "least_slope"}


@pytest.mark.parametrize("name", ["sin-exp-bands", "linear-monotone"])
def test_every_column_of_every_family_is_graded(name):
    """Twice the number is outside for all but S7. Ten times is outside for S7 too."""
    where = {"design", "n", "noise", "noise_to", "seed", "family", "sec"}
    for row in rows_of(name, n=50, noise=0.05, seed=2):
        for column in set(row) - where:
            times = 10.0 if row["family"] == "S7" else 2.0
            other = "?" if isinstance(row[column], str) else (row[column] or 0.0) * times or 1.0
            outside, shown = tables.differences([{**row, column: other}], TABLES[name]["rows"])
            assert len(outside) + len(shown) == 1
            assert bool(outside) == (row["family"] != "S7" or column != "config"), (row["family"], column)


@pytest.mark.parametrize("column", sorted(tables.METRICS))
def test_rounding_ends_at_one_part_in_a_billion_of_the_range(column):
    """In the unit of the column. The rounding of a slope is that of a value over a step of 0.002."""
    end = 1e-6 if column in ("rough", "curvature_near", "curvature_far", "grel") else 1e-9

    def differs(value):
        row = {"design": "lhs", "n": 50, "noise": 0.0, "family": "S1", column: 0.0}
        return bool(tables.differences([{**row, column: value}], [row])[0])
    assert (differs(0.9 * end), differs(1.1 * end)) == (False, True)


def test_a_band_of_half_the_width_turns_the_short_run_red(monkeypatch, capsys):
    """Through the runner's own comparison and exit code."""
    only(monkeypatch, "S1")
    assert runner.main(["--short", "--problem", "quad-int-bands"]) == 0
    band = families.PolyLS.band

    def narrow(self, X, level):
        low, high = band(self, X, level)
        return 0.75 * low + 0.25 * high, 0.25 * low + 0.75 * high
    monkeypatch.setattr(families.PolyLS, "band", narrow)
    assert runner.main(["--short", "--problem", "quad-int-bands"]) == 1
    said = capsys.readouterr().out
    assert all("OUTSIDE lhs N=50 noise=0.05 draw=2 S1 " + column in said
               for column in ("coverage", "width", "score"))


def test_trees_without_their_constraint_turn_the_short_run_red(monkeypatch, capsys):
    only(monkeypatch, "S6m")
    monkeypatch.setattr(monotone, "monotone_trees", lambda direction: (
        "S6m", "S6m monotone HGB", [("lr.1", lambda: families.HGBModel(0.1, 200, 31))]))
    assert runner.main(["--short", "--problem", "linear-monotone"]) == 1
    assert "OUTSIDE lhs N=50 noise=0.05 draw=0 S6m wrong_way: table 0, fresh" in capsys.readouterr().out


# --------------------------------------------------------------------------- #
# the pages, and what README.md says came out
# --------------------------------------------------------------------------- #
def swapped(names, first, second):
    """The tables with the results of two families under each other's name."""
    docs = copy.deepcopy(TABLES)
    for name in names:
        for row in docs[name]["rows"]:
            row["family"] = {first: second, second: first}.get(row["family"], row["family"])
    return docs


def percent(value, digits=1):
    return "%.*f %%" % (digits, 100 * value)


def span(values):
    return "%s to %s" % (percent(min(values)), percent(max(values)))


def results_on_bands(docs):
    """What README.md says of the error bands, put together from the numbers."""
    cells = draws.by_setting(docs, BANDS)

    def of(family, column, chosen=tuple(cells)):
        return [draws.mean(cells[s][family], column) for s in chosen]

    def at_all(column):
        lower = sum(a < b for a, b in zip(of("S3", column), of("S6Q", column)))
        return "all %d" % lower if lower == len(cells) else "%d" % lower

    growing = [s for s in cells if s[2] < s[3]]
    calm = [s for s in cells if s[3] == 0]
    waves = [s for s in cells if s[0] == "sin-exp"]
    lower = [s for s in cells if of("S1", "score", [s]) < of("S3", "score", [s])]
    names = sorted({s[0] for s in lower})
    close = [1 - of("S1", "score", [s])[0] / of("S3", "score", [s])[0]
             for s in lower if s[1] == 200 and s[3] > 0] or [1.0]
    fewest = min(cells, key=lambda s: of("S3", "coverage", [s]))
    single = [r["coverage"] for r in cells[fewest]["S3"]]
    where = "`%s` at %d points without noise" % fewest[:2] if fewest[3] == 0 else "?"
    return [
        "S3's band is narrower than S6Q's at %s settings, and its score is lower at %s." % (
            at_all("width"), at_all("score")),
        "S3's band holds %s of the new observations, S6Q's %s and S1's %s. S3 holds the fewest on %s," % (
            span(of("S3", "coverage")), span(of("S6Q", "coverage")), span(of("S1", "coverage")), where),
        "S3's band holds %s of the observations in the loud quarter and S1's %s." % (
            span(of("S3", "coverage_high_x0", growing)), span(of("S1", "coverage_high_x0", growing))),
        "S6Q's holds %s there." % span(of("S6Q", "coverage_high_x0", growing)),
        "Its band is %s of the range wide where there is no noise at all," % span(of("S6Q", "width", calm)),
        "S1's band has a lower score than S3's at %d settings, the six of `%s`," % (len(lower), ", ".join(names)),
        "With noise at 200 points the two are %s apart." % percent(max(close)),
        "On `sin-exp`, which a quadratic cannot follow, it holds %s and is %s of the range wide." % (
            span(of("S1", "coverage", waves)), span(of("S1", "width", waves))),
        "on %s S3's band held %s of the observations in one draw and %s in another." % (
            where, percent(min(single)), percent(max(single)))]


def results_on_directions(docs):
    """What README.md says of the directions, put together from the numbers."""
    cells = draws.by_setting(docs, DIRECTIONS)
    labels = docs[DIRECTIONS[0]]["families"]
    fits = {f: [r for rows in cells.values() for r in rows[f]] for f in labels}
    wrong = {f: [s for s in cells if page_monotone.goes_wrong(cells[s][f])] for f in labels}
    kept = [f for f in labels if not wrong[f]]
    ratio = {f: {s: draws.mean(cells[s]["S6m"], "nrmse") / draws.mean(cells[s][f], "nrmse")
                 if draws.mean(cells[s][f], "nrmse") > tables.FLOOR else float("inf") for s in cells}
             for f in ("S6b", "S1")}

    def lower(family):
        found = [s for s in cells if ratio[family][s] < 1]
        return "the %d settings of `%s`" % (len(found), "`, `".join(sorted({s[0] for s in found})))

    few = [r for s, r in ratio["S6b"].items() if s[1] == 50]
    many = {s: r for s, r in ratio["S6b"].items() if s[1] == 200}
    above = [r for r in many.values() if r >= 1] or [1.0]
    counts = {}
    for f in labels:
        if wrong[f]:
            counts.setdefault(len(wrong[f]), []).append(f)
    jumps = [draws.mean([r], "wrong_way") for r in cells["step", 200, 0.0, 0.0]["S3"]]
    once = [r for r in fits["S1"] if r["worst_sweep"] > tables.FLOOR]
    return [
        "%s goes the right way on every line, at all nine settings and in all three draws." % " and ".join(kept),
        "S1 at %d setting, S3 at %d, S4 and S7 at %d, S2 and S6Q at %d, and S5, S6a, S6b and S8 at all %d." % (
            tuple({len(wrong[f]) for f in group}.pop() if len({len(wrong[f]) for f in group}) == 1 else -1
                  for group in (["S1"], ["S3"], ["S4", "S7"], ["S2", "S6Q"], ["S5", "S6a", "S6b", "S8"]))),
        "S3 goes wrong at the two settings of `%s` only," % "`, `".join(
            sorted({s[0] for s in wrong["S3"]})),
        "Without noise it travels %.2f to %.2f ranges the wrong way along a line," % (min(jumps), max(jumps)),
        "S1 goes wrong in %s of %d, by %s of the range on its worst line." % (
            "one fit" if len(once) == 1 else "%d fits" % len(once), len(fits["S1"]),
            percent(max([r["worst_sweep"] for r in once], default=0), 2)),
        "show the right direction over the whole square in %d of the %d." % (
            sum(r["least_slope"] >= -tables.FLOOR for r in fits["S1"] if r["least_slope"] is not None),
            len(fits["S1"])),
        "Beside S6b, S6m has the same error to %.1f %% at the %d settings of 50 points." % (
            math.ceil(1000 * max(abs(r - 1) for r in few)) / 10, len(few)),  # rounded up
        "At 200 points it has the lower error on `%s`, by %.0f %%, and the higher error at the other %d, "
        "by %.0f %% to %.0f %%." % ("`, `".join(sorted({s[0] for s, r in many.items() if r < 1})),
                                  100 - 100 * min(many.values()), len(above),
                                  100 * min(above) - 100, 100 * max(above) - 100),
        "Beside S1 it has the lower error at %s only." % lower("S1")]


@pytest.mark.parametrize("results, names, pair", [
    (results_on_bands, BANDS, ("S3", "S6Q")), (results_on_bands, BANDS, ("S1", "S3")),
    (results_on_directions, DIRECTIONS, ("S6b", "S6m")), (results_on_directions, DIRECTIONS, ("S3", "S8")),
])
def test_what_the_readme_says_came_out_is_what_the_tables_say(results, names, pair):
    said = results(TABLES)
    assert [s for s in said if s not in README] == []
    other = results(swapped(names, *pair))
    assert sum(s not in README for s in other) >= 3


# --------------------------------------------------------------------------- #
# the pages, read as a reader reads them
# --------------------------------------------------------------------------- #
IN_WORDS = re.compile(r"([\w-]+)(?: \((.+)\))?, N=(\d+), "
                      r"(?:(no) noise|(\S+) % noise|noise from (\S+) to (\S+) %)")


def setting_of(words):
    """((function, N, noise at x0 = 0, at x0 = 1), what stands in brackets behind the function)"""
    function, brackets, n, none, even, low, high = IN_WORDS.fullmatch(words).groups()
    ends = ("0", "0") if none else (even, even) if even else (low, high)
    return (function, int(n), *(float(x) / 100 for x in ends)), brackets


def cells_of(line):
    """The cells of a line of a page: at least two spaces stand between them."""
    return re.split(r"\s{2,}", line.strip())


def read_blocks(page):
    """{setting: (what stands in brackets, {label: {heading: text}})} of the blocks "--- setting ---"."""
    out = {}
    for block in page.split("\n\n"):
        first, *lines = block.splitlines()
        if first.startswith("--- "):
            setting, brackets = setting_of(first.strip("- "))
            headings = cells_of(lines[0])
            assert setting not in out and headings[0] == "family"
            rows = [dict(zip(headings, cells_of(line), strict=True)) for line in lines[1:]]
            out[setting] = brackets, {r.pop("family"): r for r in rows}
    return out


def says(text, value):
    """Is this the value, to the last digit that is printed?"""
    return abs(float(text) - value) <= 0.5 * 10.0 ** -len(text.partition(".")[2]) + 1e-12


#: heading: (column, how the draws are put together, unit)
ON_BANDS = {"inside": ("coverage", np.mean, 1), "lowest": ("coverage", min, 1),
            "highest": ("coverage", max, 1), "x0<1/4": ("coverage_low_x0", np.mean, 1),
            "x0>3/4": ("coverage_high_x0", np.mean, 1), "width": ("width", np.mean, 100),
            "score": ("score", np.mean, 100), "nrmse": ("nrmse", np.mean, 1)}
ON_DIRECTIONS = {"nrmse": ("nrmse", np.mean, 1), "wrong way": ("wrong_way", np.mean, 100),
                 "worst line": ("worst_sweep", max, 100), "least slope": ("least_slope", min, 1)}


@pytest.mark.parametrize("module, names, meaning", [
    (page_bands, BANDS, ON_BANDS), (page_monotone, DIRECTIONS, ON_DIRECTIONS)])
def test_every_number_of_a_setting_stands_under_its_heading(module, names, meaning):
    blocks, cells = read_blocks(module.render(TABLES)), draws.by_setting(TABLES, names)
    labels = TABLES[names[0]]["families"]
    assert list(blocks) == list(cells)
    for setting, (brackets, rows) in blocks.items():
        if names is DIRECTIONS:
            ways = zip(TABLES[setting[0] + "-monotone"]["direction"], ("x0", "x1"))
            assert brackets == ", ".join("%s with %s" % ({1: "rises", -1: "falls"}[w], x) for w, x in ways)
        assert list(rows) == list(labels.values())
        for family, label in labels.items():
            of_draws, texts = cells[setting][family], dict(rows[label])
            if names is DIRECTIONS:
                picked = [r["config"] for r in of_draws]
                assert dict(c.rsplit(" x", 1) for c in texts.pop("config").split(", ")) == {
                    c: str(picked.count(c)) for c in picked}
            assert set(texts) == set(meaning)
            for heading, text in texts.items():
                column, together, unit = meaning[heading]
                values = [r[column] for r in of_draws]
                assert text == "--" if None in values else says(text, unit * together(values)), (
                    setting, label, heading)


def test_the_summaries_of_the_pages_stand_under_their_headings():
    """By kind of noise on the one page, by family and setting on the other."""
    cells, labels = draws.by_setting(TABLES, BANDS), TABLES[BANDS[0]]["families"]
    part = page_bands.render(TABLES).split("THE SAME BY KIND OF NOISE")[1].split("\n\n")[0].splitlines()
    headings, read = cells_of(part[2])[2:], 0
    assert headings == ["inside", "x0<1/4", "x0>3/4", "width", "score"]
    kinds = {"none": lambda low, high: high == 0, "even": lambda low, high: 0 < low == high,
             "growing": lambda low, high: low < high}
    for line in part[3:]:
        label, kind, rest = re.fullmatch(r"  (.+?) +(none|even|growing) +(.+)", line).groups()
        family, = (f for f, name in labels.items() if name == label)
        for heading, ends in zip(headings, re.split(r"\s{2,}", rest), strict=True):
            column, together, unit = ON_BANDS[heading]
            values = [unit * together([r[column] for r in rows[family]])
                      for setting, rows in cells.items() if kinds[kind](*setting[2:])]
            low, high = ends.split(" to ")
            assert len(values) == 6 and says(low, min(values)) and says(high, max(values)), line
            read += 1
    assert read == 3 * 3 * 5

    cells, labels = draws.by_setting(TABLES, DIRECTIONS), TABLES[DIRECTIONS[0]]["families"]
    part = page_monotone.render(TABLES).split("WRONG-WAY TRAVEL BY")[1].split("\n\n")[0].splitlines()
    where = [line.split()[1:] for line in part[3:6]]
    noise = [float(x) / 100 for x in " ".join(where[2]).replace("%", "").split()]
    assert list(zip(where[0], map(int, where[1]), noise, noise)) == list(cells)
    assert len(part[6:]) == len(labels)
    for line, (family, label) in zip(part[6:], labels.items()):
        values, count = line[len("  " + label):].rsplit("   ", 1)
        wrong = sum(max(r["worst_sweep"] for r in rows[family]) > 1e-9 for rows in cells.values())
        assert line.startswith("  " + label) and count == "%d of 9" % wrong
        for text, rows in zip(values.split(), cells.values(), strict=True):
            assert says(text, 100 * np.mean([r["wrong_way"] for r in rows[family]])), line


def sentences(page):
    """What came out, as the page says it: one string for each sentence or two."""
    part = page.split("WHAT CAME OUT\n")[1].split("HOW TO READ THIS")[0]
    return [" ".join(s.split()) for s in re.split(r"^- ", part, flags=re.M)[1:]]


def by_function(settings, of):
    """The brackets behind a count of settings: how many are of which function."""
    names = [s[0] for s in settings]
    return ", ".join("%s %d" % (n, names.count(n)) for n in dict.fromkeys(names)) if 0 < len(names) < of else None


def meanings_on_bands(docs):
    """{form of a sentence: is it true of these rows?}"""
    cells, family = draws.by_setting(docs, BANDS), {v: k for k, v in docs[BANDS[0]]["families"].items()}
    growing = [s for s in cells if s[2] < s[3]]

    def means(label, column, chosen=tuple(cells)):
        return {s: np.mean([r[column] for r in cells[s][family[label]]]) for s in chosen}

    def holds(label, low, where, high, least, most):
        inside, loud = means(label, "coverage"), means(label, "coverage_high_x0", growing).values()
        return (low, high) == (percent(min(inside.values())), percent(max(inside.values()))) and (
            least, most) == (percent(min(loud)), percent(max(loud))) and setting_of(where)[0] == min(
            inside, key=inside.get)

    def narrower(one, other, n, of, m, where):
        less, lower = ([s for s in cells if means(one, c)[s] < means(other, c)[s]] for c in ("width", "score"))
        return (int(n), int(of), int(m), where) == (
            len(less), len(cells), len(lower), by_function(lower, len(cells)))

    def little(where, label, low, high):
        spread = {(s, f): [r["coverage"] for r in rows] for s, of in cells.items() for f, rows in of.items()}
        most = max(spread, key=lambda k: max(spread[k]) - min(spread[k]))
        return (setting_of(where)[0], family[label]) == most and (low, high) == (
            percent(min(spread[most])), percent(max(spread[most])))

    share = r"([\d.]+ %)"
    return {
        r"(.+)'s band holds " + share + r" of the new observations at its lowest setting \((.+)\) and " + share
        + " at its highest. Where the noise grows, it holds " + share + " to " + share
        + " of those in the loud quarter. Each is the mean of the draws.": holds,
        r"(.+)'s band is narrower than (.+)'s at (\d+) of the (\d+) settings and has the lower interval score "
        r"at (\d+)(?: \((.+)\))?\.": narrower,
        r"One training draw says little: at (.+), (S.+)'s band held " + share + " of the observations in one "
        "draw and " + share + " in another.": little}


def meanings_on_directions(docs):
    """The same for the page on directions."""
    cells, labels = draws.by_setting(docs, DIRECTIONS), docs[DIRECTIONS[0]]["families"]
    family = {v: k for k, v in labels.items()}
    wrong = {label: sum(max(r["worst_sweep"] for r in rows[f]) > 1e-9 for rows in cells.values())
             for f, label in labels.items()}

    def keeps(names, of):
        kept = [label for label in labels.values() if not wrong[label]]
        return names.split(" and ") == (kept or ["No family"]) and int(of) == len(cells)

    def others(listed, of):
        read = dict(entry.rsplit(" at ", 1) for entry in listed.split(", "))
        return int(of) == len(cells) and read == {label: str(n) for label, n in wrong.items() if n}

    def slopes(label, n, of):
        fits = [r["least_slope"] for rows in cells.values() for r in rows[family[label]]]
        return (int(n), int(of)) == (sum(slope >= -1e-9 for slope in fits), len(fits))

    def lower(one, first, n, of, where, second, m, where_too):
        def found(other):
            return [s for s, rows in cells.items() if np.mean([r["nrmse"] for r in rows[family[one]]])
                    < np.mean([r["nrmse"] for r in rows[family[other]]])]
        a, b = found(first), found(second)
        return (int(n), int(of), where, int(m), where_too) == (
            len(a), len(cells), by_function(a, len(cells)), len(b), by_function(b, len(cells)))

    return {
        r"(.+) keeps? the direction at all (\d+) settings, on every line of every draw\.": keeps,
        r"The other families go the wrong way somewhere: (.+) of the (\d+) settings\.": others,
        r"The slopes of the fitted quadratic, (.+), at the corners show that it keeps the direction over the "
        r"whole square in (\d+) of its (\d+) fits\.": slopes,
        r"(.+) has a lower error than (.+) at (\d+) of the (\d+) settings(?: \((.+?)\))?, and than (.+?) at "
        r"(\d+)(?: \((.+)\))?\.": lower}


def false_ones(said, meanings):
    """The sentences that are not true, or that say something no form here knows."""
    out = []
    for sentence in said:
        read = [(true, re.fullmatch(form, sentence)) for form, true in meanings.items()]
        if [true(*match.groups()) for true, match in read if match] != [True]:
            out.append(sentence)
    return out


@pytest.mark.parametrize("module, meanings, count, pairs", [
    (page_bands, meanings_on_bands, 6, [("S3", "S6Q"), ("S1", "S3")]),
    (page_monotone, meanings_on_directions, 4, [("S6b", "S6m"), ("S3", "S8")])])
def test_every_sentence_of_a_page_is_true_of_its_rows(module, meanings, count, pairs):
    """And it is built from them: of two families with swapped results the page says other things, which
    are true again, while what it said before is not."""
    said = sentences(module.render(TABLES))
    assert len(said) == count and false_ones(said, meanings(TABLES)) == []
    for pair in pairs:
        docs = swapped(module.PROBLEMS, *pair)
        assert false_ones(sentences(module.render(docs)), meanings(docs)) == []
        assert false_ones(said, meanings(docs))


def test_what_the_texts_say_a_miss_costs():
    times = "%g times the distance" % (2.0 / (1.0 - bands.LEVEL))
    assert times in README and times in " ".join(page_bands.HOW_TO_READ.split())


# --------------------------------------------------------------------------- #
# what README.md and the pages say was run, put together from the code
# --------------------------------------------------------------------------- #
WORDS = {2: "two", 3: "three", 5: "five", 9: "nine", 10: "ten"}
PAGE_OF = {name: " ".join((BENCH / "results" / name).read_text(encoding="utf-8").split())
           for name in ("bands.txt", "monotone.txt")}


def listed(names):
    return "%s and %s" % (", ".join(names[:-1]), names[-1])


def what_was_run():
    """[(text, sentence)]: every setting, size and limit that README.md and the pages name, as the code has it."""
    (none, _), (even, _), (first, last) = bands.NOISE
    assert none == 0.0 and first != last
    ends = ("quiet", "loud") if first < last else ("loud", "quiet")
    leaf, part = families.QUANTILE_FOREST[2][0][1]().leaf, round(1 / bands.QUARTER)
    lines, points, d = monotone.SWEEPS["n_sweeps"], monotone.SWEEPS["n_points"], PROBLEMS[DIRECTIONS[0]].base.d
    small, large = sorted({n for name in DIRECTIONS for n, _ in PROBLEMS[name].cases})
    new, rounding = "{:,}".format(inputs.SIZES["n_test"]), round(-math.log10(tables.FLOOR))
    share = "%g %%" % (100 * even)
    sentences = [
        "S6Q with the %g %% and the %g %% quantile of the training outputs that share leaves with the query" % (
            100 * (0.5 - 0.5 * bands.LEVEL), 100 * (0.5 + 0.5 * bands.LEVEL)),
        "ask each of the %s for a band that should hold %g %% of the new observations." % (
            WORDS[len(TABLES[BANDS[0]]["families"])], 100 * bands.LEVEL),
        "They are run on Latin hypercubes of %d and %d points, without noise, with %s everywhere, and with "
        "noise that grows along x0 from %g %% of the range to %g %%." % (
            *sorted({s.n for s in bands.SETTINGS}), share, 100 * first, 100 * last),
        "so there are %s at every setting," % WORDS[bands.DRAWS],
        "as means over the %s draws:" % WORDS[bands.DRAWS],
        "share of %s new observations inside the band; one that misses it by less than one part in 10^%d of "
        "the range counts as inside" % (new, rounding),
        "the same where x0 is below 1/%d and above %d/%d: the %s and the %s quarter where the noise grows." % (
            part, part - 1, part, *ends),
        "the draws and the leaves of %s points had all been tried before this run" % WORDS[leaf],
        "| S6Q | quantile forest: S6a's forest with leaves of at least %s points," % WORDS[leaf],
        "| S6m | S6b with its trees held to a direction along every input | the %s of S6b;" % WORDS[
            len(families.monotone_trees((1, 1))[2])],
        "follow every family along %d fixed lines, %d along each input, at %d points a line." % (
            lines, lines // d, points),
        "They are run on Latin hypercubes at %s settings: `linear` at %d points without noise and with %s, "
        "and at %d with %s; `quad-int` at %d and %d points, both without noise and with %s; `step` at %d "
        "points without noise and with %s." % (
            WORDS[sum(len(PROBLEMS[name].cases) for name in DIRECTIONS)],
            small, share, large, share, small, large, share, large, share),
        "Each has %s training draws." % WORDS[monotone.DRAWS],
        "mean over the %d lines." % lines,
        "on %s inputs and at most %d points:" % (WORDS[d], large),
        "%s: the same number to three digits." % listed(tables.PRINT_PRECISION),
        "%s: within 1 %%, and within one line in a count of 20." % listed(tables.ONE_PERCENT)]
    on_bands = [
        "central %g %% bands | %d settings of %s functions | %d training draws each, Latin hypercubes | %d new "
        "observations a draw" % (100 * bands.LEVEL, len(BANDS) * len(bands.SETTINGS) // bands.DRAWS,
                                 WORDS[len(BANDS)], bands.DRAWS, inputs.SIZES["n_test"]),
        "mean of the training draws; a %g %% band is meant to hold %g of them. lowest and highest: the single "
        "draws." % (100 * bands.LEVEL, bands.LEVEL),
        "x0<1/%d and x0>%d/%d: the same," % (part, part - 1, part),
        "Where the noise grows, the first is the %s quarter and the last the %s one." % ends,
        "by less than one part in 1e%d of the range is counted as inside." % rounding]
    on_directions = [
        "%d settings of %s functions | %d training draws each, Latin hypercubes | %d lines of %d points, %d "
        "along each input" % (sum(len(PROBLEMS[name].cases) for name in DIRECTIONS), WORDS[len(DIRECTIONS)],
                              monotone.DRAWS, lines, points, lines // d),
        "mean over %d such lines and the training draws" % lines,
        "worst line : the most any one line of any draw travels the wrong way,",
        "least slope : S1 only: the smallest slope of the fitted quadratic over the whole square,",
        "at %s random points," % new,
        "A travel of less than one part in 1e%d of the range is rounding and counts as none." % rounding]
    return ([(README, s) for s in sentences] + [(PAGE_OF["bands.txt"], s) for s in on_bands]
            + [(PAGE_OF["monotone.txt"], s) for s in on_directions])


def test_the_texts_say_what_was_run():
    assert [s for text, s in what_was_run() if s not in text] == []
    # The sentences on the nine settings and on the two directions stand here as they are written.
    noise = 0.05
    assert {name: (PROBLEMS[name].direction, PROBLEMS[name].cases) for name in DIRECTIONS} == {
        "linear-monotone": ((1, -1), ((50, 0.0), (50, noise), (200, noise))),
        "quad-int-monotone": ((1, 1), ((50, 0.0), (50, noise), (200, 0.0), (200, noise))),
        "step-monotone": ((1, 1), ((200, 0.0), (200, noise)))}
    assert "`linear` rises with x0 and falls with x1. `quad-int` and `step` rise with both inputs." in README


@pytest.mark.parametrize("module, name, other", [
    (bands, "LEVEL", 0.8), (bands, "DRAWS", 5), (bands, "QUARTER", 0.5),
    (bands, "NOISE", ((0.0, 0.0), (0.05, 0.05), (0.09, 0.01))), (monotone, "DRAWS", 2),
    (monotone, "SWEEPS", {"n_sweeps": 20, "n_points": 201}), (tables, "FLOOR", 1e-6),
    (tables, "ONE_PERCENT", ("S3", "S5", "S6a")), (inputs, "SIZES", {**inputs.SIZES, "n_test": 1000})])
def test_a_text_that_says_something_else_was_run_is_noticed(module, name, other, monkeypatch):
    monkeypatch.setattr(module, name, other)
    assert [s for text, s in what_was_run() if s not in text]


def test_lower_is_better_as_the_texts_say():
    """The score grows with the width of a band, and with the distance of a miss."""
    X = np.array([[0.1, 0.5], [0.4, 0.5], [0.6, 0.5], [0.9, 0.5]])

    def score(half, last):
        y = np.array([0.0, 0.2, 0.4, last])
        return bands.band_metrics(np.full(4, -half), np.full(4, half), X, y, 1.0)["score"]

    assert score(3.0, 3.0) < score(4.0, 3.0) and score(3.0, 3.0) < score(3.0, 4.0)
    assert "Lower is better" in README and "lower is better" in PAGE_OF["bands.txt"]
