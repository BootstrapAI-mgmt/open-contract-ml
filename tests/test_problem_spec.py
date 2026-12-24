"""Problem spec version 2: every check can fail, and the sheet, the schema, the checker and the blank form agree.

``examples/problem-spec/`` holds the two sheets, the two blank forms and the six filled specs these tests read. The
folder is not part of a source distribution, and neither is this module.

* **defects** -- for every check at least one planted defect, which that check refuses and no other does;
* **version 1** -- a version 1 sheet keeps its sixteen answers, over random sheets and the version 1 blank form;
* **agreement** -- a field or a value that one of the four has and another lacks is reported, whichever it is;
* **reading** -- what a YAML loader would guess at stays as it was written, and PyYAML may be missing.
"""

from __future__ import annotations

import ast
import contextlib
import copy
import inspect
import io
import json
import os
import random
import re
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest
import yaml

from opencontractml import problem_spec as ps

FOLDER = Path(__file__).resolve().parents[1] / "examples" / "problem-spec"
SHEET = (FOLDER / "problem-spec-v2-contract.md").read_text(encoding="utf-8")
FORM_2 = FOLDER / "problem-spec-v2-template.yaml"
FORM = FORM_2.read_text(encoding="utf-8")
SHEET_1 = (FOLDER / "problem-spec-contract.md").read_text(encoding="utf-8")
FORM_1 = FOLDER / "problem-spec-template.yaml"
EXAMPLES = sorted((FOLDER / "v2-examples").glob("*.yaml"))
SCHEMA = ps.load_schema()

ANSWERS = {**dict.fromkeys(ps.SIXTEEN, "no"), "response_class": "smooth_nonlinear", "deterministic": "yes",
           "noise": "none", "doe": "space_filling", "N_bin": "small", "d_bin": "d4_10"}
SINGLE = {"name": "peak", "form": "single", "values": "real", "components": "scalar"}
CURVE = {"name": "wave", "form": "curve", "values": "real", "components": "scalar", "over": ["time"],
         "returns": "whole_history"}
FIELD = {"name": "map", "units": "K", "form": "field", "values": "real", "components": "scalar", "over": ["mesh"],
         "layout": "differs_by_case", "new_points": "no"}
FULL = {"form": "field", "values": "real", "components": "scalar", "over": ["mesh"], "by": "any", "shapes": "not_given"}
AMPLITUDES = {"name": "state", "form": "amplitudes", "rebuilds": [FULL]}
EQUATION = {"name": "law", "form": "equation"}
SHAPE = {"name": "outline", "form": "shape"}


def spec(*outputs, others=(), **more):
    """A document with these outputs and otherwise plain answers."""
    return copy.deepcopy({"spec_version": "2.0", "goal": "predict", "learns_from": "runs",
                          "outputs": list(outputs or (FIELD,)), "inputs": {"choices": 0, "others": list(others)},
                          **ANSWERS, **more})


def but(entry, **change):
    """The entry with some fields changed; None takes a field away."""
    return {key: value for key, value in {**entry, **change}.items() if value is not None}


def fired(document):
    return {name for name, _ in ps.check_spec(document)}


