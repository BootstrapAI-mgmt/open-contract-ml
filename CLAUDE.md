# Notes for coding agents

For an AI coding agent, or anyone, about to change this repository. `README.md`
says what the package is, and `CONTRIBUTING.md` covers setup, the checks and
amending the specification; this file says what the tests hold a change to, and
what not to do.

## What is here

The Contract (`docs/spec/CONTRACT-v1.md`) and its checker
(`src/opencontractml/verify.py`, standard library only); the package-v1
validators (`manifest.py`, `model_card.py`); a scalar gate engine (`gate.py`,
`corpus_gate.py`, `train_b1.py`); two safe loaders (`safe_artifact.py`,
`safeload.py`); the checker of the problem spec, a form for what a surrogate
model must answer (`problem_spec.py`; its sheet, blank form and filled specs are
in `examples/problem-spec/`); a conformant reference package
(`examples/reference-package/`) and a conformant field package with the builder
that writes it (`examples/reference-field-package/`,
`examples/build_reference_field_package.py`); and copies of producer packages
the checker must keep accepting (`tests/fixtures/producer_packages/`).

## Commands

```console
python -m pip install -e ".[dev]"     # Python 3.11+: pytest, build and the [gate] extra
python -m pytest -q -rs               # the suite; -rs prints each skip and its reason
python -m opencontractml.verify check examples/reference-package tests/fixtures/producer_packages/*/
python -m opencontractml.verify check --smoke examples/reference-package   # also runs the entrypoint
python -m opencontractml.verify check --smoke examples/reference-field-package
python examples/build_reference_field_package.py --check   # the field package rebuilds byte for byte
python -m opencontractml.verify rules
python -m opencontractml.manifest examples/brake_disc_tmf_v1
python -m opencontractml.problem_spec check examples/problem-spec/*-template.yaml examples/problem-spec/v2-examples/*.yaml
python -m build
```

Two tests fail on a fresh install, for reasons `.github/workflows/ci.yml` gives;
CI deselects them and fails if either starts passing. Any other failure is
yours to explain.

## What the tests hold a change to

- **Provenance.** Every file that `git ls-files --cached --others
  --exclude-standard` lists has a record in `PROVENANCE.yaml` with the sha256
  of its bytes (`tests/test_provenance.py`). For a tracked file the test hashes
  the copy in the index, so an edit is invisible to it until it is staged:
  stage the file, then re-pin it. A new file needs its record before the next
  test run, not only before the commit.
- **Negative tests.** Every `ERROR` rule of the checker has a mutation in
  `tests/test_verify.py` that makes it fire.
- **One rule table.** A rule added to `verify.RULES` is also added to the
  required rule list of `schemas/contract-v1/conformance-record.schema.json`,
  and the vocabulary is regenerated (`tests/test_conformance_record.py`,
  `tests/test_verify.py`).
- **The schema walker.** `verify` applies `schemas/contract-v1/manifest.schema.json`
  with its own walker; a keyword the schema gains must be one the walker applies
  (`tests/test_contract_schema.py` compares it with the `jsonschema` package).
- **The cell vocabulary.** `schemas/contract-v1/taxonomy-cells.json` is the pinned
  copy of the cell vocabulary a manifest's `taxonomy_cell` is checked against, ids
  and counts only. It is replaced whole from a newer version of the vocabulary,
  never edited by hand; `tests/test_taxonomy_cells.py` holds it to its own grammar
  and counts, and `tests/test_contract_schema.py` holds the manifest schemas'
  pattern to that grammar.
- **One problem spec in four parts.** The sheet, the schema, the checker and the
  blank form have the same fields and values, explain them in the same words and
  count the same limits: a change to one is a change to all four. Every check has
  a planted defect that it alone refuses, and a version 1 sheet keeps its sixteen
  answers (`tests/test_problem_spec.py`).
- **Producer findings.** A producer fixture the checker rejects is recorded in
  `tests/fixtures/producer_packages/known-findings.json`, not edited; each copy
  must produce exactly the findings recorded for it.
- **Pinned artifacts.** The files of `examples/reference-package/`,
  `examples/reference-field-package/` and `tests/fixtures/producer_packages/`
  are pinned by sha256 and byte count in their manifests (rule `M013`), and
  `.gitattributes` keeps them LF. An edit there is re-pinned in the manifest,
  in `PROVENANCE.yaml` and, for a producer fixture, in its README. The field
  package's four generated files come from its builder: edit the builder or
  the entrypoint and run it, never the generated files
  (`tests/test_reference_field_package.py` runs its `--check`).
- **The worked cells.** Every generator in `examples/worked-cells/` writes its
  committed dataset again, and the columns of contract, template and dataset
  agree. `drag-lift` and `pipe-pressure-loss` are held to more: the formulas they
  print, their tables and every sentence with a number are compared with the code
  and with `results.txt` (`tests/test_worked_cells.py`). When a result changes, run
  `compare_families.py --write`, then change the words.
- **References.** No relative markdown link may leave the tracked tree, every
  `[AuthorYear]` citation needs a row in `docs/REFERENCES.md`, and third-party
  text is cited rather than copied (`tests/test_link_integrity.py`,
  `tests/test_provenance.py`). The provenance test also rejects a retired name
  for the Contract.
- **Pickle.** No file but `safe_artifact.py` and its test calls `pickle.load`,
  `pickle.loads`, `joblib.load` or `dill.load`, or passes `allow_pickle=True`
  (an AST test in `tests/test_safe_artifact.py`).
- **One section list.** The package-v1 card validator and the checker share
  `verify.CARD_SECTIONS`, the eleven sections of a model card.

## Never

- Loosen a rule, a threshold or a test to make a package pass. A gate that
  cannot fail is the defect this repository exists to catch.
- Re-pin a digest to cover a change you did not mean to make.
- Add a flag, environment variable or any other switch that lets the safe
  loaders read an untrusted pickle. The only escape hatch is a caller naming a
  file's exact sha256.
- Give `opencontractml.verify` a dependency outside the standard library.
- Commit build output, virtual environments, datasets, model weights or caches.
- Tag a release, publish to PyPI, or add a publishing step to CI; releases are
  the maintainer's.
- Rewrite or force-push `main`.
- Put personal data, credentials, hostnames or paths from your own machine into
  the tree, a commit message or a pull request.

## Before a pull request

Run the suite and the checker, build the package, run `git diff --check`, add a
line under `[Unreleased]` in `CHANGELOG.md` for anything a user would notice,
and say in the pull request what changes for someone who uses the package.
