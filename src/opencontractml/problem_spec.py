"""Read and check a problem spec: what a surrogate model must answer, written down before one is built.

Version 2 states what the model is for, what comes out and what goes in, beside the sixteen answers of version 1.
Its structure is ``schemas/problem-spec-v2/problem-spec.schema.json``. This module applies that schema, adds what a
JSON Schema cannot state, and is the authority where the two could be read differently. In the repository,
``examples/problem-spec/`` explains every field and holds a blank form and six filled ones::

    python -m opencontractml.problem_spec check my-problem.yaml [more ...]
    python -m opencontractml.problem_spec upgrade my-sheet.yaml
    python -m opencontractml.problem_spec checks

``check`` exits 0 when every spec is valid and 1 when one is not, with one line for each fault it finds. ``upgrade``
prints a version 1 sheet as a version 2 document, in JSON. ``checks`` lists what is checked.

A file without ``spec_version`` is read as a version 1 sheet, sixteen ``field: value`` lines. Its answers are not
changed, and what version 2 adds to them is what version 1 took for granted (:data:`VERSION_1_SCOPE`).

JSON and version 1 sheets need the standard library alone. PyYAML, which this package requires, reads any other YAML
file; where it is missing, the check fails and says so.
"""

from __future__ import annotations

import argparse
import difflib
import json
import math
import re
import sys
from collections.abc import Callable, Iterable, Sequence
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

from .verify import _shipped_text, schema_errors, schema_unsupported

__all__ = ["CHECKS", "SCHEMA_PATH", "SIXTEEN", "VERSION_1_SCOPE", "SpecError", "check_file", "check_spec",
           "load_schema", "read_spec", "upgrade"]

#: Where the schema lives inside this package.
SCHEMA_PATH = ("schemas", "problem-spec-v2", "problem-spec.schema.json")

#: Free text that either version may carry.
FREE_TEXT = ("problem_name", "author", "notes", "date")

#: How yes and no may be written, in any case.
YES_NO = {**dict.fromkeys(("yes", "true", "y", "1", "on"), "yes"),
          **dict.fromkeys(("no", "false", "n", "0", "off"), "no")}

#: The words of ``over``: a field names at least one place, a curve names lines alone.
PLACES = ("grid", "mesh", "points", "particles", "contacts", "directions", "distance")
LINES = ("time", "step", "frequency", "variable", "list")

#: The sixteen answers, in the order of version 1's sheet, with the values version 1 allows.
SIXTEEN: dict[str, tuple[str, ...]] = {
    "response_class": ("known_physics_low_order", "smooth_nonlinear", "kinked_nonsmooth", "discontinuous", "unknown"),
    "deterministic": ("yes", "no"),
    "noise": ("none", "low", "high"),
    "doe": ("full_factorial", "space_filling", "observational"),
    "N_bin": ("tiny", "small", "medium", "large"),
    "d_bin": ("d1_3", "d4_10", "d11_20"),
    "needs_inverse": ("yes", "no"),
    "needs_gradients": ("yes", "no"),
    "needs_smooth_sweeps": ("yes", "no"),
    "needs_monotonicity": ("yes", "no"),
    "needs_native_uq": ("yes", "no"),
    "conformal_ok": ("yes", "no"),
    "needs_honest_extrapolation": ("yes", "no"),
    "deployment_tiny": ("yes", "no"),
    "needs_equation_interpretability": ("yes", "no"),
    "low_tuning_budget": ("yes", "no"),
}
#: The most plain inputs each ``d_bin`` stands for; ``d101_up`` has no upper end.
MOST_INPUTS = {"d0": 0, "d1_3": 3, "d4_10": 10, "d11_20": 20, "d21_100": 100}

#: What a version 1 sheet leaves unsaid: one real number, predicted from plain numbers, learned from runs.
VERSION_1_SCOPE: dict[str, Any] = {
    "spec_version": "2.0", "goal": "predict", "learns_from": "runs",
    "outputs": [{"name": "output", "form": "single", "values": "real", "components": "scalar"}],
    "inputs": {"choices": 0, "others": []},
}

