# Where the files in this repository came from

This repository's public history starts at a single snapshot. Its files are of
three kinds, and `PROVENANCE.yaml` records which kind each one is, why it is
here and its content digest:

- **authored** — written for this package: the packaging, the CI workflow, the
  bibliography, the provenance falsifier, the producer-fixture READMEs and two
  of the worked cells, `drag-lift` and `pipe-pressure-loss`;
- **extracted** — carried over from the maintainer's earlier work on these
  tools: the checker, the validation library, the gate engine, the
  specification and the other worked examples, byte for byte or edited for
  publication;
- **modified copies** — the producer fixture packages under
  `tests/fixtures/producer_packages/`: copies of packages that producers emit,
  each with the changes it made stated in its README.

`tests/test_provenance.py` holds the record to the tree in both directions: a
file with no record fails the build, and so does a record for a file that is
not here, or a digest that no longer matches the committed bytes. Two content
gates sit beside it: third-party text is cited, never reproduced (see
`docs/REFERENCES.md`), and a retired internal name for the Contract must not
come back.

## Known gaps in what is here

Stated plainly rather than left to be discovered.

1. **All worked cells but one describe software that is not in this
   repository.** The exception is `pipe-pressure-loss`: its comparison script
   ships, and its walkthrough runs end to end. For the other eight,
   `data/data-contract.md` specifies the dataset a trainer expects, and four of
   them have a walkthrough of a training step and a packaged executable; none
   of that software ships here, and each of the four says so at the top. They
   remain useful as worked data contracts with synthetic datasets, but do not
   read them as runnable end to end. In the same way, the version 1 sheet in
   `examples/problem-spec/` speaks of a surrogate-family selector that is not
   included. The fix is to re-point the training step at
   `examples/reference-package/`, to end each walkthrough at the data contract
   and hand off to the gate engine, or to ship a minimal open reference
   trainer.

2. **`safeload.py` ships without its test suite.** Its original tests depend on
   a training package and on `torch`, so they could not travel. Its sibling
   `safe_artifact.py` *is* tested here.

3. **Two independent safe-load implementations.** `safe_artifact.py` restricts
   `pickle` unpickling; `safeload.py` loads tensor checkpoints. They share
   `sha256_file` and two exception types and nothing else — they are siblings,
   not duplicates. The shared core is worth factoring; it was not factored here
   because refactoring security-critical code while publishing it is how subtle
   bugs get introduced.

4. **The worked datasets are synthetic, and that claim is checkable** — each
   cell ships the generator that produced its `sample-dataset.csv`, and
   running it reproduces the file up to line endings (the plate cell's with
   `--rows 500`). Not every data contract says "synthetic" in prose. The generator is stronger evidence
   than prose, but the contracts would read better with an explicit provenance
   line.

5. **The corpus gate engine's checks have no tests here.** `corpus_gate.py`
   and `gate.py` read a physics rules file, and no example rules file ships
   yet (`examples/corpus-consumer/` documents the engine and records the runs
   it was developed on). The engine imports cleanly, its bundle loading is covered by
   `tests/test_safe_artifact.py`, and its reading of the V3 declarations by
   `tests/test_gate.py`; tests of the checks themselves can follow a
   rules-file schema and a synthetic example pack.

## Citations

Every `[Key]` citation in the tree resolves to a row of `docs/REFERENCES.md`,
and every entry there carries a DOI, ISBN or stable URL. Two standing gates in
`tests/test_link_integrity.py` keep it that way:

- `test_no_retired_citation_anchor_survives_anywhere` reads **the whole tracked
  set**, not one file type, for anchors of a retired citation scheme that
  resolved to nothing a reader could open;
- `test_every_citation_key_resolves_to_the_bibliography` requires every `[Key]`
  in the tree to have a table row in `docs/REFERENCES.md`. Keys are parsed from
  the table rows, not from bracketed tokens anywhere in the file, because the
  prose above the table cites invented keys to explain the scheme.

## Changes made while publishing

| File | Change |
|---|---|
| `manifest.py` | The schema is package data resolved with `importlib.resources`, so it travels inside the wheel and there is no frozen-bundle special case. |
| `safeload.py` | Self-references point at `opencontractml.safeload`. Its safetensors metadata key and format name are `__opencontractml__` and `opencontractml-safetensors-1`, and migrating an artifact off pickle uses this module's own `load_checkpoint` and `save_checkpoint`. |
| `examples/falsifier-benchmark/` | Citation anchors replaced by the bracket keys of the works they stood for. What was one script is now one module and one results table per problem, with a shared part and a small runner; its README says what each file is. `falsifier_results.txt` is the page the one-file script printed, kept as the record of that run. Five of its sentences are corrected, and the words about one study it compares with have changed. Dated notes at its top keep the old words of the five, say how the verdicts speak of that study and map its labels to the ones used now. |
| `.gitattributes` | Authored here. Without `eol=lf`, a clone on a machine with `core.autocrlf=true` rewrites `examples/reference-package/predict.py` from 5141 to 5265 bytes and all four `M013` pins fail. |
| `tests/test_verify.py` | Schema parity resolves through `importlib.resources`, so it measures the installed package rather than the source tree. |
