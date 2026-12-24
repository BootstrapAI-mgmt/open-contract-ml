"""The nine worked cells: each generator writes its dataset again, and the words agree with the numbers.

In every folder of examples/worked-cells/ the committed sample-dataset.csv is what the generator beside it
writes, and data contract, template and dataset have the same columns. Two cells are held to more:

- drag-lift: the parts catalog on the page is the generator's, a part named by its code or given by its
  attributes is the same part, and the numbers in the contract come out of the build-up.
- pipe-pressure-loss: a fresh run of compare_families.py prints results.txt, and the walkthrough has no number
  that is not on that page or a setting of the script.

The cells do not ship in the source archive, so this file does not either.
"""

from __future__ import annotations

import csv
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
from itertools import combinations
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("sklearn")
from threadpoolctl import threadpool_info, threadpool_limits  # noqa: E402  (scikit-learn needs it too)

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
WORKED = EXAMPLES / "worked-cells"
BENCH = EXAMPLES / "falsifier-benchmark"
GLIDER, PIPE = WORKED / "drag-lift", WORKED / "pipe-pressure-loss"

NAMES = ("drag-from-shape", "drag-lift", "injection-warpage", "motor-torque-efficiency", "peak-stress",
         "peak-temperature", "pipe-pressure-loss", "plate-temperature-field", "temperature-field")
#: The generators that write the committed bytes. The other seven end their lines with CR LF.
BYTE_FOR_BYTE = {"drag-lift", "pipe-pressure-loss"}
#: What a generator has to be told to write the committed file.
OPTIONS = {"plate-temperature-field": ("--rows", "500")}


def load(path):
    """A script of a cell, under a name of its own: the nine generators have the same file name."""
    name = "worked_cell_" + re.sub(r"\W", "_", path.relative_to(WORKED).as_posix())
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(*args, cwd):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, *map(str, args)], cwd=cwd, env=env, capture_output=True,
                          text=True, encoding="utf-8")
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


def flat(text):
    return " ".join(text.split())


def missing(sentences, text):
    return [s for s in sentences if flat(s) not in flat(text)]


def table_of(cell):
    """The rows of a committed dataset that has numbers only."""
    lines = (cell / "data" / "sample-dataset.csv").read_text(encoding="utf-8").splitlines()
    return [[*map(float, line.split(","))] for line in lines[1:]]


# ------------------------------------------------------------------------------- all nine cells
def test_there_are_nine_cells():
    assert sorted(p.name for p in WORKED.iterdir() if p.is_dir()) == list(NAMES)


def test_neither_the_cells_nor_this_file_ship():
    lines = (EXAMPLES.parent / "MANIFEST.in").read_text(encoding="utf-8").splitlines()
    assert "exclude tests/test_worked_cells.py" in lines
    assert [line for line in lines if "worked-cells" in line or line.split()[:2] == ["graft", "examples"]] == []


@pytest.mark.parametrize("name", NAMES)
def test_the_generator_writes_the_committed_dataset(name, tmp_path):
    data = WORKED / name / "data"
    run(data / "synthesize_sample.py", "--out", tmp_path / "again.csv", *OPTIONS.get(name, ()), cwd=tmp_path)
    again, committed = (tmp_path / "again.csv").read_bytes(), (data / "sample-dataset.csv").read_bytes()
    assert again.replace(b"\r\n", b"\n") == committed
    assert (again == committed) == (name in BYTE_FOR_BYTE)


COLUMN = re.compile(r"^\| *(\d+)(?: *\.\. *(\d+))? *\| *`(\w+)`(?: *\.\. *`(\w+)`)? *\| *([^|]+?) *\|", re.M)


def columns_of_contract(name):
    """[(column, role)] in the order of the contract's tables, whose numbers must run 1, 2, 3 and on."""
    out = []
    text = (WORKED / name / "data" / "data-contract.md").read_text(encoding="utf-8")
    for first, last, column, end, role in COLUMN.findall(text):
        columns = [column]
        if end:
            stem, start = re.fullmatch(r"(\w+_)(\d+)", column).groups()
            stop = int(re.fullmatch(stem + r"(\d+)", end)[1])
            columns = ["%s%0*d" % (stem, len(start), i) for i in range(int(start), stop + 1)]
        assert (int(first), int(last or first)) == (len(out) + 1, len(out) + len(columns)), column
        out += [(column, role.strip("*")) for column in columns]
    return out


@pytest.mark.parametrize("name", NAMES)
def test_contract_template_and_dataset_have_the_same_columns(name):
    contract = columns_of_contract(name)
    template, dataset = ([*csv.reader((WORKED / name / "data" / file).read_text(encoding="utf-8").splitlines())]
                         for file in ("template.csv", "sample-dataset.csv"))
    assert template[0] == [column for column, _ in contract]
    assert dataset[0] == [column for column, role in contract if role != "optional"]
    assert [column for column, role in contract if role == "optional"] == ["notes"]
    assert {len(row) for row in template} == {len(contract)}
    assert {len(row) for row in dataset} == {len(contract) - 1}


#: What the end of a column's name says of its unit. A ratio and a coefficient have none.
UNITS = {"m": "m", "mm": "mm", "m2": "m²", "h": "m³/h", "kpa": "kPa", "ms": "m/s", "deg": "°"}


def unit_of(name):
    return UNITS.get(name.split("_")[-1], "1")


@pytest.mark.parametrize("cell", [GLIDER, PIPE], ids=lambda cell: cell.name)
def test_the_ranges_of_the_contract_are_those_of_the_formulas(cell):
    """The committed rows fill the ranges of the inputs, and 5,000 rows fill those of the outputs."""
    text = (cell / "data" / "data-contract.md").read_text(encoding="utf-8").replace("−", "-").replace("+", "")
    ranges = re.findall(r"^\| (\d+) \| `(\w+)` \| ([^|]+) \| [^|]+ \| ([^|]+) \| (-?[\d.]+) – (-?[\d.]+) \|$",
                        text, re.M)
    rows = [*csv.reader((cell / "data" / "sample-dataset.csv").read_text(encoding="utf-8").splitlines())][1:]
    more = load(cell / "data" / "synthesize_sample.py").make_rows(5000, 1)
    assert len(ranges) == 4
    for number, name, role, unit, low, high in ranges:
        low, high, values = float(low), float(high), [float(row[int(number) - 1]) for row in rows]
        if role != "input":
            values += [row[int(number) - 1] for row in more]
        room = (0.01 if role == "input" else 0.1) * (high - low)
        assert low <= min(values) <= low + room and high - room <= max(values) <= high, name
        assert unit == unit_of(name), name