#: The most values a YAML file may hold: far more than any spec, and a bound on what a few aliases can grow into.
MOST_VALUES = 100_000
#: The most bytes a file may hold: a long spec has a tenth of that, and what is read takes time and memory.
MOST_BYTES = 200_000

#: What stands where units should: a value without units writes 1.
NOT_UNITS = frozenset({"", "-", "--", "?", "n/a", "na", "nan", "no", "none", "null", "~", "tbd", "todo", "unknown",
                       "unit", "units", "not applicable", "not stated", "no units", "unitless", "dimensionless"})

CHECKS: tuple[tuple[str, str], ...] = (
    ("F001", "the file can be read, holds one mapping, and gives no field twice"),
    ("F002", "a version 1 sheet has all sixteen fields, each once and with one of its values, and no other field"),
    ("F003", "the document has every field it needs and none that is unknown, each with one of its values"),
    ("F004", "an output that is a field names a place in `over`, a curve names lines alone, amplitudes may name lines, "
             "and the rest have no `over`; only `variable` and `list` are written twice"),
    ("F005", "a single value, a curve and a field state `values` and `components`, and an equation and a shape have "
             "neither; `labels` goes with `label`, and `n_components` with `matrix` and `several`"),
    ("F006", "an output that is a field states `layout` and `new_points`, and no other output does; `at` goes with a "
             "field that names `grid` or `mesh`"),
    ("F007", "an output over time or steps states `returns`; any other output may state it only as `rate`, and a "
             "shape never; `judged_on` goes with `next_step` and `rate`"),
    ("F008", "amplitudes state what they rebuild, and no other output does"),
    ("F009", "units, where stated, are units: a value without units writes `1`"),
    ("F010", "no two outputs have one name"),
    ("F011", "there is an input, unless the goal is `make_samples`: `d_bin` is not `d0`, or `others` has an entry"),
    ("F012", "an input that is a history needs `order_matters`; one that is a shape needs `given_as`, and no other "
             "input has it"),
    ("F013", "`deterministic: yes` goes with `noise: none`, and `deterministic: no` with `low` or `high`"),
    ("F014", "`size` has one number for each word of `over`, and one number where an input has no `over`"),
    ("F015", "every path in `assumed` is in the document"),
    ("F016", "an equation goes with `needs_equation_interpretability: yes`"),
    ("F017", "there are no more `choices` than `d_bin` counts"),
)
Problem = tuple[str, str]


class SpecError(Exception):
    """The file cannot be read, or is a version 1 sheet that is not complete; ``problems`` names the faults."""

    def __init__(self, problems: Sequence[Problem]) -> None:
        super().__init__("; ".join("%s: %s" % problem for problem in problems))
        self.problems = list(problems)


@lru_cache(maxsize=1)
def load_schema() -> dict[str, Any]:
    """The schema this package ships. One that the walker cannot apply in full is an error, never a skip."""
    schema = json.loads(_shipped_text(SCHEMA_PATH))
    unsupported = schema_unsupported(schema)
    if unsupported:
        raise SpecError([("F003", "the schema uses what this checker cannot apply: %s" % "; ".join(unsupported))])
    return schema