def written(tmp_path, text, name="spec.yaml"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def sheet_1(**change):
    """A version 1 sheet as text; None leaves a line out."""
    return "".join("%s: %s\n" % line for line in but(ANSWERS, **change).items())


# --------------------------------------------------------------------------- #
# Defects.
# --------------------------------------------------------------------------- #
PLAIN = {
    "a single value": spec(SINGLE), "a curve": spec(CURVE), "a field": spec(FIELD), "amplitudes": spec(AMPLITUDES),
    "an equation": spec(but(EQUATION, returns="rate", judged_on="one_call"), needs_equation_interpretability="yes"),
    "a shape": spec(SHAPE), "several at once": spec(FIELD, CURVE, SINGLE, AMPLITUDES),
    "amplitudes over time": spec(but(AMPLITUDES, over=["time"], returns="next_step", judged_on="whole_history")),
    "a rate alone": spec(but(SINGLE, returns="rate", judged_on="one_call"), others=[{"form": "state", "size": [12]}]),
    "a map over two variables": spec(but(CURVE, over=["variable", "variable"], size=[20, 30], returns=None)),
    "a table of one list against another": spec(but(CURVE, over=["list", "list"], size=[8, 8], returns=None)),
    "a matrix": spec(but(CURVE, components="matrix", n_components=9)),
    "classes": spec(but(FIELD, values="label", labels={"count": 3, "ordered": "yes"})),
    "a history": spec(SINGLE, others=[{"form": "history", "over": ["time"], "size": [500]}], order_matters="no"),
    "samples without an input": spec(CURVE, goal="make_samples", d_bin="d0"),
    "cells of a grid": spec(but(FIELD, over=["grid", "time"], at="cell", returns="rate", judged_on="one_call")),
    "nodes of a mesh": spec(but(FIELD, over=["mesh"], at="node")),
    "guesses": spec(assumed=["N_bin", "inputs", "outputs.0.layout"]),
}
#: ``(check, document)``: the check refuses the document, and no other check does.
DEFECTS = [
    ("F003", spec(colour="red")),
    ("F003", but(spec(), goal=None)),
    ("F003", spec(goal="predicted")),
    ("F003", spec(but(FIELD, form="map"))),
    ("F003", spec(but(FIELD, name="two words"))),
    ("F003", spec(but(FIELD, over=[]))),
    ("F003", spec(but(CURVE, components="several", n_components=1))),
    ("F003", spec(AMPLITUDES, but(AMPLITUDES, name="other", rebuilds=[but(FULL, by=None)]))),
    ("F003", spec(but(AMPLITUDES, rebuilds=[but(FULL, new_points="no")]))),
    ("F003", spec(others=[{"form": "picture"}])),
    ("F003", spec(spec_version="3.0")),
    ("F003", spec(outputs=[])),
    ("F003", spec(but(AMPLITUDES, rebuilds=[]))),
    ("F003", spec(but(FIELD, values="label", labels={"count": 1, "ordered": "no"}))),
    ("F003", spec(but(FIELD, size=[0]))),
    ("F003", spec(but(FIELD, units=""))),
    ("F003", spec(inputs={"choices": -1, "others": []})),
    ("F003", spec(assumed=["0.name"])),
    ("F004", spec(but(FIELD, over=["time"], returns="whole_history"))),
    ("F004", spec(but(FIELD, over=None))),
    ("F004", spec(but(FIELD, over=None, size=[10]))),
    ("F004", spec(but(CURVE, over=["time", "grid"]))),
    ("F004", spec(but(CURVE, over=None, returns=None))),
    ("F004", spec(but(CURVE, over=None, returns=None, size=[10]))),
    ("F004", spec(but(SINGLE, over=["list"]))),
    ("F004", spec(but(SHAPE, over=["list"]))),
    ("F004", spec(but(EQUATION, over=["list"]), needs_equation_interpretability="yes")),
    ("F004", spec(but(AMPLITUDES, over=["mesh"]))),
    ("F004", spec(but(FIELD, over=["mesh", "mesh"]))),
    ("F004", spec(but(CURVE, over=["time", "time"]))),
    ("F004", spec(but(AMPLITUDES, rebuilds=[but(FULL, over=["time"])]))),
    ("F004", spec(but(AMPLITUDES, rebuilds=[but(FULL, form="curve")]))),
    ("F004", spec(others=[{"form": "field", "over": ["grid", "grid"]}])),
    ("F005", spec(but(SINGLE, values=None))),
    ("F005", spec(but(FIELD, components=None))),
    ("F005", spec(but(FIELD, values="label"))),
    ("F005", spec(but(FIELD, labels={"count": 3, "ordered": "yes"}))),
    ("F005", spec(but(CURVE, components="matrix"))),
    ("F005", spec(but(CURVE, components="vector", n_components=3))),
    ("F005", spec(but(CURVE, components="matrix", n_components=8))),
    ("F005", spec(but(SHAPE, values="real"))),
    ("F005", spec(but(AMPLITUDES, rebuilds=[but(FULL, components="several")]))),
    ("F005", spec(others=[{"form": "profile", "values": "label"}])),
    ("F006", spec(but(FIELD, layout=None))),
    ("F006", spec(but(FIELD, new_points=None))),
    ("F006", spec(but(CURVE, layout="same_every_case"))),
    ("F006", spec(but(SINGLE, new_points="no"))),
    ("F006", spec(but(CURVE, at="node"))),
    ("F006", spec(but(FIELD, over=["points"], at="node"))),
    ("F006", spec(but(AMPLITUDES, rebuilds=[but(FULL, form="curve", over=["list"], layout="same_every_case")]))),
    ("F007", spec(but(CURVE, returns=None))),
    ("F007", spec(but(CURVE, over=["step"], returns=None))),
    ("F007", spec(but(CURVE, returns="next_step"))),
    ("F007", spec(but(CURVE, returns="rate"))),
    ("F007", spec(but(CURVE, judged_on="one_call"))),
    ("F007", spec(but(CURVE, over=["frequency"], returns="whole_history"))),
    ("F007", spec(but(SINGLE, returns="next_step", judged_on="one_call"))),
    ("F007", spec(but(SHAPE, returns="rate", judged_on="one_call"))),
    ("F007", spec(but(AMPLITUDES, over=["time"]))),
    ("F008", spec(but(AMPLITUDES, rebuilds=None))),
    ("F008", spec(but(FIELD, rebuilds=[FULL]))),
    ("F009", spec(but(FIELD, units="n/a"))),
    ("F009", spec(but(FIELD, units=" Dimensionless "))),
    ("F010", spec(SINGLE, FIELD, but(CURVE, name="peak"))),
    ("F011", spec(d_bin="d0")),
    ("F011", spec(goal="find_inputs", d_bin="d0")),
    ("F012", spec(others=[{"form": "history"}])),
    ("F012", spec(others=[{"form": "shape"}])),
    ("F012", spec(others=[{"form": "state", "given_as": "points"}])),
    ("F013", spec(noise="low")),
    ("F013", spec(deterministic="no")),
    ("F014", spec(but(FIELD, size=[10, 20]))),
    ("F014", spec(but(SINGLE, size=[1]))),
    ("F014", spec(others=[{"form": "state", "size": [3, 4]}])),
    ("F014", spec(others=[{"form": "field", "over": ["grid"], "size": [3, 4]}])),
    ("F014", spec(but(AMPLITUDES, rebuilds=[but(FULL, size=[3, 4])]))),
    ("F015", spec(assumed=["outputs.1.layout"])),
    ("F015", spec(assumed=["N_bin", "order_matters"])),
    ("F015", spec(assumed=["outputs.name"])),
    ("F016", spec(EQUATION)),
    ("F017", spec(d_bin="d1_3", inputs={"choices": 4, "others": []})),
    ("F017", spec(d_bin="d0", inputs={"choices": 1, "others": [{"form": "state"}]})),
]
#: ``(check, text, a word of the message)`` for the two checks that work on the file.
BROKEN_FILES = [
    ("F001", 'spec_version: "2.0"\nnotes: %s\n' % ("long " * 40_000), "the file holds more than 200000 bytes"),
    ("F001", 'spec_version: "2.0"\n- broken\n', "YAML"),
    ("F001", 'spec_version: "2.0"\ngoal: predict\ngoal: predict\n', "line 3: 'goal' is given twice"),
    ("F001", '{"spec_version": "2.0", "goal": "predict", "goal": "predict"}', "'goal' is given twice"),
    ("F001", '-\n  spec_version: "2.0"\n', "a mapping of fields to answers"),
    ("F001", 'spec_version: "2.0"\nnotes: &again [1, *again]\n', "line 2: a value that holds itself"),
    ("F001", 'spec_version: "2.0"\n[a, b]: 1\n', "a field name is plain text"),
    ("F001", 'spec_version: "2.0"\nnotes:\n  %sx\n' % ("- " * 600), "nested too deeply"),
    ("F002", sheet_1(noise=None), "noise is missing; it takes none, low, high"),
    ("F002", sheet_1(response_class="smooth_nonlinar"), "did you mean 'smooth_nonlinear'?"),
    ("F002", sheet_1(noise="On"), "noise is 'On'; it takes none, low, high"),
    ("F002", sheet_1() + "doe: full_factorial\n", "'doe' is given twice"),
    ("F002", sheet_1() + "colour: red\n", "'colour' is not a field"),
    ("F002", sheet_1() + "just words\n", "line 17: 'just words' is not `field: value`"),
    ("F002", sheet_1() + "noise\n", "line 17: 'noise' is not `field: value`"),
    ("F002", sheet_1() + "my noise: low\n", "line 17: 'my noise: low' is not `field: value`"),
    ("F002", sheet_1(d_bin="d0"), "d0, a value that version 2 added"),
    ("F002", sheet_1() + "goal: predict\n", "'goal' is a field of version 2"),
]


@pytest.mark.parametrize("name", PLAIN)
def test_a_plain_document_is_valid(name):
    assert ps.check_spec(PLAIN[name]) == []


@pytest.mark.parametrize("check, document", DEFECTS, ids=["%s-%d" % (c, n) for n, (c, _) in enumerate(DEFECTS)])
def test_a_planted_defect_is_refused_by_its_own_check_and_by_no_other(check, document):
    assert [name for name, _ in ps.check_spec(document)] == [check]


@pytest.mark.parametrize("check, text, words", BROKEN_FILES,
                         ids=["%s-%d" % (c, n) for n, (c, *_) in enumerate(BROKEN_FILES)])
def test_a_broken_file_is_refused_by_its_own_check_and_by_no_other(tmp_path, check, text, words):
    document, version, problems = ps.check_file(written(tmp_path, text))
    assert (document, version) == (None, 0)
    assert {name for name, _ in problems} == {check}
    assert any(words in message for _, message in problems), problems
    assert len(problems) == (2 if text.startswith("{") else 1)      # what starts as JSON is tried as YAML too


def test_every_check_has_a_planted_defect():
    planted = {check for check, *_ in DEFECTS + BROKEN_FILES}
    assert planted == {name for name, _ in ps.CHECKS}


LATER = [(check, document) for check, document in DEFECTS
         if check in ("F004", "F005", "F006", "F007", "F008", "F009", "F012", "F014", "F016")]


@pytest.mark.parametrize("check, document", LATER, ids=["%s-%d" % (c, n) for n, (c, _) in enumerate(LATER)])
def test_a_defect_behind_a_plain_entry_is_refused_as_well(check, document):
    document = copy.deepcopy(document)
    document["outputs"].insert(0, but(SINGLE, name="before"))
    if document["inputs"]["others"]:
        document["inputs"]["others"].insert(0, {"form": "recording"})
    assert [name for name, _ in ps.check_spec(document)] == [check]


def test_only_variable_and_list_are_written_twice_and_at_goes_with_a_grid_or_a_mesh():
    for word in ps.PLACES + ps.LINES:
        twice = spec(others=[{"form": "recording", "over": [word, word]}])
        assert fired(twice) == (set() if word in ("variable", "list") else {"F004"}), word
    for word in ps.PLACES:
        inside = spec(but(FIELD, over=[word], at="node"))
        assert fired(inside) == (set() if word in ("grid", "mesh") else {"F006"}), word


def test_every_history_needs_order_matters():
    for along in ({}, {"over": ["time"]}, {"over": ["step"]}):
        history = spec(others=[{"form": "history", **along}])
        assert fired(history) == {"F012"} and fired({**history, "order_matters": "no"}) == set()


def test_the_only_version_is_2_0_and_a_line_break_makes_no_new_name():
    for version in ("2", "2.1", "2.0.1", "2x", "2.0\n"):
        assert fired(spec(spec_version=version)) == {"F003"}, version
    for name in ("peak\n", "d\u00e4mpfung", "2nd", "a b"):
        assert fired(spec(but(SINGLE, name=name))) == {"F003"}, name
    for path in ("N_bin\n", "outputs.0.name\n"):
        assert fired(spec(assumed=[path])) == {"F003"}, path


def test_no_block_of_the_schema_takes_an_unknown_field():
    blocks = [SCHEMA]
    for block in blocks:
        assert block["additionalProperties"] is False
        for field in block["properties"].values():
            blocks += [part for part in (field, field.get("items")) if isinstance(part, dict) and "properties" in part]
    assert len(blocks) == 8


def test_choices_may_be_as_many_as_the_bin_counts_and_no_more():
    for d_bin, most in {**ps.MOST_INPUTS, "d101_up": 10 ** 6}.items():
        for choices in (most, most + 1):
            document = spec(d_bin=d_bin, inputs={"choices": choices, "others": [{"form": "state"}]})
            refused = choices > most and d_bin != "d101_up"
            assert [name for name, _ in ps.check_spec(document)] == ["F017"] * refused, (d_bin, choices)


def test_a_defect_in_the_second_place_is_found_and_named_where_it_is():
    problems = ps.check_spec(spec(FIELD, but(AMPLITUDES, rebuilds=[FULL, but(FULL, components="several")]), SHAPE,
                                  others=[{"form": "state"}, {"form": "shape"}]))
    assert [name for name, _ in problems] == ["F005", "F012"]
    assert "outputs.1.rebuilds.1" in problems[0][1] and "inputs.others.1" in problems[1][1]


@pytest.mark.parametrize("document, words", [
    (spec(goal="predictt"), "goal is 'predictt'; it takes predict, find_inputs, make_samples; did you mean 'predict'?"),
    (spec(but(FIELD, layout=None, layouts="x")), "outputs.0.layouts: there is no such field; did you mean 'layout'?"),
    (spec(goal="on"), "goal is 'on'; it takes predict, find_inputs, make_samples"),
    (but(spec(), noise=None), "noise is missing; it takes none, low, high"),
    (spec(but(FIELD, over="mesh")), "outputs.0.over is 'mesh', which is not a list; write [mesh]"),
    (spec(assumed=["outputs[0]"]), "assumed.0 is 'outputs[0]', which is not allowed. The path of one answer..."),
    ([], "the document: [] is not of type 'object'"),
    (spec(**{"outputs[0]": 1}), "'outputs[0]': there is no such field; did you mean 'outputs'?"),
    (spec(but(SINGLE, **{"a.b": 1})), "outputs.0.'a.b': there is no such field"),
    (spec(**{"": 1}), "'': there is no such field"),
    (spec(outputs={"name": "x"}), "outputs is {'name': 'x'}, which is not a list"),
    (spec(but(FIELD, n_components="many")), "outputs.0.n_components: 'many' is not of type 'integer'"),
    (spec(noise=["low"]), "noise: ['low'] is not one of ['none', 'low', 'high']"),
    (spec(low_tuning_budget={}), "low_tuning_budget: {} is not one of ['yes', 'no', True, False]"),
    (spec(but(FIELD, values="label")), "outputs.0 (map) does not state labels"),
])
def test_a_message_names_the_place_and_what_it_takes(document, words):
    messages = [message for _, message in ps.check_spec(document)]
    assert words in messages or words.endswith("...") and any(m.startswith(words[:-3]) for m in messages), messages


@pytest.mark.parametrize("document, message", [
    (spec(but(CURVE, over=["time", "grid"])),
     "F004: outputs.0 (wave) is a curve, but over names grid; values at places are a field"),
    (spec(FIELD, but(SINGLE, values=None)),
     "F005: outputs.1 (peak) does not state values; it takes real, complex, label"),
    (spec(but(FIELD, layout=None)),
     "F006: outputs.0 (map) does not state layout; it takes same_every_case, differs_by_case, changes_during_run"),
    (spec(but(CURVE, over=["frequency"])),
     "F007: outputs.0 (wave) returns whole_history, and over names neither time nor step"),
    (spec(but(FIELD, rebuilds=[FULL])), "F008: outputs.0 (map) states rebuilds, which goes with amplitudes"),
    (spec(but(FIELD, units="n/a")), "F009: outputs.0 (map): 'n/a' is not a unit; a value without units writes 1"),
    (spec(FIELD, SINGLE, SINGLE), "F010: 2 outputs are named 'peak'"),
    (spec(d_bin="d0"),
     "F011: the goal is predict, and the document names no input: d_bin is d0 and inputs.others is empty"),
    (spec(others=[{"form": "state"}, {"form": "history"}]),
     "F012: an input is a history, and the document does not state order_matters; it takes yes, no"),
    (spec(noise="low"), "F013: deterministic is yes, but noise is low"),
    (spec(but(FIELD, size=[10, 20, 30])), "F014: outputs.0 (map): size has 3 number(s), and over has 1 word(s)"),
    (spec(but(SINGLE, size=[3])), "F014: outputs.0 (peak): size has 1 number(s), and there is no over for it to count"),
    (spec(others=[{"form": "state", "size": [3, 4]}]),
     "F014: inputs.others.0 (state): size has 2 number(s), and without over it has one"),
    (spec(assumed=["N_bin", "outputs.1.at"]), "F015: assumed names 'outputs.1.at', which is not in the document"),
    (spec(EQUATION), "F016: outputs.0 (law) is an equation, but needs_equation_interpretability is no"),
    (spec(d_bin="d1_3", inputs={"choices": 4, "others": []}), "F017: inputs.choices is 4, but d_bin is d1_3"),
], ids=lambda value: value[:4] if isinstance(value, str) else "")
def test_the_message_of_each_check(document, message):
    assert ["%s: %s" % problem for problem in ps.check_spec(document)] == [message]


@pytest.mark.parametrize("word", ["  ", "-", "--", "?", "N/A", "na", "NaN", "None", "null", "~", "TBD", "todo",
                                  "unknown", "unit", "units", "not stated", "no units", "unitless", "Dimensionless",
                                  "no", "not applicable"])
def test_a_placeholder_is_not_a_unit(word):
    assert fired(spec(but(FIELD, units=word))) == {"F009"}


def test_units_are_units():
    for units in ("mm", "N", "K", "1", "%", "kg/m^3", "m/s^2", "1/mm^3", "dB", "deg", "min", "\u00b5m", 1):
        assert ps.check_spec(spec(but(FIELD, units=units))) == []


def test_the_schema_that_ships_is_applied_in_full(monkeypatch):
    assert ps.schema_unsupported(SCHEMA) == []
    planted = json.dumps({**SCHEMA, "maxProperties": 3})
    monkeypatch.setattr(ps, "_shipped_text", lambda parts: planted)
    ps.load_schema.cache_clear()
    try:
        with pytest.raises(ps.SpecError, match="^F003: the schema uses what this .* cannot apply: .*maxProperties"):
            ps.load_schema()
    finally:
        ps.load_schema.cache_clear()


def test_the_checker_the_walker_and_jsonschema_agree():
    """No fault that the schema finds is lost on the way to a message, and none is made up, odd field names included."""
    validator = jsonschema.Draft202012Validator(SCHEMA)
    validator.check_schema(SCHEMA)
    rng = random.Random(7)
    documents = [document for _, document in DEFECTS] + list(PLAIN.values())
    junk = ["", "yes", "field", 0, 2, -1, 2.5, True, None, [], ["time"], {}, {"count": 2}]
    for _ in range(600):                        # one value of a good document replaced, or one key added or taken away
        document = copy.deepcopy(rng.choice(list(PLAIN.values())))
        spots = [(document, key) for key in document]
        for holder, key in spots:
            if isinstance(holder[key], (dict, list)):
                inner = holder[key]
                spots += [(inner, k) for k in (inner if isinstance(inner, dict) else range(len(inner)))]
        holder, key = rng.choice(spots)
        if isinstance(holder, dict) and rng.random() < 0.3:
            del holder[key]
        else:
            name = rng.choice(["extra", "", "a.b", "outputs[0]", "outputs[0].name", "outputs[9]", "goal.x", "over[0]"])
            holder[key if rng.random() < 0.8 or isinstance(holder, list) else name] = rng.choice(junk)
        documents.append(document)
    refused = 0
    for document in documents:
        good = validator.is_valid(document)
        assert good == (not ps.schema_errors(document, SCHEMA)) == (not ps._schema_problems(document)), document
        refused += not good
    assert 100 < refused < len(documents) - 100


# --------------------------------------------------------------------------- #
# Version 1.
# --------------------------------------------------------------------------- #
def random_sheets(count, seed=7):
    """``(answers, text)`` of version 1 sheets, in any order, with comments and every spelling of yes and no."""
    rng = random.Random(seed)
    spellings = {"yes": ["yes", "Yes", "true", "TRUE", "y", "1", "on"], "no": ["no", "NO", "false", "n", "0", "Off"]}
    for _ in range(count):
        answers = {field: rng.choice(values) for field, values in ps.SIXTEEN.items()}
        answers["noise"] = "none" if answers["deterministic"] == "yes" else rng.choice(["low", "high"])
        lines = []
        for field, value in answers.items():
            said = rng.choice(spellings.get(value, [value]))
            quote = rng.choice(["", "", "'", '"'])
            end = rng.choice(["", "  # a: b"])
            lines.append(field + ":" + " " * rng.randint(0, 9) + quote + said + quote + end)
        lines += rng.sample(["", "# noise: high", "problem_name: my problem # 3", "date: 2026-08-15", "notes: a: b"], 3)
        rng.shuffle(lines)
        yield answers, "\n".join(lines)


def test_a_version_1_sheet_keeps_its_sixteen_answers(tmp_path):
    seen = set()
    for answers, text in random_sheets(200):
        document, version, problems = ps.check_file(written(tmp_path, text))
        assert (version, problems) == (1, [])
        assert {field: document[field] for field in ps.SIXTEEN} == answers
        seen.add(tuple(answers.values()))
        written(tmp_path, json.dumps(document), "again.json")
        assert ps.check_file(tmp_path / "again.json") == (document, 2, [])
    assert len(seen) == 200
    assert {value for answers in seen for value in answers} == {v for values in ps.SIXTEEN.values() for v in values}


def test_the_free_text_of_a_version_1_sheet_is_kept(tmp_path):
    text = "problem_name: 'a: b'\nauthor: \"\"\nnotes: x\"y # not this\ndate:\n"
    document, version, problems = ps.check_file(written(tmp_path, text + sheet_1()))
    assert (version, problems) == (1, [])
    assert [document[field] for field in ps.FREE_TEXT] == ["a: b", "", 'x"y', ""]


def test_a_version_1_sheet_is_read_line_by_line_whatever_a_comment_holds(tmp_path):
    """Only a line break ends a line. Python also counts a form feed, U+0085 and U+2028 as one."""
    plain = ps.check_file(written(tmp_path, sheet_1()))
    assert plain[1:] == (1, [])
    for mark in "\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029":
        text = "# a page%snoise: high\n%s" % (mark, sheet_1(doe="space_filling   # a plan%sN_bin: large" % mark))
        assert ps.check_file(written(tmp_path, text)) == plain, repr(mark)
    assert ps.check_file(written(tmp_path, sheet_1(doe="' space_filling '", needs_inverse='" NO "'))) == plain


def test_the_version_1_blank_form_keeps_its_sixteen_answers():
    document, version, problems = ps.check_file(FORM_1)
    plain = yaml.load(FORM_1.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    assert (version, problems) == (1, [])
    assert {field: document[field] for field in ps.SIXTEEN} == {field: plain[field] for field in ps.SIXTEEN}
    assert document["problem_name"] == plain["problem_name"] == "my-problem"


def test_what_version_1_left_unsaid_is_what_the_sheet_prints():
    document, _, _ = ps.check_file(FORM_1)
    block = SHEET[SHEET.index("## 5."):]
    block = block[block.index("```yaml") + 7:]
    printed = yaml.load(block[:block.index("```")], Loader=yaml.BaseLoader)
    printed["inputs"]["choices"] = int(printed["inputs"]["choices"])
    assert printed == ps.VERSION_1_SCOPE == {key: document[key] for key in ps.VERSION_1_SCOPE}


def test_the_sixteen_answers_are_version_1s_and_only_d_bin_gained_values():
    rows = re.findall(r"^\| `(\w+)` \| (.+?) \| .+? \|$", SHEET_1, flags=re.M)
    first = {field: tuple(re.findall(r"`(\w+)`", values)) for field, values in rows}
    assert first == ps.SIXTEEN
    for field, values in first.items():
        now = [value for value in SCHEMA["properties"][field]["enum"] if isinstance(value, str)]
        added = {"d0", "d21_100", "d101_up"} if field == "d_bin" else set()
        assert set(now) == set(values) | added, field


# --------------------------------------------------------------------------- #
# The sheet, the schema, the checker and the blank form agree.
# --------------------------------------------------------------------------- #
HEADERS = {"field of the document": "document", "field of an output": "output", "field of `labels`": "labels",
           "field of a `rebuilds` entry": "rebuilds", "field of `inputs`": "inputs",
           "field of an `others` entry": "others"}
PLACES = {"document": (), "output": ("outputs",), "labels": ("outputs", "labels"), "rebuilds": ("outputs", "rebuilds"),
          "inputs": ("inputs",), "others": ("inputs", "others")}


def words(allowed):
    return frozenset(value for value in allowed if isinstance(value, str))


def spot(schema, path):
    """The fields of one place of the schema."""
    for name in path:
        schema = schema["properties"][name]
        schema = schema.get("items", schema)
    return schema["properties"]


def in_schema(schema):
    """place -> field -> its values; an empty set where it takes no fixed values."""
    return {place: {field: words(sub.get("enum", sub.get("items", {}).get("enum", ())))
                    for field, sub in spot(schema, path).items()} for place, path in PLACES.items()}


def in_sheet(text):
    """The same from the sheet's tables. A row that points to another table has that table's values."""
    found = {place: {} for place in PLACES}
    place = None
    for line in text.splitlines():
        cells = [cell.strip() for cell in line.strip("|").split("|")] if line.startswith("|") else []
        if len(cells) < 2:
            place = None
        elif cells[0] in HEADERS:
            place = HEADERS[cells[0]]
        elif place and cells[0].startswith("`"):
            pointer = re.search(r"\bas (above|in 2\.2)\b", cells[1])
            for field in re.findall(r"`(\w+)`", cells[0]):
                if field in found[place]:
                    raise AssertionError("the sheet lists %s twice in one place" % field)
                found[place][field] = found["output"].get(field, frozenset()) if pointer else frozenset(
                    re.findall(r"`(\w+)`", cells[1]))
    tables = text[text.index("| place in `over` |"):text.index("**`size`**")]
    along = frozenset(re.findall(r"^\| `(\w+)` \|", tables, flags=re.M))
    for place in ("output", "rebuilds", "others"):
        if "over" in found[place]:
            found[place]["over"] = along
    return found


def filled(form):
    """The blank form with every commented field put to use."""
    form = re.sub(r"(?m)^( *)# ( *(?:- )?\w+:(?: |$))", r"\1\2", form)
    return re.sub(r"(?m)^( *others:) \[\]", r"\1", form)


def in_form(form):
    """The same from the blank form: the fields it holds, and the words that the comment beside each one lists."""
    found = {place: {} for place in PLACES}
    text = filled(form)
    lines = text.splitlines()
    along = {w for line in lines if re.fullmatch(r"\s*#\s+\w+( \| \w+)+", line) for w in re.findall(r"\w+", line)}
    paths = {path: place for place, path in PLACES.items()}

    def walk(node, path):
        if isinstance(node, yaml.SequenceNode):
            for item in node.value:
                walk(item, path)
        elif isinstance(node, yaml.MappingNode):
            for key, value in node.value:
                place = "labels" if path[-1:] == ("labels",) else paths[path]
                listed = lines[key.start_mark.line].partition("#")[2].partition(";")[0]
                values = frozenset(re.findall(r"\w+", listed)) if "|" in listed else frozenset()
                values = frozenset(along) if key.value == "over" else values
                if found[place].setdefault(key.value, values) != values:
                    raise AssertionError("the blank form lists %s two ways" % key.value)
                walk(value, path + (key.value,))
    walk(yaml.compose(text, Loader=yaml.BaseLoader), ())
    return found


def differences(schema, sheet, form):
    """Every field or value that one of the three has and the schema lacks, or the other way round."""
    out = []
    says = in_schema(schema)
    for name, other in (("sheet", in_sheet(sheet)), ("form", in_form(form))):
        for place in PLACES:
            for field in sorted(set(says[place]) | set(other[place])):
                if field not in other[place]:
                    out.append("%s: %s of %s is missing" % (name, field, place))
                elif field not in says[place]:
                    out.append("%s: %s of %s is not in the schema" % (name, field, place))
                elif says[place][field] and says[place][field] != other[place][field]:
                    out.append("%s: %s of %s differs in %s" % (name, field, place,
                                                               sorted(says[place][field] ^ other[place][field])))
    return out


def test_the_sheet_and_the_blank_form_have_the_schemas_fields_and_values():
    assert differences(SCHEMA, SHEET, FORM) == []
    says = in_schema(SCHEMA)
    assert sum(len(fields) for fields in says.values()) == 68
    assert sum(len(values) for fields in says.values() for values in fields.values()) == 153


def changed(schema, path, field, change):
    schema = copy.deepcopy(schema)
    change(spot(schema, path), field)
    return schema


def swap(text, old, new):
    assert text.count(old) >= 1, old
    return text.replace(old, new, 1)


#: ``(what is changed, how, the report it must give)``: a field and a value, taken away and added, in each of the three.
PLANTED = [
    ("schema", (("outputs",), "at", dict.pop), "sheet: at of output is not in the schema"),
    ("schema", (("inputs",), "extra", lambda s, f: s.update({f: {}})), "sheet: extra of inputs is missing"),
    ("schema", ((), "goal", lambda s, f: s[f]["enum"].remove("find_inputs")),
     "sheet: goal of document differs in ['find_inputs']"),
    ("schema", (("inputs", "others"), "form", lambda s, f: s[f]["enum"].append("smell")),
     "form: form of others differs in ['smell']"),
    ("schema", (("outputs",), "over", lambda s, f: s[f]["items"]["enum"].remove("contacts")),
     "form: over of output differs in ['contacts']"),
    ("sheet", ("| `size` | a list, one whole", "| size | a list, one whole"), "sheet: size of output is missing"),
    ("sheet", ("| `spec_version` | `2.0`", "| `colour` | red | no |\n| `spec_version` | `2.0`"),
     "sheet: colour of document is not in the schema"),
    ("sheet", ("`given`, `not_given`", "`given`"), "sheet: shapes of rebuilds differs in ['not_given']"),
    ("sheet", ("| `none`, `low`, `high` |", "| `none`, `low`, `middling`, `high` |"),
     "sheet: noise of document differs in ['middling']"),
    ("sheet", ("| `contacts` | pairs", "| contacts | pairs"), "sheet: over of output differs in ['contacts']"),
    ("form", ("    # units: mm ", "    # the units: mm "), "form: units of output is missing"),
    ("form", ("\nN_bin: small ", "\nM_bin: small "), "form: N_bin of document is missing"),
    ("form", ("    #     by: any ", "    #     buy: any "), "form: buy of rebuilds is not in the schema"),
    ("form", ("# node | cell", "# node"), "form: at of output differs in ['cell', 'node']"),
    ("form", (" | cad ;", " | cad | sketch ;"), "form: given_as of others differs in ['sketch']"),
    ("form", (" | variable | list", " | variable"), "form: over of output differs in ['list']"),
]


@pytest.mark.parametrize("which, change, report", PLANTED, ids=[report for *_, report in PLANTED])
def test_a_planted_difference_is_reported(which, change, report):
    parts = {"schema": SCHEMA, "sheet": SHEET, "form": FORM}
    parts[which] = (changed if which == "schema" else swap)(parts[which], *change)
    assert report in differences(**parts)


def test_the_places_and_the_lines_are_told_apart_the_same_way_everywhere():
    """A word that is a place in one part and a line in another would make a field of a curve."""
    lists = {"place": ps.PLACES, "line": ps.LINES}
    for kind, listed in lists.items():
        table = SHEET[SHEET.index("| %s in `over` | meaning |" % kind):].split("\n\n")[0]
        assert tuple(re.findall(r"^\| `(\w+)` \|", table, flags=re.M)) == listed
        assert "    #   %s\n" % " | ".join(listed) in FORM
    about = SCHEMA["properties"]["outputs"]["items"]["properties"]["over"]["description"]
    places, lines = about.split("Places: ")[1].split("Lines: ")
    assert [word for word in ps.PLACES + ps.LINES if re.search(r"(^|, )%s\b" % word, places)] == list(ps.PLACES)
    assert [word for word in ps.PLACES + ps.LINES if re.search(r"(^|, )%s\b" % word, lines)] == list(ps.LINES)


def test_a_block_that_stands_in_three_places_is_one_block():
    output, full, other = (spot(SCHEMA, PLACES[place]) for place in ("output", "rebuilds", "others"))
    shared = set(output) & set(full) & set(other)
    assert shared == {"form", "values", "components", "n_components", "labels", "over", "size", "layout"}
    for field in shared - {"form"}:
        assert output[field] == full[field] == other[field], field


CHECKER = "".join(inspect.getsource(part) for part in (ps.check_spec, ps._check_answer, ps._check_values,
                                                       ps._check_words, ps._check_size))
#: Fields that the schema alone checks: free text, and fields that go with no other.
SCHEMA_ALONE = {"spec_version", "learns_from", "description", "by", "shapes", "count", "ordered", *ps.FREE_TEXT}


def checker_differences(schema, source=CHECKER):
    """The same for the checker: its lists of values, and every bare word that its code compares with."""
    says = in_schema(schema)
    known = {word for fields in says.values() for field, values in fields.items() for word in (field, *values)}
    spoken = {node.value for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Constant)
              and isinstance(node.value, str) and re.fullmatch(r"(?!F\d{3}$)[A-Za-z]\w*", node.value)}
    out = ["over differs in %s" % word for word in sorted(set(ps.PLACES + ps.LINES) ^ says["output"]["over"])]
    out += ["d_bin differs in %s" % word for word in sorted({*ps.MOST_INPUTS, "d101_up"} ^ says["document"]["d_bin"])]
    out += ["%s is not in the schema" % word for word in sorted(spoken - known)]
    fields = {field for place in says.values() for field in place}
    out += ["%s is not checked" % field for field in sorted(fields - spoken - SCHEMA_ALONE - set(ps.SIXTEEN))]
    out += ["%s is no longer in the schema" % field for field in sorted(({*ps.SIXTEEN} | SCHEMA_ALONE) - fields)]
    return out


def test_the_checker_speaks_the_schemas_words():
    assert checker_differences(SCHEMA) == []
    assert not set(ps.PLACES) & set(ps.LINES)
    assert list(ps.SIXTEEN) == [field for field in SCHEMA["required"] if field in ps.SIXTEEN]


def test_a_difference_planted_in_the_checker_or_the_schema_is_reported(monkeypatch):
    schema = changed(SCHEMA, ("outputs",), "colour", lambda s, f: s.update({f: {"enum": ["red"]}}))
    assert checker_differences(schema) == ["colour is not checked"]
    schema = changed(SCHEMA, ("outputs",), "new_points", dict.pop)
    assert checker_differences(schema) == ["new_points is not in the schema"]
    schema = changed(SCHEMA, (), "d_bin", lambda s, f: s[f]["enum"].append("d1001_up"))
    assert checker_differences(schema) == ["d_bin differs in d1001_up"]
    assert checker_differences(SCHEMA, swap(CHECKER, '"next_step"', '"one_step"')) == ["one_step is not in the schema"]
    monkeypatch.setattr(ps, "LINES", (*ps.LINES[1:], "money"))
    assert checker_differences(SCHEMA) == ["over differs in money", "over differs in time"]


def test_the_sheet_lists_the_checks():
    assert re.findall(r"^\| `(F\d{3})` \| (.+) \|$", SHEET, flags=re.M) == list(ps.CHECKS)


def test_the_sheet_explains_every_value():
    """Each value that is not a plain yes or no has a bullet, a table row or a bold word of its own."""
    for fields in in_schema(SCHEMA).values():
        for field, values in fields.items():
            for value in values - {"yes", "no"}:
                said = r"\*\*`%s`\*\*|^\| `%s` \| \w|`%s: %s`" % (value, value, field, value)
                assert re.search(said, SHEET, flags=re.M), "%s: %s is not explained" % (field, value)


# --------------------------------------------------------------------------- #
# They also say the same of each value.
# --------------------------------------------------------------------------- #
QUESTIONS = [field for field, values in ps.SIXTEEN.items() if values == ("yes", "no") and field != "deterministic"]


def told(text):
    """The numbers and the longer words of a text."""
    return set(re.findall(r"[a-z]{4,}|\b(?:one|two|six|ten)\b|\d+(?:,\d+)*", text.lower())) - {"such", "they", "whose"}


def explained(text):
    """``(field, value) -> what the sheet says of it``. The forms of an input stand under `form of an input`."""
    found, field, value = {}, None, None
    for line in text.splitlines():
        head = re.match(r"\*\*`(\w+)`\*\*( of an input)?", line)
        entry = re.match(r"\| `(\w+)` \| (.+) \|$" if field == "over" else r"- \*\*`(\w+)`\*\*(.*)", line)
        if head:
            field, value = head.group(1) + (head.group(2) or ""), None
        elif entry:
            value = entry.group(1)
            found[field, value] = entry.group(2)
        elif value and line.startswith("  "):
            found[field, value] += line
        else:
            value = None
    return found


def summed_up(field_schema):
    """``value -> what the schema says of it``, from a description that reads `value: words.` or `value (words)`."""
    text, takes = field_schema["description"], field_schema.get("items", field_schema).get("enum", ())
    marks = [match for match in re.finditer(r"(?<!\w)(\w+)(?=: | \()", text) if match.group(1) in takes]
    ends = [match.start() for match in marks[1:]] + [len(text)]
    return {match.group(1): text[match.end():end].partition(")")[0] for match, end in zip(marks, ends)}


def explanations_that_differ(schema, sheet):
    """Every value of which the schema says something that the sheet does not, or that fits another value as well."""
    says, out, compared = explained(sheet), [], 0
    for place, path in PLACES.items():
        for field, sub in spot(schema, path).items():
            group = {("others", "form"): "form of an input", ("rebuilds", "by"): "rebuilds",
                     ("rebuilds", "shapes"): "rebuilds"}.get((place, field), field)
            brief = {value: told(text) for value, text in summed_up(sub).items()}
            full = {value: told(says.get((group, value), "")) for value in brief}
            for value in brief:
                compared += 1
                swapped = [other for other in brief if other != value and brief[value] <= full[other]
                           and brief[other] <= full[value]]
                if not brief[value] <= full[value] or swapped:
                    out.append("%s of %s" % (value, field))
    return sorted(set(out)), compared


def test_the_sheet_and_the_schema_explain_each_value_alike():
    assert explanations_that_differ(SCHEMA, SHEET) == ([], 119)


def exchanged(text, one, other):
    assert one in text and other in text
    return text.replace(one, "\0").replace(other, one).replace("\0", other)


@pytest.mark.parametrize("change, old, new, reported", [
    (swap, "- **`rate`**: the rate of change", "- **`rate`**: the size of change", ["rate of returns"]),
    (swap, "- **`small`**: 30 to 300.", "- **`small`**: 30 to 500.", ["small of N_bin"]),
    (swap, "- **`d21_100`**: 21 to 100.", "- **`d21_100`**: 11 to 100.", ["d21_100 of d_bin"]),
    (exchanged, "- **`node`**", "- **`cell`**", ["cell of at", "node of at"]),
    (exchanged, "| `contacts` |", "| `directions` |", ["contacts of over", "directions of over"]),
    (exchanged, "- **`given`**", "- **`not_given`**", ["given of shapes", "not_given of shapes"]),
    (exchanged, "- **`yes`**", "- **`no`**", ["no of new_points", "yes of new_points"]),
], ids=["a word", "a limit", "a digit", "two bullets", "two rows", "two bullets of one block", "yes and no"])
def test_a_changed_explanation_is_reported(change, old, new, reported):
    assert explanations_that_differ(SCHEMA, change(SHEET, old, new))[0] == reported


def test_the_limits_of_a_bin_are_the_same_wherever_they_stand():
    says = explained(SHEET)
    limits = {value: re.findall(r"\d+(?:,\d+)*", says["N_bin", value]) for value in ps.SIXTEEN["N_bin"]}
    assert limits == {"tiny": ["30"], "small": ["30", "300"], "medium": ["300", "5,000"], "large": ["5,000"]}
    everywhere = [number for value in ps.SIXTEEN["N_bin"] for number in limits[value]]
    version_1 = re.search(r"^\| `N_bin` \| (.+?) \|", SHEET_1, flags=re.M).group(1)
    form = re.search(r"A tiny N_bin(.+?)d4_10", FORM.replace("\n# ", " ")).group(1)
    assert re.findall(r"\d+(?:,\d+)*", version_1) == re.findall(r"\d+(?:,\d+)*", form) == everywhere
    for value in words(SCHEMA["properties"]["d_bin"]["enum"]) - {"d0", "d101_up"}:
        assert re.findall(r"\d+", says["d_bin", value]) == re.findall(r"\d+", value)
        assert ps.MOST_INPUTS[value] == int(re.findall(r"\d+", value)[-1])


def test_the_schema_and_the_blank_form_ask_each_question_as_the_sheet_does():
    says = explained(SHEET)
    for field in QUESTIONS:
        hint = re.search(r"^%s: .*;(.+)$" % field, FORM, flags=re.M).group(1)
        for text in (hint, SCHEMA["properties"][field]["description"]):
            assert [other for other in QUESTIONS if told(text) <= told(says["d_bin", other])] == [field], (field, text)
    assert len(QUESTIONS) == 10


def test_every_field_and_value_in_the_running_text_is_one():
    says = in_schema(SCHEMA)
    counts = {field for path in PLACES.values() for field, sub in spot(SCHEMA, path).items() if sub.get("type") == "integer"}
    spans = re.findall(r"`(\w+): (\w+)`", SHEET)
    for field, value in spans:
        takes = [fields[field] for fields in says.values() if field in fields]
        assert takes and (value.isdigit() and field in counts or value in {"yes", "no"}
                          or any(value in values for values in takes)), (field, value)
    assert len(spans) > 50
    assert "Three\nvalues of `d_bin` are new: `d0`, `d21_100` and `d101_up`." in SHEET


def test_the_sheet_pairs_deterministic_with_noise_as_the_checker_does():
    part = SHEET[SHEET.index("**`deterministic`** and **`noise`**"):SHEET.index("**`doe`** is")]
    pairs = {}
    for sentence in part.split(". "):
        said = re.findall(r"`(\w+): (\w+)`", sentence)
        for value in [value for field, value in said if field == "deterministic"]:
            pairs[value] = {value for field, value in said if field == "noise"}
    assert pairs == {value: {noise for noise in ps.SIXTEEN["noise"]
                             if not ps.check_spec(spec(deterministic=value, noise=noise))} for value in ("yes", "no")}
    assert "yes goes with none; no goes with low or high." in " ".join(FORM.replace("#", " ").split())


def test_the_sheet_names_the_words_for_yes_and_no_that_the_checker_takes():
    said = re.search(r"Write `yes` or `no`\.(.+?)stand for the same", " ".join(SHEET.split())).group(1)
    assert {"yes", "no", *re.findall(r"`(\w+)`", said)} == set(ps.YES_NO)


#: What the sheet tells a reader to say where two answers seem to fit, or where nobody knows. No run can show that one
#: of these is wrong: each is a decision, and a form filled in before it was turned round would no longer mean the same.
DECIDED = [
    "What the form does not ask goes into `notes`.",
    "one set of inputs with its answer. A design that was run at ten loads is ten cases if the load is an input.",
    "say `predict` as well, and also if you want the cause of something measured: the measurement then goes in.",
    "If the examples have to meet a target, the goal is `find_inputs`.",
    "or because the request wants all of them from one model. Otherwise write one spec for each,",
    "If you want numbers from the model and the equation only beside them, keep the form of the numbers and answer",
    "a known shape that only deforms is a `field` of displacements.",
    "of every port to every other; `over` then leaves that list out.",
    "| a whole number, 2 or more |",
    "Two classes have no order to state: write `ordered: no`.",
    "**Named spots are a `list`, however many.**",
    "as in *per weld*, take the second.",
    "as in *the torque for each speed and current*, take the point.",
    "when the same named pairs do so in every case, they are a `list` |",
    "names nothing of that kind and speaks only of a field, a map, a surface, a volume or a location, say `grid`.",
    "say `differs_by_case` for a mesh, points or contacts, `changes_during_run` for particles, and `same_every_case` "
    "for the other places.",
    "and remeshed parts do, also when each case starts from places of its own.",
    "Where a request leaves it open, `no` claims less.",
    "Where a request only asks for the history, say `whole_history`.",
    "- **`given`**: you hold the shapes",
    "- **`not_given`**: the shapes have to come from the data. Say it too when nobody has said who holds them.",
    "If the amplitudes run over `time` or `step`, so does the full answer, and both name it under `over`.",
    "such as a stress and a temperature, are plain inputs.",
    "a thickness that comes in four sizes is a number",
    "measured or not. It may vary over places too.",
    "A load over time is a `history`.",
    "without change says `no`, whatever happens within it: the question is about one cycle after another.",
    "If nobody knows, say `yes`: `no` claims that the order can be left out.",
    "With `make_samples`, say `unknown`.",
    "for how far repeated runs scatter: low if that is little beside the difference between cases.",
    "200 crash runs of a thousand steps each are 200 cases.",
    "With `goal: find_inputs`, say `no`.",
    "all through a heating cycle | `form: field`, `over: [mesh, time]`, `returns: whole_history` |",
    "**Valid means complete, and free of the faults in this table.** It does not mean that the answers are true, or "
    "that they all fit together.",
]
#: The same for words that the schema, which says less, has to have as well: ``(field, words)``.
DECIDED_TWICE = [
    ("N_bin", "more than 300, up to 5,000."),
    ("components", "a square table of one list against itself"),
    ("over", "when the same named pairs do so in every case, they are a list"),
    ("over", "an ordered step that is counted and is not clock time"),
    ("choices", "a pick from a list without an order, such as a material"),
    ("form", "a load or a condition over time or steps, measured or not."),
    ("form", "a signal or its spectrum, recorded or computed"),
]


def test_the_sheet_still_says_what_was_decided():
    text, descriptions = " ".join(SHEET.split()), {}
    assert [phrase for phrase in DECIDED if text.count(phrase) != 1] == []
    for path in PLACES.values():
        for field, sub in spot(SCHEMA, path).items():
            descriptions.setdefault(field, []).append(sub["description"])
    for field, phrase in DECIDED_TWICE:
        assert text.replace("`", "").count(phrase) == 1, phrase
        assert any(phrase in said for said in descriptions[field]), (field, phrase)


def test_the_sheet_says_what_the_program_does(tmp_path, capsys):
    """What the sheet says of reading, paths and exit codes, each beside the run that it describes."""
    text, form = " ".join(SHEET.split()), " ".join(FORM.replace("#", " ").split())
    bad = written(tmp_path, json.dumps(spec(noise="low", d_bin="d0")), "bad.json")
    exits = ps.main(["check", str(EXAMPLES[0])]), ps.main(["check", str(bad)])
    assert "exits %d when the spec is valid and %d when it is not, with one line for each fault it finds." % exits in text
    assert len(capsys.readouterr().err.splitlines()) == 2
    shown = re.search(r"counts entries from 0: `assumed: \[([^]]+)\]`", text).group(1).split(", ")
    assert "outputs.0.layout" in shown and ps.check_spec(spec(FIELD, assumed=shown)) == []
    assert "A file without a `spec_version` line is a version 1 sheet." in text
    assert "\nspec_version:" not in FORM_1.read_text(encoding="utf-8") and "\nspec_version:" in FORM
    assert [ps.check_file(path)[1] for path in (FORM_1, FORM_2)] == [1, 2]
    assert "upgrade my-sheet.yaml` prints the whole document, in JSON." in text
    ps.main(["upgrade", str(FORM_1)])
    assert json.loads(capsys.readouterr().out)["spec_version"] == "2.0"
    assert "A `curve` names lines and no place." in text and "A curve names lines and no place." in form
    assert "without `over`, one number: how many numbers are handed over" in text
    assert "without over, one number: how many numbers are handed over" in form
    assert "how many of the inputs that `d_bin` counts are a pick from a list" in text
    assert "how many of the inputs that d_bin counts are a pick from a list" in form
    picks = [spec(d_bin="d1_3", inputs={"choices": count, "others": []}) for count in (0, 3, 4)]
    assert [ps.check_spec(document) == [] for document in picks] == [True, True, False]
    assert "**Nothing is filled in silently.** A field that is needed and missing stops the check, and the message" in text
    for field in [field for field in spec() if field != "spec_version"]:
        fault, = [said for _, said in ps.check_spec({k: v for k, v in spec().items() if k != field})]
        assert field in fault


def test_the_blank_form_starts_from_the_answers_that_claim_least():
    """The sheet says what to write where nobody knows, and the blank form must not start from anything else."""
    text, form = " ".join(SHEET.split()), ps.check_file(FORM_2)[0]
    least = dict.fromkeys(QUESTIONS, "no")
    assert "claims least: `unknown` for `response_class`, `no` for a need," in text
    least["response_class"] = "unknown"
    assert "no time to tune the model? If nobody has said, write `yes`." in text
    least["low_tuning_budget"] = "yes"
    assert "itself, and `yes` if you need neither." in text
    least["conformal_ok"] = "yes"
    assert {field: form[field] for field in least} == least
    assert "If nobody knows, say `yes`: `no` claims that the order can be left out." in text
    assert re.search(r"^# order_matters: yes +# yes \| no ;", FORM, flags=re.M)


def test_the_sheet_counts_a_picture_and_a_matrix_right():
    a, b, size = re.search(r"picture of (\d+) by (\d+) cells is `over: \[grid\]` and\s+`size: \[(\d+)", SHEET).groups()
    n, m, entries = re.search(r"One of (\d+) by (\d+)\s+has (\d+)\.", SHEET).groups()
    assert int(a) * int(b) == int(size) and n == m and int(n) * int(m) == int(entries)
    comment, first, second = re.search(r"over: \[frequency, list\] +# (.+)\n +size: \[(\d+), (\d+)\]", SHEET).groups()
    assert re.findall(r"\d+", comment) == [first, second]


# --------------------------------------------------------------------------- #
# Every value can be used, and so can every line of the sheet.
# --------------------------------------------------------------------------- #
def completed(output):
    """The output with what its form needs and it does not say."""
    out = {"name": "x", **output}
    form = out.setdefault("form", "field" if set(out) & {"layout", "at", "new_points"} else "amplitudes"
                          if "rebuilds" in out else "curve" if "over" in out or "returns" in out else "single")
    if form in ("single", "curve", "field"):
        out = {"values": "real", "components": "scalar", **out}
    if out.get("values") == "label":
        out.setdefault("labels", {"count": 2, "ordered": "no"})
    if out.get("components") in ("matrix", "several"):
        out.setdefault("n_components", 4)
    if form == "field":
        out = {"over": ["grid"], "layout": "same_every_case", "new_points": "no", **out}
    if form == "curve":
        out.setdefault("over", ["time"])
    if set(out.get("over", ())) & {"time", "step"}:
        out.setdefault("returns", "whole_history")
    if out.get("returns") in ("next_step", "rate"):
        out.setdefault("judged_on", "one_call")
    if form == "amplitudes":
        out["rebuilds"] = [completed({**FULL, **entry}) for entry in out.get("rebuilds", [FULL])]
        for entry in out["rebuilds"]:
            for field in ("returns", "judged_on", "new_points"):
                entry.pop(field, None)
    return out


def with_value(place, field, value):
    """A document that gives this value in this place, and is otherwise as plain as it can be."""
    if place == "output":
        entry = {field: [value] if field == "over" else value}
        if field == "over" and value in ps.PLACES:
            entry["form"] = "field"
        if field == "judged_on":
            entry["returns"] = "next_step"
        return spec(completed(entry), needs_equation_interpretability="yes")
    if place == "labels":
        return spec(completed({"values": "label", "labels": {"count": 2, "ordered": "no", field: value}}))
    if place == "rebuilds":
        entry = {field: [value] if field == "over" else value}
        lines = entry.get("form") == "curve" or field == "over" and value in ps.LINES
        return spec(completed({"rebuilds": [{**({"form": "curve", "over": ["time"]} if lines else {}), **entry}]}))
    if place == "others":
        entry = {"form": "shape", "given_as": "points", field: [value] if field == "over" else value}
        if entry["form"] != "shape":
            del entry["given_as"]
        if value == "label":
            entry["labels"] = {"count": 2, "ordered": "no"}
        if value in ("matrix", "several"):
            entry["n_components"] = 4
        return spec(others=[entry], order_matters="yes")
    more = {field: value}
    if field in ("deterministic", "noise"):
        repeatable = value in ("yes", "none")
        more = {"deterministic": "yes" if repeatable else "no", "noise": "none" if repeatable else "low", **more}
    return spec(others=[{"form": "state"}] if value == "d0" else [], **more)


def needs(text):
    """``(place, field, cell)`` for every row of the sheet's tables with a column that says when a field is needed."""
    place = None
    for line in text.splitlines():
        cells = [cell.strip() for cell in line.strip("|").split("|")] if line.startswith("|") else []
        if len(cells) != 3 or cells[0] in HEADERS:
            place = HEADERS.get(cells[0]) if len(cells) == 3 else None
        elif place and cells[0].startswith("`"):
            fields, parts = re.findall(r"`(\w+)`", cells[0]), cells[2].split("; ")
            for number, field in enumerate(fields):
                yield place, field, parts[number] if len(parts) == len(fields) else cells[2]


def test_a_field_is_needed_exactly_where_the_sheet_says_so():
    """`always` is what the schema requires. For the rest, a document that is valid with the field is refused without it
    for the values that the sheet names, and for no other."""
    first = {"document": (), "output": ("outputs", 0), "rebuilds": ("outputs", 0, "rebuilds", 0),
             "others": ("inputs", "others", 0)}
    says, always, tried = in_schema(SCHEMA), {place: set() for place in PLACES}, 0
    for place, field, cell in needs(SHEET):
        named = set(re.findall(r"`(\w+)`", cell)) - {"over"}
        if cell == "always":
            always[place].add(field)
        if cell == "always" or cell.startswith("no"):
            continue
        given = "others" if place == "document" else place          # `order_matters` goes with an input
        kind = next(kind for kind in ("form", "values", "components", "returns", "over") if named <= says[given][kind])
        for value in says[given][kind]:
            document = with_value(given, kind, value)
            holder = document
            for step in first[place]:
                holder = holder[step]
            holder.pop(field, None)
            assert bool(ps.check_spec(document)) == (value in named), (place, field, value)
            tried += 1
    assert tried == 89                          # every value of the kind, for each of the 16 fields with a condition
    for place, path in PLACES.items():
        holder = SCHEMA
        for name in path:
            holder = holder["properties"][name]
            holder = holder.get("items", holder)
        assert always[place] == set(holder["required"]) - set(ps.SIXTEEN), place


@pytest.mark.parametrize("place", PLACES)
def test_every_value_can_be_given_in_a_valid_document(place):
    tried = 0
    for field, values in in_schema(SCHEMA)[place].items():
        for value in sorted(values):
            assert ps.check_spec(with_value(place, field, value)) == [], (place, field, value)
            tried += 1
    assert tried or place == "inputs"


def test_every_line_of_how_to_say_it_is_valid():
    part = SHEET[SHEET.index("## 4."):SHEET.index("## 5.")]
    rows = re.findall(r"^\| (?!what is wanted|---)(.+?) \| (.+) \|$", part, flags=re.M)
    assert len(rows) == 30
    output = spot(SCHEMA, PLACES["output"])
    fields = {"properties": {**SCHEMA["properties"], **spot(SCHEMA, PLACES["inputs"]), **output}}
    for wanted, said in rows:
        given = {}
        for span in re.findall(r"`([^`]+)`", said):
            if ":" in span:
                given.update(ps._typed(ps._yaml_tree(span), fields))
        document = spec(completed({k: v for k, v in given.items() if k in output}),
                        others=given.get("others", ()), order_matters="yes", needs_equation_interpretability="yes",
                        goal=given.get("goal", "predict"))
        assert given and ps.check_spec(document) == [], (wanted, ps.check_spec(document))


def test_the_first_lines_shown_in_the_sheet_are_valid(tmp_path):
    block = SHEET[SHEET.index("```yaml") + 7:]
    text = block[:block.index("```")] + "".join("%s: %s\n" % line for line in ANSWERS.items())
    assert ps.check_file(written(tmp_path, text))[1:] == (2, [])


def test_the_form_asks_for_no_method():
    known = {word for fields in in_schema(SCHEMA).values() for field, values in fields.items()
             for word in (field, *values)}
    methods = r"network|kernel|tree|forest|boost|polynom|regress|spline|interpol|neighbo|ensemble|bayes|learner"
    assert [word for word in known if re.search(methods, word, flags=re.I)] == []


# --------------------------------------------------------------------------- #
# The blank form and the filled specs.
# --------------------------------------------------------------------------- #
def test_the_blank_form_is_valid_and_owns_up_to_its_answers():
    document, version, problems = ps.check_file(FORM_2)
    assert (version, problems) == (2, [])
    unanswered = [field for field in document if field not in ("spec_version", "problem_name", "assumed")]
    assert document["assumed"] == unanswered


def test_every_commented_line_of_the_blank_form_can_be_used(tmp_path):
    document, _ = ps.read_spec(written(tmp_path, filled(FORM)))
    assert "F003" not in fired(document)


@pytest.mark.parametrize("path", EXAMPLES, ids=[path.stem for path in EXAMPLES])
def test_a_filled_spec_is_valid(path):
    document, version, problems = ps.check_file(path)
    assert (version, problems) == (2, [])
    assert "assumed" not in document


@pytest.mark.parametrize("path", EXAMPLES, ids=[path.stem for path in EXAMPLES])
def test_the_comments_of_a_filled_spec_fit_its_answers(path):
    """The number of cases lies in its bin, the number of inputs in its own, and `a by b` cells are the size."""
    text, (document, _) = path.read_text(encoding="utf-8"), ps.read_spec(path)
    cases = int(re.search(r"^N_bin: \w+ +# ([\d,]+) ", text, flags=re.M).group(1).replace(",", ""))
    least = {"tiny": 1, "small": 30, "medium": 300, "large": 5000}
    assert document["N_bin"] == max((name for name in least if least[name] <= cases), key=least.get)
    low, high = (int(end) for end in (re.findall(r"\d+", document["d_bin"]) * 2)[:2])
    for word in re.findall(r"\w+", re.search(r"^d_bin: .*", text, flags=re.M).group()):
        assert low <= {"two": 2, "four": 4, "six": 6, "eight": 8}.get(word, low) <= high
    for size, a, b in re.findall(r"size: \[(\d+)\] +# (\d+) by (\d+)", text):
        assert int(size) == int(a) * int(b)
    for count in re.findall(r"(\w+) (?:inputs|numbers) change", document["notes"]):
        assert count.lower() in re.search(r"^d_bin: .*", text, flags=re.M).group()
    if document["doe"] == "full_factorial":
        assert "# three levels of each dimension" in text and "# four dimensions" in text and cases == 3 ** 4
    if document["outputs"][0].get("returns") == "next_step":
        told_so = r"([\d.]+) seconds later.+a thousand\s+times for a run of (\d+) seconds"
        later, long = re.search(told_so, text, flags=re.S).groups()
        assert document["outputs"][0]["size"] == [1000] and round(1000 * float(later), 6) == int(long)
        assert document["inputs"]["others"][0]["size"] == [document["outputs"][0]["n_components"]]


#: What was worked out for each filled spec: its picks, the sizes and units it states, and words of its comments.
WORKED_OUT = {
    "strut-buckling-load": (1, [], ["kN"], ["Six inputs change", "a thicker wall never lowers the load"]),
    "plate-deflection-field": (0, [1681], ["mm"], ["Eight numbers change", "eight numbers", "41 by 41 points"]),
    "bar-torsion-from-section": (0, [4096], ["mm^4", "1/mm^3"], [
        "64 by 64 cells", "a slit through a closed wall takes most of the stiffness away"]),
    "beam-tip-response": (1, [400], ["mm/N"], ["Six inputs change", "the same 400 frequencies in every run"]),
    "pendulum-step": (0, [1000, 2], [None], ["0.02 seconds later", "20 seconds"]),
    "disc-spring-for-load-curve": (0, [21], ["N"], ["four dimensions", "81 springs"]),
}


def test_a_filled_spec_says_what_was_worked_out_for_it():
    assert set(WORKED_OUT) == {path.stem for path in EXAMPLES}
    for path in EXAMPLES:
        document, text = ps.read_spec(path)[0], " ".join(path.read_text(encoding="utf-8").split())
        choices, sizes, units, said = WORKED_OUT[path.stem]
        entries = document["outputs"] + document["inputs"]["others"]
        assert document["inputs"]["choices"] == choices, path.stem
        assert [number for entry in entries for number in entry.get("size", ())] == sizes, path.stem
        assert [output.get("units") for output in document["outputs"]] == units, path.stem
        assert [words for words in said if words not in text] == [], path.stem


def test_the_sheet_lists_the_filled_specs_and_they_differ_in_kind():
    assert sorted(re.findall(r"\]\(v2-examples/([\w-]+\.yaml)\)", SHEET)) == [path.name for path in EXAMPLES]
    assert "holds six filled ones" in SHEET and "## 7. Six filled specs" in SHEET and len(EXAMPLES) == 6
    kinds = {}
    for path in EXAMPLES:
        document, _ = ps.read_spec(path)
        first = document["outputs"][0]
        kinds[path.stem] = (document["goal"], first["form"], first.get("values"), first.get("returns"),
                            [entry["form"] for entry in document["inputs"]["others"]])
    assert kinds == {
        "strut-buckling-load": ("predict", "single", "real", None, []),
        "plate-deflection-field": ("predict", "field", "real", None, []),
        "bar-torsion-from-section": ("predict", "single", "real", None, ["shape"]),
        "beam-tip-response": ("predict", "curve", "complex", None, []),
        "pendulum-step": ("predict", "curve", "real", "next_step", ["state"]),
        "disc-spring-for-load-curve": ("find_inputs", "curve", "real", None, []),
    }


# --------------------------------------------------------------------------- #
# Reading.
# --------------------------------------------------------------------------- #
def test_a_yaml_file_is_read_as_it_is_written(tmp_path):
    text = yaml.safe_dump(spec(but(SINGLE, units="1")))
    text += "problem_name: no\ndate: 2026-08-15\nnotes: 1e3\nauthor: 0o17\n"
    document, version, problems = ps.check_file(written(tmp_path, text))
    assert (version, problems) == (2, [])
    assert [document[field] for field in ps.FREE_TEXT] == ["no", "0o17", "1e3", "2026-08-15"]
    assert document["outputs"][0]["units"] == "1" and document["inputs"]["choices"] == 0


@pytest.mark.parametrize("yes, no", [("yes", "no"), ("true", "false"), ("ON", "Off"), ("1", "0"), ("Y", "n")])
def test_yes_and_no_have_the_spellings_of_version_1(tmp_path, yes, no):
    plain = spec(needs_inverse="yes")
    text = re.sub(r"(?m)'yes'$", yes, re.sub(r"(?m)'no'$", no, yaml.safe_dump(plain, default_style="'")))
    assert "'yes'" not in text and "'no'" not in text
    assert ps.check_file(written(tmp_path, text)) == (plain, 2, [])


def test_json_true_is_yes_and_a_json_number_can_be_text(tmp_path):
    plain = spec(but(SINGLE, units="1"), needs_inverse="yes")
    spoken = json.loads(json.dumps(plain).replace('"yes"', "true").replace('"no"', "false"))
    spoken["spec_version"], spoken["outputs"][0]["units"] = 2.0, 1
    assert ps.check_file(written(tmp_path, json.dumps(spoken), "spec.json")) == (plain, 2, [])


def test_other_loaders_documents_pass_too():
    """A caller may hand over what its own YAML loader made: true for yes, and numbers as numbers."""
    for path in [*EXAMPLES, FORM_2]:
        assert ps.check_spec(yaml.safe_load(path.read_text(encoding="utf-8"))) == []
    dated = yaml.safe_load("date: 2026-08-15")
    assert not isinstance(dated["date"], str) and ps.check_spec(spec(**dated)) == []
    assert [name for name, _ in ps.check_spec(spec(but(FIELD, over=("mesh", "time"))))] == ["F003"]


def test_a_mark_at_the_start_a_repeated_value_and_yaml_in_braces_are_read(tmp_path):
    plain = spec(SINGLE, but(SINGLE, name="other"))
    for text, version in ((yaml.safe_dump(plain), 2), (json.dumps(plain), 2), (sheet_1(), 1)):
        assert ps.check_file(written(tmp_path, "\ufeff" + text))[1:] == (version, [])
    shared = {"count": 2, "ordered": "no"}
    twice = spec(but(SINGLE, values="label", labels=shared), but(SINGLE, name="other", values="label", labels=shared))
    twice["outputs"][1]["labels"] = twice["outputs"][0]["labels"]
    text = yaml.safe_dump(twice)
    assert "*id001" in text and ps.check_file(written(tmp_path, text))[1:] == (2, [])
    assert ps.check_file(written(tmp_path, yaml.safe_dump(plain, default_flow_style=True, width=9999)))[1:] == (2, [])


def test_blank_lines_do_not_keep_the_reader_busy(tmp_path):
    """Fifty thousand blank lines are read at once; a search that starts again at each of them takes most of a minute."""
    code = "import sys; from opencontractml import problem_spec as ps; sys.exit(ps.main(['check', sys.argv[1]]))"
    blank = written(tmp_path, "\n" * 50_000, "blank.yaml")
    run = subprocess.run([sys.executable, "-c", code, str(blank)], capture_output=True, text=True, timeout=20,
                         check=False, env={**os.environ, "PYTHONPATH": str(Path(ps.__file__).parents[1])})
    assert run.returncode == 1 and run.stderr.count("F002") == len(ps.SIXTEEN)


def test_a_path_with_a_number_of_any_length_is_only_a_path():
    for number, there in (("0", True), ("1", False), ("9" * 10, False), ("9" * 5000, False), ("0" * 5000, False)):
        assert fired(spec(assumed=["outputs.%s.name" % number])) == (set() if there else {"F015"}), len(number)


def test_a_few_aliases_cannot_grow_without_end(tmp_path):
    lines = ["a0: &a0 [1, 1, 1, 1, 1, 1, 1, 1, 1, 1]"]
    lines += ["a%d: &a%d [%s]" % (n, n, ", ".join(["*a%d" % (n - 1)] * 10)) for n in range(1, 12)]
    _, _, problems = ps.check_file(written(tmp_path, 'spec_version: "2.0"\n' + "\n".join(lines)))
    assert [name for name, _ in problems] == ["F001"] and "more than 100000 values" in problems[0][1]


def test_without_pyyaml_a_sheet_and_json_are_read_and_yaml_says_what_to_do(tmp_path, monkeypatch):
    path = written(tmp_path, json.dumps(spec()), "spec.json")
    monkeypatch.setitem(sys.modules, "yaml", None)
    assert ps.check_file(path)[1:] == (2, [])
    assert ps.check_file(FORM_1)[1:] == (1, [])
    _, _, problems = ps.check_file(EXAMPLES[0])
    assert [name for name, _ in problems] == ["F001"]
    assert "PyYAML, which reads it, is not installed" in problems[0][1]


def test_a_file_that_cannot_be_opened_is_a_fault_and_not_a_crash(tmp_path):
    (tmp_path / "latin.yaml").write_bytes(b"notes: caf\xe9\n")
    for path in (tmp_path / "none.yaml", tmp_path, tmp_path / "latin.yaml"):
        document, version, problems = ps.check_file(path)
        assert (document, version) == (None, 0) and [name for name, _ in problems] == ["F001"]


# --------------------------------------------------------------------------- #
# The command line.
# --------------------------------------------------------------------------- #
def test_check_exits_1_when_one_spec_of_several_is_not_valid(tmp_path, capsys):
    bad = written(tmp_path, yaml.safe_dump(spec(noise="low")), "bad.yaml")
    assert ps.main(["check", str(FORM_1), str(EXAMPLES[0])]) == 0
    out, err = capsys.readouterr()
    assert out.splitlines() == ["%s: valid (a version 1 sheet)" % FORM_1, "%s: valid" % EXAMPLES[0]] and err == ""
    assert ps.main(["check", str(EXAMPLES[0]), str(bad), str(EXAMPLES[1])]) == 1
    out, err = capsys.readouterr()
    assert [line.endswith(": valid") for line in out.splitlines()] == [True, True]
    assert err == "%s: F013: deterministic is yes, but noise is low\n" % bad


def test_a_valid_spec_with_guesses_says_how_many(capsys):
    assert ps.main(["check", str(FORM_2)]) == 0
    guessed = len(yaml.safe_load(FORM_2.read_text(encoding="utf-8"))["assumed"])
    assert capsys.readouterr().out == "%s: valid, with %d path(s) in assumed\n" % (FORM_2, guessed)


def test_upgrade_prints_a_document_that_checks(tmp_path, capsys):
    assert ps.main(["upgrade", str(FORM_1)]) == 0
    printed = capsys.readouterr().out
    assert ps.check_file(written(tmp_path, printed, "up.json")) == (ps.check_file(FORM_1)[0], 2, [])
    assert ps.main(["upgrade", str(written(tmp_path, sheet_1(noise=None)))]) == 1
    assert capsys.readouterr().out == ""


def test_the_module_runs_as_a_command_where_the_console_cannot_show_a_file_name(tmp_path):
    path = written(tmp_path, json.dumps(spec()), "\u03a9.json")
    environment = {**os.environ, "PYTHONPATH": str(FOLDER.parents[1] / "src"), "PYTHONIOENCODING": "ascii"}
    run = subprocess.run([sys.executable, "-m", "opencontractml.problem_spec", "check", str(path)],
                         env=environment, capture_output=True, text=True, timeout=60)
    assert (run.returncode, run.stderr) == (0, "")
    assert run.stdout.rstrip().endswith("\\u03a9.json: valid")


def test_checks_lists_every_check(capsys):
    assert ps.main(["checks"]) == 0
    listed = capsys.readouterr().out
    assert [tuple(line.split("  ", 1)) for line in listed.splitlines()] == list(ps.CHECKS)
    with contextlib.redirect_stdout(io.StringIO()) as plain:        # a stream without an encoding to change
        assert ps.main(["checks"]) == 0
    assert plain.getvalue() == listed