# ------------------------------------------------------------------------------- formulas, as printed
SIGNS = {"−": "-", "×": "*", "²": "^2", "³": "^3", "⁴": "^4", "₁₀": "10", "[": "(", "]": ")", "^": "**",
         "π": " pi ", "θ": " theta ", "ρ": " rho ", "μ": " mu ", "ν": " nu ", "ε": " e "}
FUNCTIONS = {"log10": math.log10, "sin": math.sin}


def value_of(printed, **names):
    """The value of a formula as a contract or a docstring prints it, such as '2π / (1 + 2/A)'."""
    for sign, plain in SIGNS.items():
        printed = printed.replace(sign, plain)
    out, before = "", "("
    tokens = re.findall(r"\d+(?:\.\d+)?|[A-Za-z_]\w*|\*\*|[-+*/()]", printed)
    for token in tokens:
        if re.match(r"[\w(]", token) and re.match(r"[\w)]", before) and before not in FUNCTIONS:
            out += "*"                                                         # 'V c' is a product
        out += "(%s)" % token if before in FUNCTIONS and token != "(" else token
        before = token
    return eval(out, {"__builtins__": {}}, {"pi": math.pi, **FUNCTIONS, **names})


def printed_in(text, *patterns):
    """What each pattern finds in the text; every one is found once."""
    found = [re.findall(pattern, flat(text)) for pattern in patterns]
    assert [len(f) for f in found] == [1] * len(patterns), (patterns, found)
    return [f[0] for f in found]


def contract_and_docstring(cell, module):
    return (cell / "data" / "data-contract.md").read_text(encoding="utf-8"), module.__doc__


def test_the_printed_formulas_of_the_glider_are_the_ones_it_uses(glider):
    contract, docstring = contract_and_docstring(GLIDER, glider)
    sources = [re.findall(r"\[([A-Z][a-z]+\d{4})\]", text) for text in (contract, docstring)]
    assert sources[0] == sources[1] and len(sources[0]) == 7
    for text, patterns in (
            (contract, (r"C_f = (.+?), with", r"Re = (V c / ν)", r"wing and tail \| (.+?) \|",
                        r"of the body \| (.+?), with", r"a = (.+?) per radian", r"A = (.+?) \|",
                        r"no lift by (.+?) degrees", r"cos θ = (.+?) and", r"comes with lift \| (.+?) on the")),
            (docstring, (r"Cf = (.+?), ", r"Re = (V c / nu)", r"wing and tail (.+?) \[", r"body (.+?), F =",
                         r" a = (.+?), A", r"A = (.+?) \[", r" k = (.+?), cos", r"cos theta = (.+?) \[",
                         r"drag of the lift (.+?) \["))):
        friction, reynolds, surface, body, slope, aspect, flap, cosine, induced = printed_in(text, *patterns)
        for speed, length in ((30.0, 0.7), (45.0, 6.6)):
            re_number = value_of(reynolds, V=speed, c=length, nu=glider.AIR_VISCOSITY)
            assert value_of(friction, Re=re_number) == pytest.approx(glider.friction(speed, length), rel=1e-12)
        for t in (0.12, 0.17):
            assert value_of(surface, t=t, c=1.0) == pytest.approx(glider.surface_thickness_factor(t), rel=1e-12)
        for fineness in (4.0, 10.6):
            assert value_of(body, F=fineness) == pytest.approx(glider.body_thickness_factor(fineness), rel=1e-12)
        for span, area in ((15.0, 10.5), (18.0, 11.8)):
            a = value_of(aspect, span=span, area=area)
            assert a == span ** 2 / area and value_of(slope, A=a) == pytest.approx(glider.lift_slope(a), rel=1e-12)
        for share in (0.15, 0.22):
            theta = math.acos(value_of(cosine, E=share))
            assert value_of(flap, theta=theta) == pytest.approx(glider.flap_effect(share), rel=1e-12)
        # CL^2 / (pi e A), against two gliders that differ in their span efficiency alone
        row = {**by_attributes(glider, STANDARD), "speed_ms": 30.0, "angle_of_attack_deg": 2.0}
        (cd, cl), (cd_low, _) = (glider.coefficients({**row, "span_efficiency": e}) for e in (0.95, 0.5))
        name = "C_L" if text is contract else "CL"
        drag = [value_of(induced, **{name: cl}, e=e, A=15.0 ** 2 / 10.5) for e in (0.95, 0.5)]
        assert cd_low - cd == pytest.approx(drag[1] - drag[0], rel=1e-9)


def test_the_printed_formulas_of_the_pipe_are_the_ones_it_uses(pipe):
    contract, docstring = contract_and_docstring(PIPE, pipe)
    for text, patterns in (
            (contract, (r"V = (.+?) \|", r"Re = (.+?) \|", r"1/√f = (.+?) \| \[Haaland1983\] \|",
                        r"Δp = (.+?) \| Darcy and Weisbach, \[White2015\] \|")),
            (docstring, (r"V = (.+?) and", r"Re = (.+?)\. ", r"1 / sqrt\(f\) = (.+?) Haaland \[Haaland1983\]",
                         r"dp = (.+?) Darcy and Weisbach \[White2015\]"))):
        speed, reynolds, root, loss = printed_in(text, *patterns)
        for diameter, flow, roughness in ((0.063, 18.0, 45e-6), (0.110, 12.0, 200e-6)):
            v = value_of(speed, Q=flow / 3600.0, D=diameter)
            re_number = value_of(reynolds, rho=998.0, V=v, D=diameter, mu=0.001)
            f = value_of(root, e=roughness, D=diameter, Re=re_number) ** -2
            kpa = value_of(loss, f=f, L=100.0, D=diameter, rho=998.0, V=v) / 1000.0
            assert re_number == pytest.approx(pipe.reynolds_number(1000 * diameter, flow), rel=1e-12)
            assert f == pytest.approx(pipe.friction_factor(re_number, roughness / diameter), rel=1e-12)
            assert kpa == pytest.approx(pipe.pressure_loss_kpa(1000 * diameter, flow, 1000 * roughness), rel=1e-12)