# --------------------------------------------------------------------------- #
# Reading.
# --------------------------------------------------------------------------- #
def _json_tree(text: str) -> Any:
    def each_once(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        tree: dict[str, Any] = {}
        for key, value in pairs:
            if key in tree:
                raise ValueError("%r is given twice" % key)
            tree[key] = value
        return tree
    return json.loads(text, object_pairs_hook=each_once)


def _yaml_tree(text: str) -> Any:
    """A YAML document with every scalar as its own text, so that no date, number or `no` is guessed at here."""
    import yaml  # noqa: PLC0415 -- a version 1 sheet and a JSON file are read without it
    count, inside = 0, set()

    def tree(node: Any) -> Any:
        nonlocal count
        count += 1
        if count > MOST_VALUES or id(node) in inside:       # an alias may repeat a value, and could do so without end
            raise ValueError("line %d: a value that holds itself, or more than %d values"
                             % (node.start_mark.line + 1, MOST_VALUES))
        if isinstance(node, yaml.ScalarNode):
            return node.value
        inside.add(id(node))
        out: Any = [tree(item) for item in node.value] if isinstance(node, yaml.SequenceNode) else {}
        for key, value in node.value if isinstance(node, yaml.MappingNode) else ():
            line = key.start_mark.line + 1
            if not isinstance(key, yaml.ScalarNode):
                raise ValueError("line %d: a field name is plain text" % line)
            if key.value in out:
                raise ValueError("line %d: %r is given twice" % (line, key.value))
            out[key.value] = tree(value)
        inside.discard(id(node))
        return out

    try:
        return tree(yaml.compose(text, Loader=yaml.BaseLoader))
    except yaml.YAMLError as exc:
        raise ValueError(" ".join(str(exc).split())) from None


def _typed(value: Any, schema: Any) -> Any:
    """The document with each answer in the type of its field: `true` is `yes`, and the text `4` is the number."""
    if not isinstance(schema, dict):
        return value
    if isinstance(value, dict):
        fields = schema.get("properties", {})
        return {key: _typed(item, fields.get(key)) for key, item in value.items()}
    if isinstance(value, list):
        return [_typed(item, schema.get("items")) for item in value]
    if any(allowed is True for allowed in schema.get("enum", ())):
        return YES_NO.get(str(value).strip().lower(), value)
    if schema.get("type") == "integer" and (isinstance(value, float) and value.is_integer() or
                                            isinstance(value, str) and re.fullmatch(r"\s*[0-9]{1,18}\s*", value)):
        return int(value)
    if schema.get("type") == "string" and isinstance(value, (int, float, date)) and not isinstance(value, bool):
        return str(value)                           # a JSON file may write units as a number, a YAML loader make a date
    return value


def _near(word: Any, words: Iterable[str]) -> str:
    near = difflib.get_close_matches(str(word), list(words), n=1)
    return "; did you mean %r?" % near[0] if near else ""


def _read_sheet(text: str) -> tuple[dict[str, str], dict[str, str]]:
    """The sixteen answers and the free text of a version 1 sheet; SpecError names its faults."""
    answers: dict[str, str] = {}
    free: dict[str, str] = {}
    problems: list[Problem] = []
    for number, line in enumerate(text.split("\n"), 1):      # splitlines() would also cut a comment at a form feed
        body = line.split("#", 1)[0].strip()
        if not body:
            continue
        key, colon, value = body.partition(":")
        key, value = key.strip(), value.strip()
        if not colon or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            problems.append(("F002", "line %d: %r is not `field: value`" % (number, line.strip())))
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        if key in FREE_TEXT:
            free[key] = value
        elif key not in SIXTEEN:
            if key in load_schema()["properties"]:  # one line that helps, not one for each line of a nested file
                raise SpecError([("F002", "line %d: %r is a field of version 2, and the file has no spec_version; add "
                                          "the line spec_version: \"2.0\"" % (number, key))])
            problems.append(("F002", "line %d: %r is not a field of the sheet%s" % (number, key, _near(key, SIXTEEN))))
        elif key in answers:
            problems.append(("F002", "line %d: %r is given twice" % (number, key)))
        else:
            value = value.strip()
            answers[key] = YES_NO.get(value.lower(), value) if SIXTEEN[key] == ("yes", "no") else value
    for field, allowed in SIXTEEN.items():
        if field not in answers:
            problems.append(("F002", "%s is missing%s" % (field, _takes(allowed))))
        elif answers[field] in load_schema()["properties"][field]["enum"]:
            if answers[field] not in allowed:
                problems.append(("F002", "%s is %s, a value that version 2 added, and the file has no spec_version"
                                 % (field, answers[field])))
        else:
            problems.append(("F002", "%s is %r%s" % (field, answers[field], _takes(allowed, answers[field]))))
    if problems:
        raise SpecError(problems)
    return answers, free


def upgrade(answers: dict[str, str], free: dict[str, str] | None = None) -> dict[str, Any]:
    """The answers of a version 1 sheet, unchanged, in a version 2 document."""
    scope = json.loads(json.dumps(VERSION_1_SCOPE))
    return {"spec_version": scope.pop("spec_version"), **(free or {}), **scope, **{f: answers[f] for f in SIXTEEN}}


def read_spec(path: Path | str) -> tuple[dict[str, Any], int]:
    """``(document as version 2, the version it was written in)``. SpecError when it cannot be read."""
    try:
        if Path(path).stat().st_size > MOST_BYTES:
            raise SpecError([("F001", "the file holds more than %d bytes, far more than any spec" % MOST_BYTES)])
        text = Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise SpecError([("F001", "cannot read the file: %s" % exc)]) from None
    braces = text.lstrip().startswith("{")
    if not braces and not re.search(r"""(?m)^[^\S\n]*["']?spec_version["']?\s*:""", text):
        return upgrade(*_read_sheet(text)), 1
    faults = []
    for language, reader in (("JSON", _json_tree), ("YAML", _yaml_tree))[not braces:]:
        try:
            document = _typed(reader(text), load_schema())
            break
        except ImportError:
            faults.append("this is a YAML file, and PyYAML, which reads it, is not installed: install it or write the "
                          "spec as JSON")
        except (ValueError, RecursionError) as exc:
            why = exc if isinstance(exc, ValueError) else "it is nested too deeply"
            faults.append("cannot read the file as %s: %s" % (language, why))
    else:
        raise SpecError([("F001", fault) for fault in faults])
    if not isinstance(document, dict):
        raise SpecError([("F001", "the document must be a mapping of fields to answers")])
    return document, 2


# --------------------------------------------------------------------------- #
# Checking.
# --------------------------------------------------------------------------- #
def _takes(allowed: Iterable[Any], given: Any = None) -> str:
    """The end of a message about a field with a list of values; "" for a field without one."""
    words = [word for word in allowed if isinstance(word, str)]
    return "; it takes %s%s" % (", ".join(words), _near(given, words) if given is not None else "") if words else ""


def _path(at: str, name: Any) -> str:
    """The path of a field or an entry, as `assumed` writes it; a name that could be misread is quoted."""
    name = name if re.fullmatch(r"\w+", str(name)) else repr(name)
    return "%s.%s" % (at, name) if at else str(name)


def _schema_problems(document: Any) -> list[Problem]:
    """F003. Fields that are missing or unknown are found here, and the walker judges each value where it stands."""
    said: list[str] = []

    def look(value: Any, schema: dict[str, Any], at: str) -> None:
        if isinstance(value, dict) and "properties" in schema:
            fields = schema["properties"]
            said.extend("%s is missing%s" % (_path(at, field), _takes(fields[field].get("enum", ())))
                        for field in schema["required"] if field not in value)
            for field, inside in value.items():
                if field in fields:
                    look(inside, fields[field], _path(at, field))
                else:
                    said.append("%s: there is no such field%s" % (_path(at, field), _near(field, fields)))
        if isinstance(value, list) and "items" in schema:
            for number, inside in enumerate(value):
                look(inside, schema["items"], _path(at, number))
        inner = ("properties", "required", "additionalProperties", "items")
        faults = [words for _, words in schema_errors(value, {k: v for k, v in schema.items() if k not in inner})]
        if not faults:
            return
        if "enum" in schema and not isinstance(value, (dict, list)):
            faults = ["is %r%s" % (value, _takes(schema["enum"], value))]
        elif "pattern" in schema and isinstance(value, str):
            faults = ["is %r, which is not allowed. %s" % (value, schema["description"])]
        elif schema.get("type") == "array" and not isinstance(value, list):
            faults = ["is %r, which is not a list%s" % (value, "" if "properties" in schema["items"] else
                                                        "; write [%s]" % (value,))]
        else:
            at += ":" if at else "the document:"
        said.extend("%s %s" % (at, words) for words in faults)

    look(document, load_schema(), "")
    return [("F003", words) for words in said]


def _in_document(document: Any, path: str) -> bool:
    node = document
    for part in path.split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        elif isinstance(node, list) and re.fullmatch(r"[0-9]{1,9}", part) and int(part) < len(node):
            node = node[int(part)]
        else:
            return False
    return True


def check_spec(document: dict[str, Any]) -> list[Problem]:
    """The faults of a version 2 document, as ``(check, message)``; an empty list means it is valid.

    ``F004`` to ``F017`` are checked once ``F003`` finds nothing. The document may come from any YAML or JSON reader:
    true and false are read as yes and no here too.
    """
    document = _typed(document, load_schema())
    problems = _schema_problems(document)
    if problems:
        return problems                             # what follows relies on the shapes the schema gives

    def add(check: str, words: str, *parts: Any) -> None:
        problems.append((check, words % parts))

    for number, output in enumerate(document["outputs"]):
        at = "outputs.%d (%s)" % (number, output["name"])
        _check_answer(add, at, output, output["form"])
        for k, full in enumerate(output.get("rebuilds", ())):
            _check_answer(add, "outputs.%d.rebuilds.%d" % (number, k), full, full["form"], rebuilt=True)
        if output["form"] == "equation" and document["needs_equation_interpretability"] != "yes":
            add("F016", "%s is an equation, but needs_equation_interpretability is no", at)
    names = [output["name"] for output in document["outputs"]]
    for name in dict.fromkeys(names):
        if names.count(name) > 1:
            add("F010", "%d outputs are named %r", names.count(name), name)

    others, choices, d_bin = document["inputs"]["others"], document["inputs"]["choices"], document["d_bin"]
    for number, entry in enumerate(others):
        at = "inputs.others.%d (%s)" % (number, entry["form"])
        _check_words(add, at, entry.get("over", ()))
        _check_values(add, at, entry, needed=False)
        _check_size(add, at, entry, without_over=1)
        _goes_with(add, "F012", at, entry, "given_as", entry["form"] == "shape", "a shape")
    if any(entry["form"] == "history" for entry in others) and "order_matters" not in document:
        add("F012", "an input is a history, and the document does not state order_matters; it takes yes, no")
    if d_bin == "d0" and not others and document["goal"] != "make_samples":
        add("F011", "the goal is %s, and the document names no input: d_bin is d0 and inputs.others is empty",
            document["goal"])
    if choices > MOST_INPUTS.get(d_bin, math.inf):
        add("F017", "inputs.choices is %d, but d_bin is %s", choices, d_bin)
    if (document["deterministic"] == "yes") != (document["noise"] == "none"):
        add("F013", "deterministic is %s, but noise is %s", document["deterministic"], document["noise"])
    for path in document.get("assumed", ()):
        if not _in_document(document, path):
            add("F015", "assumed names %r, which is not in the document", path)
    return problems


def _goes_with(add: Callable[..., None], check: str, at: str, entry: dict[str, Any], field: str, needed: bool,
               what: str, allowed: bool | None = None) -> None:
    """A field that is stated where it is needed, and nowhere that it would say nothing."""
    if needed and field not in entry:
        top = load_schema()["properties"]
        places = top["outputs"], top["inputs"]["properties"]["others"]
        about = next(p["items"]["properties"][field] for p in places if field in p["items"]["properties"])
        add(check, "%s does not state %s%s", at, field, _takes(about.get("enum", ())))
    elif field in entry and not (needed if allowed is None else allowed):
        add(check, "%s states %s, which goes with %s", at, field, what)


def _check_values(add: Callable[..., None], at: str, entry: dict[str, Any], needed: bool, allowed: bool = True) -> None:
    for field in ("values", "components"):
        _goes_with(add, "F005", at, entry, field, needed, "a single value, a curve or a field", allowed)
    _goes_with(add, "F005", at, entry, "labels", entry.get("values") == "label", "values: label")
    _goes_with(add, "F005", at, entry, "n_components", entry.get("components") in ("matrix", "several"),
               "components: matrix or several")
    entries = entry.get("n_components", 1)
    if entry.get("components") == "matrix" and math.isqrt(entries) ** 2 != entries:
        add("F005", "%s is a matrix with %d entries, and a matrix is square: a 3 by 3 one has 9", at, entries)


def _check_words(add: Callable[..., None], at: str, over: Sequence[str]) -> None:
    for word in dict.fromkeys(over):
        if over.count(word) > 1 and word not in ("variable", "list"):
            add("F004", "%s: over names %s %d times", at, word, over.count(word))


def _check_size(add: Callable[..., None], at: str, entry: dict[str, Any], without_over: int) -> None:
    given, wanted = len(entry.get("size", ())), len(entry["over"]) if "over" in entry else without_over
    if "size" in entry and given != wanted:
        add("F014", "%s: size has %d number(s), and %s", at, given,
            "over has %d word(s)" % wanted if "over" in entry else
            "without over it has one" if wanted else "there is no over for it to count")


def _check_answer(add: Callable[..., None], at: str, answer: dict[str, Any], form: str, rebuilt: bool = False) -> None:
    """One output, or one full answer that amplitudes rebuild."""
    over = answer.get("over", ())
    places, ordered = [w for w in over if w in PLACES], [w for w in over if w in ("time", "step")]
    if form == "field" and not places:
        add("F004", "%s is a field, and over names no place (%s)", at, ", ".join(PLACES))
    elif form == "curve" and not over:
        add("F004", "%s is a curve, and does not state over (%s)", at, ", ".join(LINES))
    elif form == "curve" and places:
        add("F004", "%s is a curve, but over names %s; values at places are a field", at, ", ".join(places))
    elif form == "amplitudes" and places:
        add("F004", "%s is amplitudes, but over names %s; the places belong under rebuilds", at, ", ".join(places))
    elif form in ("single", "equation", "shape") and over:
        add("F004", "%s states over (%s), which goes with a curve, a field or amplitudes", at, ", ".join(over))
    _check_words(add, at, over)

    valued = form in ("single", "curve", "field")
    _check_values(add, at, answer, needed=valued, allowed=valued or form == "amplitudes")
    if form not in ("curve", "field") or over:      # F004 has said that over is missing
        _check_size(add, at, answer, without_over=0)
    _goes_with(add, "F006", at, answer, "layout", form == "field" and not rebuilt, "a field", form == "field")
    if rebuilt:
        return                                      # the schema gives a rebuilt answer none of the fields below
    _goes_with(add, "F006", at, answer, "new_points", form == "field", "a field")
    _goes_with(add, "F006", at, answer, "at", False, "a field that names grid or mesh",
               form == "field" and bool({"grid", "mesh"} & set(over)))
    _goes_with(add, "F007", at, answer, "returns", bool(ordered), "an answer that has values", form != "shape")
    if answer.get("returns") in ("whole_history", "next_step") and not ordered and form != "shape":
        add("F007", "%s returns %s, and over names neither time nor step", at, answer["returns"])
    _goes_with(add, "F007", at, answer, "judged_on", answer.get("returns") in ("next_step", "rate"),
               "returns: next_step or rate")
    _goes_with(add, "F008", at, answer, "rebuilds", form == "amplitudes", "amplitudes")
    if answer.get("units", "1").strip().lower() in NOT_UNITS:
        add("F009", "%s: %r is not a unit; a value without units writes 1", at, answer["units"])


def check_file(path: Path | str) -> tuple[dict[str, Any] | None, int, list[Problem]]:
    """``(document as version 2, the version it was written in, its faults)``, or ``(None, 0, faults)``."""
    try:
        document, version = read_spec(path)
        return document, version, check_spec(document)
    except SpecError as exc:
        return None, 0, exc.problems


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m opencontractml.problem_spec",
                                     description="Read and check a problem spec: what a surrogate model must answer.")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="exit 0 when every spec is valid, 1 when one is not")
    check.add_argument("specs", nargs="+", metavar="FILE")
    commands.add_parser("upgrade", help="print a version 1 sheet as a version 2 document, in JSON").add_argument(
        "specs", nargs=1, metavar="FILE")
    commands.add_parser("checks", help="list what is checked")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")  # a file name the console cannot show is not a fault
    if args.command == "checks":
        for name, title in CHECKS:
            print("%s  %s" % (name, title))
        return 0
    bad = 0
    for path in args.specs:
        document, version, problems = check_file(path)
        for name, message in problems:
            print("%s: %s: %s" % (path, name, message), file=sys.stderr)
        bad += bool(problems)
        if document is None or problems:
            continue
        if args.command == "upgrade":
            print(json.dumps(document, indent=2))
        else:
            guessed = len(document.get("assumed", ()))
            print("%s: valid%s%s" % (path, "" if version == 2 else " (a version 1 sheet)",
                                     ", with %d path(s) in assumed" % guessed if guessed else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