# ------------------------------------------------------------------------------- the glider
STANDARD = {"wing_section": "SEC-15", "wing_tip": "TIP-15", "flap": "NONE", "tail": "TAIL-T", "landing_gear": "NONE"}


@pytest.fixture(scope="module")
def glider():
    return load(GLIDER / "data" / "synthesize_sample.py")


def by_attributes(glider, row, slots=None):
    """The same row with the attributes of its parts in place of their codes, in all slots or in some."""
    out = dict(row)
    for slot in slots or glider.CATALOG:
        out[slot] = None
        out.update(glider.CATALOG[slot][row[slot]])
    return out


def catalog_on_the_page():
    """({slot: attributes} of the first table, {slot: {code: {attribute: value}}} of the five after it)."""
    text = (GLIDER / "data" / "parts-catalog.md").read_text(encoding="utf-8").replace("−", "-").replace("+", "")
    names, parts = {}, {}
    for slot, attributes, units in re.findall(r"^\| `([a-z_]+)` \| (`.+?`) \| (.+?) \|", text, re.M):
        names[slot] = re.findall(r"`(\w+)`", attributes)
        assert units.split(", ") == [unit_of(name) for name in names[slot]], slot
    for slot, table in re.findall(r"^### (\w+)\n\n((?:\|.*\n)+)", text, re.M):
        head, _, *rows = table.splitlines()
        columns = re.findall(r"`(\w+)`", head)
        for row in rows:
            first, *values = [cell.strip() for cell in row.strip("|").split("|")]
            code = re.match(r"`([\w-]+)`", first)[1]
            parts.setdefault(slot, {})[code] = dict(zip(columns, map(float, values), strict=True))
    return names, parts


def test_the_catalog_on_the_page_is_the_generators(glider):
    names, parts = catalog_on_the_page()
    assert parts == glider.CATALOG and list(parts) == list(glider.CATALOG)
    assert names == {slot: list(next(iter(options.values()))) for slot, options in glider.CATALOG.items()}
    count, spans = sum(map(len, names.values())), {part["wing_span_m"] for part in glider.CATALOG["wing_tip"].values()}
    assert missing([
        "That makes %d attributes." % count,
        "a model has %d inputs." % (count + len(glider.OPERATING_POINT)),
        "A model trained on the table has seen spans of %g m and %g m." % tuple(sorted(spans)),
    ], (GLIDER / "data" / "parts-catalog.md").read_text(encoding="utf-8")) == []
    contract = (GLIDER / "data" / "data-contract.md").read_text(encoding="utf-8")
    for slot, options in glider.CATALOG.items():
        line, = re.findall(r"^\| \d \| `%s` \| .*$" % slot, contract, re.M)
        assert set(re.findall(r"`([A-Z][\w-]*)`", line)) == set(options), slot


def test_the_gliders_in_the_template_can_be_built_and_flown(glider):
    rows = [*csv.DictReader((GLIDER / "data" / "template.csv").read_text(encoding="utf-8").splitlines())]
    assert rows and not any(row[target] for row in rows for target in glider.TARGETS)
    for row in rows:
        glider.coefficients(row)
        assert all(low <= float(row[name]) <= high for name, low, high in glider.OPERATING_POINT), row


def test_the_example_on_the_catalog_page_prints_what_the_page_says():
    text = (GLIDER / "data" / "parts-catalog.md").read_text(encoding="utf-8")
    code, printed = re.search(r"```python\n(.*?)```.*?```text\n(.*?)```", text, re.S).groups()
    assert run("-c", code, cwd=GLIDER / "data") == printed
    assert len(printed.splitlines()) == 3 and printed.splitlines()[0] == printed.splitlines()[1]


def test_either_way_of_giving_a_part_gives_the_committed_answer(glider):
    """Every committed row, with its codes, with all attributes, and with one slot given by its attributes."""
    rows = [*csv.DictReader((GLIDER / "data" / "sample-dataset.csv").read_text(encoding="utf-8").splitlines())]
    slots = list(glider.CATALOG)
    for i, row in enumerate(rows):
        wanted = (float(row["CD"]), float(row["CL"]))
        for given in (row, by_attributes(glider, row), by_attributes(glider, row, slots[i % 5:][:1]),
                      {**by_attributes(glider, row), **dict.fromkeys(slots, "")}):
            drag, lift = glider.coefficients(given)
            assert (round(drag, 5), round(lift, 4)) == wanted


@pytest.mark.parametrize("change, said", [
    ({"wing_span_m": 15.0}, "wing_tip: give its option code or its attributes, not both"),
    ({"wing_tip": None}, "wing_tip: give its option code, or all of wing_span_m, wing_area_m2, span_efficiency"),
    ({"wing_tip": "", "wing_span_m": 15.0, "wing_area_m2": 10.5}, "wing_tip: give its option code, or all of"),
    ({"wing_tip": "TIP-20"}, "wing_tip: no option 'TIP-20' in the catalog; it has TIP-15, TIP-15W, TIP-18"),
    ({"tail": "NONE"}, "tail: no option 'NONE' in the catalog"),
    ({"tail": "TAIL-T", "tail_area_m2": 0.0}, "tail: give its option code or its attributes, not both"),
])
def test_a_part_given_twice_or_by_halves_is_an_error(glider, change, said):
    row = {**STANDARD, "speed_ms": 30.0, "angle_of_attack_deg": 2.0}
    glider.coefficients(row)
    with pytest.raises(ValueError) as error:
        glider.coefficients({**row, **change})
    assert said in str(error.value)


@pytest.mark.parametrize("parts, speed, angle, drag, lift", [
    (("SEC-15", "TIP-15", "NONE", "TAIL-T", "NONE"), 30.0, 2.0, 0.0189650, 0.501504),
    (("SEC-17", "TIP-18", "FLAP-DOWN", "TAIL-V", "GEAR-LEGS"), 45.0, -1.0, 0.0272583, 0.872587),
])
def test_two_gliders_worked_out_apart_from_the_code(glider, parts, speed, angle, drag, lift):
    row = {**dict(zip(glider.CATALOG, parts)), "speed_ms": speed, "angle_of_attack_deg": angle}
    assert glider.coefficients(row) == pytest.approx((drag, lift), rel=1e-4)


def best_glide(glider, tip, section, tail, mass=350.0):
    """The best CL/CD in steady flight at this mass, over the speeds and the angles of the table."""
    row = {**STANDARD, "wing_section": section, "wing_tip": tip, "tail": tail}
    (_, slow, fast), (_, lowest, highest) = glider.OPERATING_POINT
    best = 0.0
    for speed in np.arange(slow, fast + 0.05, 0.1):
        at_0, at_1 = (glider.coefficients({**row, "speed_ms": speed, "angle_of_attack_deg": a})[1] for a in (0.0, 1.0))
        needed = mass * 9.81 / (0.5 * 1.225 * speed ** 2 * glider.REFERENCE_AREA_M2)
        angle = (needed - at_0) / (at_1 - at_0)
        if lowest <= angle <= highest:
            drag, lift = glider.coefficients({**row, "speed_ms": speed, "angle_of_attack_deg": angle})
            best = max(best, lift / drag)
    return best


def test_the_numbers_in_the_gliders_contract(glider):
    rows = [*csv.DictReader((GLIDER / "data" / "sample-dataset.csv").read_text(encoding="utf-8").splitlines())]
    used = {sum(row[slot] == code for row in rows) for slot, options in glider.CATALOG.items() for code in options}
    each, = used
    attributes = sum(len(next(iter(options.values()))) for options in glider.CATALOG.values())
    long_wing = glider.CATALOG["wing_tip"]["TIP-18"]
    glide = {tip: [best_glide(glider, tip, section, tail) for section in glider.CATALOG["wing_section"]
                   for tail in glider.CATALOG["tail"]] for tip in glider.CATALOG["wing_tip"]}
    short = glide["TIP-15"] + glide["TIP-15W"]
    where = glider.INTERFERENCE
    assert where["wing"] == where["body"]
    absent = [slot for slot, options in glider.CATALOG.items() if "NONE" in options]
    assert not any(value for slot in absent for value in glider.CATALOG[slot]["NONE"].values())
    row = {**STANDARD, "speed_ms": 30.0, "angle_of_attack_deg": 2.0}
    up, none, down = (glider.coefficients({**row, "flap": flap})[1] for flap in ("FLAP-UP", "NONE", "FLAP-DOWN"))
    flaps, sections = glider.CATALOG["flap"], glider.CATALOG["wing_section"]
    assert up < none < down and flaps["FLAP-UP"]["flap_angle_deg"] < 0 < flaps["FLAP-DOWN"]["flap_angle_deg"]
    assert max(section["section_zero_lift_deg"] for section in sections.values()) < 0
    assert missing([
        "The sample has %d rows, and each option is in %d of them." % (len(rows), each),
        "`NONE` is allowed for `%s` and `%s` only, and all its attributes are zero." % tuple(absent),
        "is positive with the trailing edge down, which adds lift.",
        "It is negative for a cambered section.",
        "The five codes become %d numbers, and with the speed and the angle of attack the model has %d inputs."
        % (attributes, attributes + len(glider.OPERATING_POINT)),
        "`TIP-18` stands for a span of %g m, an area of %g m² and a span efficiency of %g."
        % tuple(long_wing.values()),
        "`CD` and `CL` are on %g m²" % glider.REFERENCE_AREA_M2,
        "The interference factor is %g for the wing and the body and %g for the tail." % (where["wing"], where["tail"]),
        "The body is %g m long and %g m across and has %g m² of skin. It hides %g m² of the wing."
        % (glider.BODY_LENGTH_M, glider.BODY_DIAMETER_M, glider.BODY_WETTED_M2, glider.COVERED_WING_M2),
        "The tail's section is %g %% thick." % (100 * glider.TAIL_THICKNESS_RATIO),
        "The air's kinematic viscosity ν is %g × 10⁻⁵ m²/s." % (1e5 * glider.AIR_VISCOSITY),
        "flown steadily at a mass of 350 kg with its wheel in and no flap, glides %.0f to %.0f m for each metre of "
        "height on the 15 m wings, and %.0f to %.0f m on the 18 m wing."
        % (min(short), max(short), min(glide["TIP-18"]), max(glide["TIP-18"])),
    ], (GLIDER / "data" / "data-contract.md").read_text(encoding="utf-8")) == []


# ------------------------------------------------------------------------------- the pipe: its table
@pytest.fixture(scope="module")
def pipe():
    return load(PIPE / "data" / "synthesize_sample.py")


@pytest.mark.parametrize("diameter, flow, reynolds, friction, loss", [
    (63.0, 18.0, 100848.7, 0.0209058, 42.6014),
    (102.0, 36.0, 124577.8, 0.0192702, 14.1191),
])
def test_two_pipes_worked_out_apart_from_the_code(pipe, diameter, flow, reynolds, friction, loss):
    """And the contract prints them. Roughness 0.045 mm."""
    found = (pipe.reynolds_number(diameter, flow), pipe.friction_factor(reynolds, 0.045 / diameter),
             pipe.pressure_loss_kpa(diameter, flow, 0.045))
    assert found == pytest.approx((reynolds, friction, loss), rel=1e-5)
    line = "| %g mm | %g m³/h | {:,.0f} | %.5f | %.2f kPa |" % (diameter, flow, friction, loss)
    assert missing([line.format(reynolds)], (PIPE / "data" / "data-contract.md").read_text(encoding="utf-8")) == []


def test_the_numbers_in_the_pipes_contract(pipe):
    contract = (PIPE / "data" / "data-contract.md").read_text(encoding="utf-8")
    rows = table_of(PIPE)
    slowest = min(pipe.reynolds_number(diameter, flow) for diameter, flow, *_ in rows)
    assert slowest > 4000
    assert missing([
        "The lowest in the sample is {:,.0f}.".format(slowest),
        "The sample is a Latin hypercube of %d pipes: each column's range is cut into %d equal parts"
        % (len(rows), len(rows)),
        "L is %g m. For water at about 20 °C the density ρ is taken as %g kg/m³ and the viscosity μ as %g Pa·s."
        % (pipe.LENGTH_M, pipe.DENSITY, pipe.VISCOSITY),
    ], contract) == []
    for column, (name, low, high, _) in zip(zip(*rows), pipe.INPUTS):            # one value in each part
        assert sorted(int(len(rows) * (value - low) / (high - low) * (1 + 1e-12)) for value in column) == pytest.approx(
            range(len(rows)), abs=1), name
    powers = [math.log(pipe.pressure_loss_kpa(1.01 * d, q, e) / pipe.pressure_loss_kpa(d, q, e)) / math.log(1.01)
              for d, q, e, _ in rows]
    assert "about the fifth power" in flat(contract) and -5.5 < min(powers) and max(powers) < -4.5


# ------------------------------------------------------------------------------- the pipe: script and page
PAGE = (PIPE / "results.txt").read_text(encoding="utf-8")
WALKTHROUGH = (PIPE / "WALKTHROUGH.md").read_text(encoding="utf-8")
COLUMNS = {1: ("r2", "typical", "worst"), 2: ("near", "off", "furthest"),
           3: ("right", "stays", "too small", "too big", "wrong way")}
FIT = re.compile(r"(S\w+(?:, 255 bins)?) +(?:quadratic|Gaussian process|random forest|boosted trees) +(\d+) +(.+)")
NUMBER = r"-?\d+(?:\.\d+)?"
FEW, MANY = 240, 2400

#: OpenBLAS's names for the processors whose routines gave the page to the last digit, on Windows.
TRIED = {"Nehalem", "Sandybridge", "Haswell", "Zen"}
#: What a run on Linux with scikit-learn 1.9.0 printed for S6b. Every other line of parts 1 to 3 was the page's.
WITH_1_9_0 = """
S6b            boosted trees       240      0.9938      5.63 %      17.9 %
S6b            boosted trees      2400      0.9986      2.06 %      15.0 %
S6b, 255 bins  boosted trees      2400      0.9987      2.58 %      12.0 %
S6b            boosted trees       240          57     0.71 mm     2.58 mm
S6b            boosted trees      2400          86     0.37 mm     1.81 mm
S6b, 255 bins  boosted trees      2400          90     0.35 mm     1.55 mm
S6b            boosted trees       240          0         85          0         15          0
S6b            boosted trees      2400          0         85          0         15          0
S6b, 255 bins  boosted trees      2400         11         69          0         20          0
"""


def part(text, number):
    """The lines of one numbered part of a page, its heading first."""
    return re.search(r"^%d\. .*?(?=^\d\. |\Z)" % number, text, re.M | re.S)[0].splitlines()


def fits_of(text):
    """{(family, rows): {column: number}}, from the first three parts of a page."""
    out = {}
    for number, names in COLUMNS.items():
        for line in part(text, number):
            found = FIT.fullmatch(line)
            if found:
                numbers = map(float, re.findall(NUMBER, found[3]))
                out.setdefault((found[1], int(found[2])), {}).update(zip(names, numbers, strict=True))
    return out


def one_pipe_of(text):
    """({family: (diameter, loss)}, the lines of the table around the answer as numbers), from part 4 of a page."""
    lines = part(text, 4)[1:]
    answers = {line.split("  ")[0]: tuple(map(float, re.findall(NUMBER, line)[-2:])) for line in lines
               if line.endswith("kPa") and line[0] != " "}
    around = [line for line in lines if line.startswith("    ") and " mm" in line]
    return answers, [[*map(float, re.findall(NUMBER, line))] for line in around]


def beyond_the_limits(fresh, page):
    """Where a fresh run is further from the page than another version or processor explains."""
    def words(text):
        return [re.sub(NUMBER, "#", re.sub("^(held   |refuted)", "", line)).split() for line in text.splitlines()[2:]]

    def without_a_model(text):
        return re.findall(r"^(?:\d\. |questions |the formula).*$", text, re.M)
    out = [] if words(fresh) == words(page) else ["the words"]
    out += [] if without_a_model(fresh) == without_a_model(page) else ["the questions or the formula's answers"]
    new, old = fits_of(fresh), fits_of(page)
    for key, numbers in old.items():
        # S6b has more room: scikit-learn 1.9.0 puts its bins elsewhere. S3 is off by next to nothing.
        trees = key[0].startswith("S6b")
        for name, value in numbers.items():
            if name == "r2":
                same = abs(new[key][name] - value) <= (0.005 if trees else 0.001)
            elif name in ("near", *COLUMNS[3]):
                same = abs(new[key][name] - value) <= (15 if trees else 5)
            else:
                times = 2.0 if trees else 3.0 if key[0] == "S3" else 1.1
                same = value / times - 0.02 <= new[key][name] <= value * times + 0.02
            if not same:
                out.append((*key, name))
    (new, new_table), (old, old_table) = one_pipe_of(fresh), one_pipe_of(page)
    out += [(family, "one pipe") for family, (diameter, _) in old.items()
            if abs(new[family][0] - diameter) > {"S6a": 0.5, "S6b": 1.0}.get(family, 0.02)]
    return out + [("around", i) for i, (a, b) in enumerate(zip(new_table, old_table, strict=True))
                  if max(abs(x - y) for x, y in zip(a[:3], b)) > 0.03 or abs(a[3] / b[3] - 1.0) > 0.2]


@pytest.fixture(scope="module")
def script():
    return load(PIPE / "compare_families.py")


@pytest.fixture(scope="module")
def fresh(tmp_path_factory):
    """The page of a run in a copy of the folder, which has nothing else of the repository beside it."""
    copy = shutil.copytree(PIPE, tmp_path_factory.mktemp("elsewhere") / "pipe")
    (copy / "results.txt").unlink()
    printed = run(copy / "compare_families.py", "--write", cwd=copy.parent)
    assert (copy / "results.txt").read_bytes() == printed.encode("utf-8")
    return printed


def test_a_fresh_run_prints_the_page(fresh):
    """To the last digit with the versions of the page where that was tried, else within the limits."""
    routines = {lib.get("architecture") for lib in threadpool_info() if lib["internal_api"] == "openblas"}
    if sys.platform == "win32" and routines <= TRIED and fresh.splitlines()[1] == PAGE.splitlines()[1]:
        assert fresh == PAGE
    assert beyond_the_limits(fresh, PAGE) == []
    refuted = [line for line in part(fresh, 5) if line.startswith("refuted")]
    if re.search(r"scikit-learn 1\.[89]\.", fresh):
        assert refuted == []
    # the one expectation that held only just: with other versions it may not
    assert [line for line in refuted if "less than twice that of S1" not in line] == []


def with_lines(page, lines):
    """The page with these lines of fits in place of its own."""
    for line in lines.strip().splitlines():
        number = 1 if "%" in line else 2 if "mm" in line else 3
        old, = [other for other in part(page, number) if (found := FIT.fullmatch(other))
                and found.group(1, 2) == FIT.fullmatch(line).group(1, 2)]
        page = page.replace(old, line, 1)
    return page


def test_the_limits_let_another_version_pass():
    other = with_lines(PAGE, WITH_1_9_0)
    assert other != PAGE and fits_of(other)["S6b", FEW]["stays"] == 85 and beyond_the_limits(other, PAGE) == []


@pytest.mark.parametrize("old, new", [
    ("0.9896", "0.9876"), ("0.9984      2.61", "0.9884      2.61"), ("7.97 %", "9.97 %"), ("6.13 %", "13.13 %"),
    ("0.13 mm", "0.18 mm"), ("76.65 mm", "76.75 mm"), ("77.81 mm", "78.81 mm"), ("20.90 kPa", "20.95 kPa"),
    ("22.83 kPa\n    76.00", "12.83 kPa\n    76.00"), ("0         88", "20         68"),
    ("too big", "too long"), ("typical       worst", "worst       typical"), ("grows", "falls"),
    ("0.13 to 0.23 mm", "0.13 to 0.24 mm"), ("range: 0", "range: 1"),
    ("76.42 mm             20.00", "76.43 mm             20.00"),
])
def test_the_limits_notice_a_changed_number_and_a_changed_word(old, new):
    assert old in PAGE and beyond_the_limits(PAGE.replace(old, new, 1), PAGE)


def test_the_limits_notice_two_lines_that_swap_their_numbers():
    """All but four pairs, whose numbers are the same or nearly so."""
    unnoticed = []
    for number in COLUMNS:
        for a, b in combinations([line for line in part(PAGE, number) if FIT.fullmatch(line)], 2):
            swapped = PAGE.replace(a, "@", 1).replace(b, b[:38] + a[38:], 1).replace("@", a[:38] + b[38:], 1)
            if not beyond_the_limits(swapped, PAGE):
                unnoticed.append((number, *(" ".join(FIT.fullmatch(line).group(1, 2)) for line in (a, b))))
    assert unnoticed == [(1, "S6b 2400", "S6b, 255 bins 2400"), (2, "S6b 2400", "S6b, 255 bins 2400"),
                         (3, "S1 240", "S3 240"), (3, "S6b 240", "S6b 2400")]


def test_the_page_agrees_with_itself(pipe):
    fits = fits_of(PAGE)
    assert list(fits) == [("S1", FEW), ("S3", FEW), ("S6a", FEW), ("S6b", FEW), ("S6a", MANY), ("S6b", MANY),
                          ("S6b, 255 bins", MANY)]
    assert all(sum(f[kind] for kind in COLUMNS[3]) == 100 for f in fits.values())
    assert "questions without an answer inside the table's range: 0" in PAGE
    few = {family: numbers for (family, rows), numbers in fits.items() if rows == FEW}

    def each(name, form="%d"):
        return ", ".join("%s %s" % (family, form % numbers[name]) for family, numbers in few.items())
    found = [line.split("found: ")[1] for line in part(PAGE, 5) if "found: " in line]
    more, finer = fits["S6b", MANY], fits["S6b, 255 bins", MANY]
    assert found == [each("r2", "%.4f"), each("near"), each("right"), "%d" % few["S6b"]["stays"], each("right"),
                     "S6b %.2f %%, S1 %.2f %%" % (more["typical"], few["S1"]["typical"]), "%d" % more["stays"],
                     "%d and %d" % (finer["stays"], more["stays"]), "%d and %d" % (finer["right"], few["S1"]["right"])]
    assert [line[:9].strip() for line in part(PAGE, 5)[2::2]] == ["held"] * 9
    answers, table = one_pipe_of(PAGE)
    assert answers["the formula"][1] == 20.0
    for family, (diameter, loss) in answers.items():                            # a hundredth of a mm is 0.013 kPa here
        assert pipe.pressure_loss_kpa(diameter, 20.0, 0.05) == pytest.approx(loss, abs=0.012), family
    for diameter, loss, *_ in table:
        assert round(pipe.pressure_loss_kpa(diameter, 20.0, 0.05), 2) == loss


@pytest.mark.parametrize("fit, name, holds, fails, refuted", [
    (("S6a", FEW), "r2", 0.97, 0.9699, [1]), (("S6a", FEW), "near", 99, 100, [2]), (("S3", FEW), "near", 52, 51, [2]),
    (("S1", FEW), "right", 95, 94, [3]), (("S3", FEW), "right", 95, 94, [3]), (("S6b", FEW), "stays", 60, 59, [4]),
    (("S6a", FEW), "right", 1, 0, [5]), (("S6a", FEW), "right", 99, 100, [5]),
    (("S6b", MANY), "typical", 2.65, 2.66, [6]), (("S6b", MANY), "stays", 60, 59, [7, 8]),
    (("S6b, 255 bins", MANY), "stays", 89, 90, [8]), (("S6b, 255 bins", MANY), "right", 99, 100, [9]),
])
def test_an_expectation_fails_where_its_sentence_says(script, fit, name, holds, fails, refuted):
    """The page with one number changed, to the last value that holds and to the first that does not."""
    for value, wanted in ((holds, []), (fails, refuted)):
        fits = fits_of(PAGE)
        fits[fit][name] = value
        assert [i for i, (_, held, _) in enumerate(script.expectations(fits), start=1) if not held] == wanted


def test_the_families_are_those_of_the_benchmark(script):
    """The same predictions from the same rows, and the same names for the same ids."""
    sys.path.insert(0, str(BENCH))
    try:
        from shared import families
    finally:
        sys.path.remove(str(BENCH))
    table = np.array(script.make_rows(FEW, 5))
    x, y = (table[:, :-1] - script.LOW) / (script.HIGH - script.LOW), np.log(table[:, -1])
    points = np.random.default_rng(1).uniform(script.LOW, script.HIGH, (300, 3))
    theirs = {key: configurations for key, _, configurations in families.family_registry(3, False)}
    with threadpool_limits(1):
        for family, rows in script.FITS:
            if rows == FEW:
                model = families.cv_select_and_fit(family, theirs[family], x, y, 1.0, 3, False)[0]
                mine = script.fit(script.FAMILIES[family][1], table[:, :-1], table[:, -1])(*points.T)
                wanted = np.exp(model.predict((points - script.LOW) / (script.HIGH - script.LOW)))
                assert mine == pytest.approx(wanted, rel=1e-9), family
    finer, coarse = ([make().get_params() for make in script.FAMILIES[name][1]] for name in ("S6b, 255 bins", "S6b"))
    assert finer == [{**settings, "max_bins": 255} for settings in coarse]
    named, benchmark = (dict(re.findall(r"^\| (S\w+) \| ([^|]+?) \| ", text, re.M))
                        for text in (WALKTHROUGH, (BENCH / "README.md").read_text(encoding="utf-8")))
    assert list(named) == ["S1", "S3", "S6a", "S6b"]
    assert [key for key, name in named.items() if not benchmark[key].startswith(name)] == []


def test_a_step_is_judged_as_the_walkthrough_says(script):
    """A model whose answer moves by a known share of the right step lands in the class that these words name."""
    assert missing([
        'A step is "right" if it is between half and twice the step the formula takes.',
        'An answer "stays" if it moves by less than a tenth of that step.',
    ], WALKTHROUGH) == []
    flow, roughness, limit = (values[:12] for values in script.questions())
    start = script.diameter_for(script.formula, flow, roughness, limit)
    loss = script.formula(start, flow, roughness)
    assert (loss <= limit).all() and (script.formula(start - script.FINEST, flow, roughness) > limit).all()
    for share, kind in ((0.08, "stays"), (0.12, "too small"), (0.47, "too small"), (0.53, "right"), (1.0, "right"),
                        (1.95, "right"), (2.05, "too big"), (9.0, "too big")):
        counts = script.ask(lambda d, q, e: script.formula(np.clip(start + (d - start) / share, 20.0, 400.0), q, e),
                            flow, roughness, limit)
        assert counts[kind] == 12 and counts["near"] == 12, (share, kind, counts)


def test_a_limit_out_of_reach_has_no_answer(script):
    """Five questions whose limit no diameter in the table's range meets, or every one does."""
    flow, roughness, limit = (values[:12] for values in script.questions())
    limit = np.r_[1000.0, 1000.0, 1000.0, 0.001, 0.001, limit[5:]]
    assert np.isnan(script.diameter_for(script.formula, flow, roughness, limit)).tolist() == [True] * 5 + [False] * 7
    counts = script.ask(script.formula, flow, roughness, limit)
    assert (counts["unanswered"], counts["near"], counts["right"], counts["stays"]) == (5, 7, 7, 0)


# ------------------------------------------------------------------------------- the pipe: the walkthrough
def results_in_words(script):
    """Every sentence of the walkthrough that states a result, written from the numbers of the page."""
    fits, (answers, table) = fits_of(PAGE), one_pipe_of(PAGE)
    few = {family: numbers for (family, rows), numbers in fits.items() if rows == FEW}
    more, finer = {family: fits[family, MANY] for family in ("S6a", "S6b")}, fits["S6b, 255 bins", MANY]

    def those(name, value):
        return " and ".join(family for family, numbers in few.items() if numbers[name] == value)
    near, steps = those("near", 100), those("right", 100)
    never, = [family for family, numbers in few.items() if numbers["right"] == 0]
    for name in ("typical", "off"):                                             # the same order in both tables
        assert sorted(few, key=lambda family: few[family][name]) == ["S3", "S1", "S6b", "S6a"]
        assert more["S6b"][name] < more["S6a"][name]
        assert all(more[family][name] < few[family][name] / 2 for family in more)
    assert min(numbers["r2"] for numbers in few.values()) > 0.98 and more[never]["r2"] > few[never]["r2"]
    assert few[never]["too big"] + few[never]["stays"] == 100
    assert more[never]["right"] == 0 and more[never]["stays"] >= few[never]["stays"]
    assert finer["stays"] < more["S6b"]["stays"] and finer["right"] > 0
    falling = [column for column in range(1, 4) if all(a[column] > b[column] for a, b in zip(table, table[1:]))]
    assert falling == [1, 2]                                                    # the formula and S1, not S6b
    stairs = [row[3] for row in table]
    before, after = sorted(set(stairs))[1::-1]
    assert stairs[-stairs.count(after):] == [after] * 4 and stairs.count(before) == 3
    step = json.loads((BENCH / "results" / "step.json").read_text(encoding="utf-8"))["rows"]
    errors = [[row["nrmse"] for row in step if row["n"] == 800 and row["family"] == family]
              for family in ("S1", "S6a", "S6b")]
    assert len(errors[0]) == 2 and all(max(a, b) < base / 2 for base, a, b in zip(*errors, strict=True))
    low, high = re.findall(NUMBER, part(PAGE, 3)[0])[-2:]
    return [
        "The usual score hardly tells the four apart. The second job does.",
        "Judged by that score alone, there is little to choose between the four.",
        "But this is a difference of degree, and more rows make it smaller.",
        "More rows do not help %s here." % never,
        "Its score got better, and this did not.",
        "The formula falls with every quarter of a millimetre, and so does S1. S6b is a staircase.",
        "| the loss of a pipe you have | all four can do it; they differ in how far off they are, and more rows help |",
        "On a function that jumps, S1 falls behind them:",
        "On %d rows the lowest R2 is %.4f." % (FEW, min(numbers["r2"] for numbers in few.values())),
        "S1 is typically %.2f %% off, S6b %.2f %%." % (few["S1"]["typical"], few["S6b"]["typical"]),
        "With ten times the rows S6b is typically %.2f %% off." % more["S6b"]["typical"],
        "%s are near every time. On the same %d rows S6a is near %d times and S6b %d times. With ten times the rows "
        "it is %d and %d."
        % (near, FEW, few["S6a"]["near"], few["S6b"]["near"], more["S6a"]["near"], more["S6b"]["near"]),
        "the families stand in the same order in both tables, on %d rows and on ten times as many." % FEW,
        "The right diameter grows by %s to %s mm." % (low, high),
        "%s take the right step 100 times in 100. %s does not take it once: %d of its answers stay where they were, "
        "and the other %d move more than twice as far as they should."
        % (steps, never, few[never]["stays"], few[never]["too big"]),
        "They took its typical error from %.2f %% to %.2f %%, and still %d of its answers stay where they were."
        % (few["S6b"]["typical"], more["S6b"]["typical"], more["S6b"]["stays"]),
        "S6b's answer is a good one here, %.1f mm from the right diameter."
        % abs(answers["S6b"][0] - answers["the formula"][0]),
        "It says %.2f kPa three times, drops to %.2f kPa and stays there." % (before, after),
        "its answer is the same: %.2f mm, the edge of the step." % answers["S6b"][0],
        "More bins help: with 255 of them, on the larger table, %d answers stay in place of %d, and %d take the right "
        "step."
        % (finer["stays"], more["S6b"]["stays"], finer["right"]),
        "With ten times the rows it takes the right step %d times in 100." % more["S6a"]["right"],
        "| one diameter, once | %s on %d rows; the trees need more rows |" % (near, FEW),
        "| how the diameter moves when the limit does | %s; more rows do not mend %s |" % (steps, never),
        "on the `step` problem of the falsifier benchmark, S6a and S6b have less than half its error at 800 points.",
        "The numbers on this page were made with %s." % re.search(r"scikit-learn [\d.]+", PAGE)[0],
    ]


def settings_in_words(script):
    """Every other sentence with a number in it, written from the settings of the script."""
    rows = len((PIPE / "data" / "sample-dataset.csv").read_text(encoding="utf-8").splitlines()) - 1
    trees, = {make().n_estimators for make in script.FAMILIES["S6a"][1]}
    rounds = sorted(make().max_iter for make in script.FAMILIES["S6b"][1])
    bins, finer = ({make().max_bins for make in script.FAMILIES[name][1]}.pop() for name in ("S6b", "S6b, 255 bins"))
    share, tighter = round(100 * script.NEAR), round(100 * (1 - script.TIGHTER))
    width = (script.HIGH - script.LOW)[0] / bins
    assert (script.LEARN, script.MORE) == (FEW, MANY) and MANY == 10 * FEW and 0.8 < width < 1.2
    return [
        "What you have is a table of %d pipes" % rows,
        "the pressure lost over 100 m.",
        "| S6a | random forest | %d trees, each a staircase; the answer is their mean |" % trees,
        "| S6b | gradient-boosted trees | %d or %d small staircases, added up |" % tuple(rounds),
        "All four learn from the first %d rows and fit the logarithm of the loss. The last %d rows are held out"
        % (FEW, rows - FEW),
        "%d bins for each input in place of %d." % (finer, bins),
        "Version 1.9.0 builds other trees for S6b",
        "R2 is the share of the variation in the logarithm of the loss that a model explains; 1 is perfect.",
        '"worst" is the largest of the %d.' % (rows - FEW),
        "Now %d questions." % script.QUESTIONS,
        '"Near" counts the answers within %d %% of the right diameter.' % share,
        "Now every limit comes down by %d %%" % tighter,
        "Take %(flow)g m³ of water an hour, a roughness of %(roughness)g mm and a limit of %(limit)g kPa."
        % script.ONE_PIPE,
        "can lie only between its %d bins, which are about a millimetre wide here." % bins,
        "Its %d trees are cut in different places" % trees,
    ]


def test_every_number_in_the_walkthrough_is_on_the_page_or_a_setting(script):
    blocks = re.findall(r"^```text\n(.*?)^```", WALKTHROUGH, re.M | re.S)
    assert len(blocks) == 5 and [block for block in blocks if "\n" + block not in PAGE] == []
    assert sorted(blocks, key=PAGE.index) == blocks
    prose = flat(re.sub(r"^```.*?^```|^## \d\. |^> ", "", WALKTHROUGH, flags=re.M | re.S))
    said = [flat(sentence) for sentence in results_in_words(script) + settings_in_words(script)]
    assert missing(said, prose) == []
    for sentence in sorted(said, key=len, reverse=True):
        prose = prose.replace(sentence, " ", 1)
    asked = re.findall(r"`(needs_\w+)`", prose)
    spec = (EXAMPLES / "problem-spec" / "problem-spec-contract.md").read_text(encoding="utf-8")
    assert len(asked) == 3 and [name for name in asked if "| `%s` |" % name not in spec] == []
    rest = re.sub(r"\bS\d+[ab]?\b|\bR2\b|\[[A-Z][A-Za-z]+\d{4}\]|\bsection \d\b", "", prose)
    assert re.findall(r"\S*\d\S*", rest) == []


def test_the_trees_are_staircases_and_the_boosted_ones_step_at_their_bins(script):
    """What the walkthrough says of the shape of S6a and S6b, on models fitted here."""
    table = np.array(table_of(PIPE))[:FEW]
    flow, roughness, limit = (np.full(9, script.ONE_PIPE[name]) for name in ("flow", "roughness", "limit"))
    with threadpool_limits(1):
        forest, boosted = (script.fit(script.FAMILIES[name][1], table[:, :-1], table[:, -1]) for name in ("S6a", "S6b"))
        diameters = np.linspace(script.LOW[0], script.HIGH[0], 6001)
        jumps = {}
        for name, predict in (("S6a", forest), ("S6b", boosted)):
            jump = np.abs(np.diff(np.log(predict(diameters, flow[:1], roughness[:1]))))
            jumps[name] = jump[jump > 0]
        assert 32 < len(jumps["S6b"]) < 64 < len(jumps["S6a"]) < 1000           # 64 bins have 63 edges
        assert np.median(jumps["S6a"]) < np.median(jumps["S6b"]) / 2
        # any limit between two steps gives one answer, the edge of the step
        edge = script.diameter_for(boosted, flow, roughness, limit)
        above, below = (boosted(edge + side, flow, roughness)[0] for side in (-0.01, 0.01))
        between = np.linspace(below * 1.0001, above * 0.9999, 9)
        assert above > 1.05 * below and np.ptp(script.diameter_for(boosted, flow, roughness, between)) == 0.0
        assert np.ptp(script.diameter_for(script.formula, flow, roughness, between)) > 0.5
    assert missing([
        "In S6b the cuts along the diameter can lie only between its 64 bins",
        "More rows correct the height of the steps, but no step can be narrower than a bin.",
        "S6a is a staircase too, with smaller steps. Its 80 trees are cut in different places, so their mean steps "
        "more often and by less.",
        "Set any limit between those two and its answer is the same:",
    ], WALKTHROUGH) == []
