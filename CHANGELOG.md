# Changelog

Notable changes to `open-contract-ml`, newest first, in the Keep a Changelog
format. The package version and the version of the Contract a release
implements are separate numbers: `opencontractml.__version__` is the first,
`opencontractml.verify.CONTRACT_VERSION` the second.

## [Unreleased]

### Added

- Problem spec version 2, a form that says what a surrogate model must answer when
  that is a field, a curve or a set of proposed inputs as well as one number. The
  sheet, a blank form and six filled specs are in `examples/problem-spec/`.
  `python -m opencontractml.problem_spec check FILE` checks a spec.
  `python -m opencontractml.problem_spec upgrade FILE` writes a version 1 sheet as
  a version 2 document, its sixteen answers unchanged.
- `falsifier_benchmark.py --changed-from <git revision>` limits a run to the
  problems a change touches. A new CI job uses it to run those problems at their
  smallest settings on every pull request.
- The falsifier benchmark measures two more things on the functions it already has,
  each in tables and on a page of its own. The six earlier tables and their page do
  not change.
  - Error bands (`results/bands.txt`): of the 90 % band that a family gives of itself,
    the share of new observations it holds, its width and its interval score, for
    least squares, the Gaussian process and a quantile forest (`S6Q`). Eighteen settings
    with ten training draws each, among them noise that grows ninefold along an input.
  - Directions (`results/monotone.txt`): how far a prediction travels against the
    direction of a function that only rises, or only falls, with each input, for the nine
    families, the quantile forest and boosted trees held to the direction (`S6m`).
    Nine settings with three training draws each.

### Changed

- The scalar-surrogate examples (`examples/falsifier-benchmark/` and
  `examples/problem-spec/`) name the ten surrogate families `S1`–`S10` instead
  of `B1`–`B10`, so a family id no longer reads like the architecture bucket of
  a `taxonomy_cell` id. The falsifier's captured output keeps the labels its run
  printed, with a note that maps them.
- Two of the nine worked cells (`examples/worked-cells/`) have simpler subjects now:
  `drag-lift` is a small glider with exchangeable parts, and `pipe-pressure-loss`,
  in place of an older cell, compares four surrogate families on one table of pipes
  with a script you can run. What referred to the older cell changes with it: the
  falsifier's verdicts V10 to V12 speak of "the study", with no result changed, and the
  version 1 sheet of the problem spec has two examples in its table instead of three,
  the second in more general words.
- The falsifier benchmark (`examples/falsifier-benchmark/`) is split into one
  module and one results table per problem, with a shared part and a small
  runner, so that a problem can be added without changing the others. Seeds,
  families and numbers are unchanged: on one machine, with two threads each, the
  old script and the new code print the same page, but for the times, two new lines
  at its head that say where the tables are, one word of its legend, the sentences
  under "Fixed" and the words about the study in V10 to V12. The tables
  (`results/<problem>.json`) hold every number at full precision, and
  `results/page.txt` is written from them. A full run now writes `results/`;
  `falsifier_results.txt` stays as the record of the run it came from. `--short`
  takes the place of `--smoke`, which still works, and holds what it gets to the
  tables, within the limits its README gives for each family.

### Fixed

- Five sentences in the falsifier benchmark's verdicts said more than its numbers.
  They are corrected in the code, which works out the numbers in the new words, and
  on the earlier page, where a dated note keeps the old words. No number changed.
  The families are named as the code names them; the earlier page has a `B` for `S`.
  - V3: a central-difference gradient is mostly zero or a spike on the boosted trees
    (`S6b`), not on every partition family. The forest (`S6a`) has many small steps
    instead, and the nearest-neighbor average (`S8`) has slopes between its jumps.
  - V5: along an axis outside the data `S8` is nearly constant, not exactly. It moves
    by 0.0285 of the range on average, and only the tree models do not move.
  - V5: the curvatures of the neural network (`S7`) and the Gaussian process (`S3`)
    fall 1.8 to 1.9 times, not about threefold.
  - V7: `S6b` and `S7` are within 0.03 of each other on one of the two noisy problems
    and not on the other, so the result supports that rule once and contradicts it once.
  - V8: on a full grid no family diverges, but errors can grow: on 14x14 points that
    of `S7` on `step` 3.0 times and that of `S3` on `sin-exp` 30 times.
- The ISBN of `Stephens2001` in `docs/REFERENCES.md` had a wrong check digit.

## [0.3.1] - 2026-10-25

Implements contract 1.2 (no schema, vocabulary, or checker rule changes from
0.3.0).

### Added

- Primary-edition alignment summaries and clause mappings in
  `docs/standards/crosswalk-7009B-RP0513.md` and `docs/STANDARDS-ALIGNMENT.md`
  for `DNV-RP-0671` (September 2023, *Assurance of AI-enabled systems*:
  `CESM` boundaries, modular *Assurance contracts* in `§4.4.2` / Appendix E,
  and post-deployment drift monitoring in `§4.6.2.4` / Appendix G.3.1),
  `Bureau Veritas NI 692 R00` (October 2025, *Guidelines for Machine Learning
  Systems*: `Section 1` failure modes and `Section 2, Tables 1`–`18`
  assessment dossier), and `MIL-STD-3022 w/ Change 1` (2012-04-05: `§5.2
  Table I`, `§5.4` automated VV&A archiving, and `DI-MSSM-81750`–`81753`).

### Fixed

- Corrected clause, table, and edition citations in
  `docs/standards/crosswalk-7009B-RP0513.md` against the primary published
  PDFs of `NASA-STD-7009B` (2024-03-05), `NASA-HDBK-7009B` (2026-02-03), and
  `DNV-RP-0513` (June 2021): `NASA-STD-7009B` Section 4 (`§4.1`–`§4.3` across
  the 43 `[M&S xx]` requirements, including `[M&S 46]` units and vector
  coordinate frames), Appendix D (`5×5` criticality matrix), and Appendix E
  (`Tables 5`–`20`, splitting credibility assessment into 5 Capability factors
  in `§E.3 [M&S 48]` and 6 Results factors in `§E.4 [M&S 31]` on a `0`–`4`
  ordinal scale, replacing 7009A's 8-factor `1`–`4` Appendix B table);
  `NASA-HDBK-7009B` `§4.5.1`–`§4.5.3`; and `DNV-RP-0513` (*Assurance of
  simulation models*, Sections `1`–`4`, `CL0`–`CL4` in `§2.6.4`, `ML0`–`ML4` in
  `§2.6.5`, and the component `Design contract` in `§4.4 Table 4-3`), plus an
  explicit verification-boundary note on the paywalled ASME standards in §6.

## [0.3.0] - 2026-10-23

The first release to implement contract 1.2; 0.2.0 implements contract 1.1,
and 0.1.0 and 0.1.1 implement contract 1.0.

### Added

- Contract 1.2, an amendment the maintainer ratified on 2026-10-23
  (`docs/spec/CONTRACT-v1.md`, sections 3 and 13): a manifest may name the
  taxonomy cell its model serves, `taxonomy_cell`, a cell id of the
  maintainer's analysis taxonomy, and `open-contract-ml check` rejects an
  id that is not a cell the checker's pinned copy of the cell vocabulary
  lists as live -- one outside the vocabulary's grammar, one it does not
  list, or one it has retired (new rule `M022`). Beside it, an optional
  `taxonomy_registry` pins the vocabulary version the id was read from:
  `registry`, `version`, `sha256`, `document_sha256`, `bytes` and
  `cells`, with any other keys allowed and not checked. A pin without a
  cell, a malformed pin and a pin naming another vocabulary are errors
  (new rule `M023`); a pin to another version of the vocabulary is a
  warning, never an error, because the vocabulary's ids are stable (new
  rule `M024`). A model that serves no declared cell omits the key, and a
  cell needs no pin. A checker that cannot read its copy of the
  vocabulary reports an error, never a skip (new rule `E004`). The keys
  are checked wherever a package of any version declares them, and a
  package that declares neither gets the findings it had before.
  `opencontractml.verify.CONTRACT_VERSION` is now `"1.2"`.
- The pinned copy of the cell vocabulary ships with the checker as
  `schemas/contract-v1/taxonomy-cells.json`: the vocabulary's name and
  version, the sha256 of its file's bytes and of its parsed document, its
  size in bytes and its number of cells (178), the grammar of a cell id,
  the live ids, sorted, and the retired ids (none) -- ids and counts only.
  `opencontractml.verify.load_taxonomy_cells()` reads it. The contract-v1
  manifest schema states both keys, and the package-v1 manifest schema
  states `taxonomy_cell` in the same definition.
- `docs/standards/crosswalk-7009B-RP0513.md`, a clause-by-clause crosswalk
  mapping the 50 rules (`E001`–`E004`, `M001`–`M024`, `C001`–`C006`,
  `V001`–`V013`, `S001`–`S003`), the `manifest.yaml` fields, the
  `model_card.md` sections, and the fifteen `validation_report.json` ladder
  keys (`A1`–`A5`, `B1`–`B6`, `C1`–`C4`) to NASA-STD-7009B / NASA-HDBK-7009B,
  DNV-RP-0513 / DNV-RP-0510, ASME V&V 40-2018, and ASME V&V 20-2009 (R2021),
  stating what the checker verifies mechanically and what remains a human
  engineering judgement.

## [0.2.0] - 2026-10-07

The first release to implement contract 1.1; 0.1.0 and 0.1.1 implement
contract 1.0.

### Added

- Contract 1.1, an amendment the maintainer accepted, merged into `main` on
  2026-10-01 (`docs/spec/CONTRACT-v1.md`, sections 5.3 and 11): a check that
  reports `PASS` or `FAIL` states its comparison as `comparators`, entries
  of the form `{metric, op, bar}` naming a number in its `metrics`, an
  operator and a number in its `thresholds`, and its status must follow from
  them (new rules `V012` and `V013`). Every `PASS` and `FAIL` check of a
  package declaring `spec_version` 1.1 needs at least one; a 1.0 package's
  comparators are checked where it declares them, and a 1.0 package without
  any keeps conforming. From 1.1 `bitwise` reproducibility means a tolerance
  of 0 (`V011`), and `B4`'s comparators compare `relative_imbalance` with
  `<=` or `<` (`V009`). `opencontractml.verify.CONTRACT_VERSION` is now
  `"1.1"`.
- Contract 1.1 was amended a second time before a release carried it. The
  amendments below, which the maintainer ratified on 2026-10-07, add to what
  the first amendment made 1.1, so a package written to that first 1.1 is
  now warned for having no licence block (`M021`), needs a field block on
  each `type: field` output (`M019`), and under `check --smoke` must answer
  with `status` and the request's `run_id` (`S001`). The released 0.1.1
  implements contract 1.0, which none of this binds.
- `open-contract-ml check --smoke` also runs a package's entrypoint the way
  a consumer dispatches it under `stdio_json`: once per `examples[]` entry,
  within `invocation.timeout_s`, in the package directory. Each answer must
  carry every declared output and every uncertainty field the manifest's
  `per_output` blocks name (new rule `S001`). It runs only an entrypoint the
  static check verified. When it cannot run -- no examples, an unverified
  entrypoint, a host that cannot launch it, a module the entrypoint imports
  that is missing from the checking environment -- it says why as a warning
  (new rule `S002`) and never counts that as a pass. Without `--smoke` the
  check executes nothing, as before. `check_package` takes the same switch as
  `smoke=True`.
- `open-contract-ml check --json` writes a conformance record: the checker's
  version, the contract version it implements and the one the package
  declares, when the check ran (UTC), whether `--smoke` ran, the sha256 and
  size of the manifest, card and report it read, and, for every rule, whether
  it was `evaluated`, `fired` (with how many findings) or `not_evaluated`
  (with the reason), beside the verdict and the findings it wrote before. Its
  JSON Schema ships as `schemas/contract-v1/conformance-record.schema.json`;
  `opencontractml.verify.conformance_record()` returns the same record.
- A point predictor, as an amendment the maintainer ratified on 2026-10-07
  (`docs/spec/CONTRACT-v1.md`, section 3): `uncertainty.form:
  none` declares that a model reports no uncertainty. Such a package declares
  `per_output: {}` and no `calibration` block, and its card's uncertainty
  section says the model reports no uncertainty where another card names a
  method and a number (`M007`, `C005`). The value is defined from contract 1.1;
  a 1.0 package that declares it is rejected (`M007`). A consumer may refuse
  such a package by its own policy, and the package-v1 manifest schema does
  not define the value.
- A field output's declaration, as an amendment the maintainer ratified on
  2026-10-07 (section 3): a `type: field` output states `field: {kind,
  units, support, media_type}` -- `scalar` or `vector`, the field's units,
  `node` or `cell`, and the payload's format as a bare `type/subtype` token --
  and, where its node layout is fixed, `shape` and `coordinate_ref` (new rule
  `M019`). It is required from contract 1.1; a 1.0 package's field output
  without a block keeps conforming. The block is defined once, identically in
  the contract-v1 manifest schema's outputs and in the package-v1 schema's
  `$defs.output_field`, and a test holds the two equal. The schema accepts a
  block of `shape`, `coordinate_ref` and `units` alone; `M019` names the keys
  such a block lacks.
- A licence block, as an amendment the maintainer ratified on 2026-10-07
  (section 3): `licence` names the licence of the model, of
  its weights and of its training data, each as an SPDX license expression
  with the licence's text or a URL to it, or as `NOASSERTION` with a note. A
  malformed block is an error (new rule `M020`); a package declaring 1.1 or
  later that declares none is warned (new rule `M021`), never failed.
  `opencontractml.verify.spdx_expression_problem()` reads an expression's
  grammar with the standard library; it does not carry the SPDX licence
  list. Which licences a package should carry is left to its publisher. The
  reference package declares its own: Apache-2.0 for the model and the
  weights, which are files of this repository, and `NOASSERTION` for a
  training corpus that is not distributed.
- An optional signature, as an amendment the maintainer ratified on
  2026-10-07 (section 6): `provenance.signature: {format: oms, path}`
  records a detached signature beside the package, in the shape
  `docs/spec/PROVENANCE-SIGNING.md` designed. Rule `M017`, reserved until
  now, warns about a malformed declaration -- an unknown format, a missing
  path, a sidecar that is absent, outside the package or pinned as an
  artifact -- and about nothing else. The checker verifies no signature, and
  an unsigned package is not warned; enforcing signatures stays a v2
  concern.
- The versioning and deprecation policy, as an amendment the maintainer
  ratified on 2026-10-07 (section 7): what a MINOR version newly
  requires binds only a package that declares it, and a key a later MINOR
  defines is held to its definition wherever a package declares it; a MINOR
  may deprecate a key or a value, which a checker then warns about, and only
  a MAJOR removes one, not before two releases have carried the
  deprecation. Section 7 also maps each release to the contract version it
  implements: 0.1.0 and 0.1.1 implement 1.0, and 0.2.0 implements 1.1.
  `CONTRIBUTING.md` says how a change is recorded here.
- The normative `stdio_json` frame, as an amendment the maintainer
  ratified on 2026-10-07 (section 12): the request `{run_id, mode,
  inputs}` on stdin, then end of file; one `ok` or `error` frame per row on
  stdout, in order; exit 0 for every answer, a refusal included, so that a
  non-zero exit, a timeout or stdout without frames is a crash and not a
  result; a new, empty working directory for every request, never the
  package directory; and the artifact reference a field travels in,
  `{kind: artifact, path, media_type, sha256, bytes, field: {name, units,
  range, n_nodes}}`, whose file is inside the working directory and exactly
  its declared size and digest. `check --smoke` holds an entrypoint to it:
  the frame under `S001`, and every reference, verified against the file the
  entrypoint wrote, under the new rule `S003`.
  `opencontractml.verify.stdio_request()`, `read_frames()`,
  `frame_problems()` and `reference_problems()` are the same checks, callable
  on their own.
- `examples/reference-field-package/`, another worked package, this one with
  a field output: a `type: field` output with its field block, answered by
  an artifact reference to a VTK XML PolyData file the entrypoint writes,
  its band by two more references, and a peak value in the frame, with a
  licence block and a validation report of fourteen measured checks. Its
  entrypoint needs only the standard library.
  `examples/build_reference_field_package.py` writes the package from a
  seeded synthetic corpus, and its `--check` mode rebuilds every generated
  file and compares it byte for byte. The CI `package` job checks it, with
  and without `--smoke`, from outside the checkout.

### Changed

- `check --smoke` sends each example as `{run_id, mode, inputs}`, runs every
  request in a fresh working directory rather than in the package directory,
  and, for a package that declares `invocation.batch_supported: true`, also
  sends the examples as one batch, which owes one frame per row. From
  contract 1.1 a frame must carry `status` and the request's `run_id`, and
  stdout must carry frames alone; a 1.0 package's answer without them is read
  as before. An output or uncertainty key answered as `null` counts as
  missing.
- The reference package's entrypoint answers in the frame: `{run_id, status:
  ok, outputs}`, a frame per row in batch mode, and an in-band error frame
  with exit 0 for a request it will not take, where it used to exit 1 with
  `{"error": ...}`. Its outputs are bitwise those of the earlier entrypoint on
  90 inputs across its ranges. The manifest re-pins the entrypoint and
  declares `batch_supported: true`, and the report's `C2_serve_parity`,
  `C3_provenance_integrity` and `C4_deployment_readiness` were re-measured
  against it: serve parity and the hashes are unchanged, and the single-call
  runtime is now the median of five calls on the machine that measured it.
- `B4_conservation` may report `NOT_RUN` with `applicable: true`, as an
  amendment the maintainer ratified on 2026-10-07 (sections 5.3 and 5.4):
  a conservation check that applies and was not run carries no measurement and
  blocks `overall`, as every `NOT_RUN` does. `V009` used to demand a
  measurement from it, so the only report that conformed called the check
  `NOT_APPLICABLE`, which is false. This applies to every package. The two
  recorded `M018` findings on `uncertainty.form` in
  `tests/fixtures/producer_packages/known-findings.json` now list `none` among
  the schema's forms; the findings are otherwise unchanged.

- The validation report must declare the `spec_version` its manifest declares
  (`V002`), as the model card already must (`C002`).
- The reference package (`examples/reference-package/`) declares contract 1.1
  and states the comparators of its eleven measured checks; its model, its
  artifacts and every number in it are unchanged. The model-card template
  declares `spec_version` 1.1.
- `open-contract-ml check` names the contract version a package declares
  when it is not the checker's own: a 1.0 package now reads
  `OK <package>  (contract 1.1, package declares 1.0, 0 warning(s))`.
- `open-contract-ml check --json` with several packages writes an array of
  records, one per package in the order given. Before, each package's report
  overwrote the previous one, so only the last package's survived.
- `open-contract-ml check` holds every manifest to the contract-v1 manifest
  schema this package ships, `schemas/contract-v1/manifest.schema.json`, which
  it did not read before. A manifest the schema rejects is no longer
  conformant (new rule `M018`): a missing required key such as `lineage`, an
  `id` that breaks the id pattern, an `invocation.timeout_s` of zero, or an
  `uncertainty.form`, input `file_kind` or `modality` outside its enumeration.
  The checker applies the schema with its own standard-library walker, so it
  still needs nothing beyond the standard library; a schema it cannot apply in
  full is an error (new rule `E003`), never a skip. Three of the producer
  fixture copies fail `M018` and are kept as they are, with their findings
  recorded in `tests/fixtures/producer_packages/known-findings.json`, which
  the suite and the CI `package` job hold each copy to exactly.
- Every file a manifest names must be inside the package directory: an
  artifact path, the `model_card` and the `validation.report` that is
  absolute, or that resolves outside the package through `..` or a symbolic
  link, is a finding (`M012`, `M009`, `M010`), and the checker neither hashes
  nor reads it. An artifact's `bytes` must be a non-negative integer (`M012`);
  before, any other value silently skipped the byte-count comparison.
- A `float` input or output must state its `units` (`M004`, `M005`); a
  dimensionless quantity says so, for example `units: dimensionless`. An
  input's `range` must run from a smaller to a larger bound (`M004`): a
  reversed or zero-width range was accepted before.
- The falsifier benchmark (`examples/falsifier-benchmark/`) names its d=5
  verdict values for the quantities they hold and prints the `[V12]` verdict
  classes as explains, other way and neither; no number it computes changed.
  Its captured output stays the original run's, with a dated note at the top
  that maps the labels it still carries.
- The falsifier benchmark states the tolerance unit of its IC-1 check, one
  standard deviation of the chosen configuration's five CV-fold NRMSEs, as
  its own, both above that check's table and in its how-to-read block. Its
  captured output carries the same two lines, edited by hand rather than
  re-run, so every number in it is still the original run's.
- Examples and docs: the problem-spec contract defines the rule ids of its
  `reads` column where they first appear, and the other files that use them
  point there; the corpus-consumer walkthrough reproduces the mesh-only
  corpus failure with an empty rules file; the corpus-consumer README no
  longer qualifies field targets with labels it never defines.
- Wording in the package: the checker's module docstring, a docstring and a
  comment of the manifest validator, and the model-card template describe
  the applications that use a package without naming one.

## [0.1.1]

### Added

- `CHANGELOG.md`, which the source distribution carries; `CONTRIBUTING.md`
  (setting up, running the checks, amending the Contract); `SECURITY.md`
  (reporting a vulnerability, and the safe-loading policy); and `CLAUDE.md`,
  working notes for coding agents.
- `FG11` resolves to `B6_integrated_quantities` in
  `opencontractml.verify.LEGACY_ALIASES` and in the vocabulary that
  `open-contract-ml vocabulary` emits. It is the cloud ladder's
  integrated-quantities check, which that ladder used to call `FG7`. A new
  map, `RETIRED_ALIASES` (vocabulary key `legacy_aliases_retired`), records
  the rename, and `legacy_key("cloud", "FG7")` still returns
  `B6_integrated_quantities`, so a report written before it stays readable.

### Changed

- `opencontractml.safeload` keeps a checkpoint's non-tensor payload (`kind`,
  `config`, `norm`, `extra`) in the safetensors metadata under the key
  `__opencontractml__`, with the format name `opencontractml-safetensors-1`, and
  reads only that key. A checkpoint written by 0.1.0's `save_checkpoint` used a
  different key, which this release does not read: `load_checkpoint` returns
  that file's tensors under `state_dict` and none of its saved payload, without
  an error. To migrate such a file, read its metadata with
  `safetensors.safe_open(path, framework="pt").metadata()` (the payload is the
  one entry whose value is a JSON object with `format`, `state_key` and
  `payload` fields) and write the rebuilt checkpoint back with
  `save_checkpoint`. No compatibility alias is provided.
- The package-v1 manifest schema's descriptions say what each field means
  rather than how one particular application displays it, and the
  `model_card` description names the eleven sections the card validators
  require; it said nine. The rewording changed no key, type or constraint.
- `opencontractml.gate`: two V3 declarations are renamed to say what they hold.
  `validation_anchor` is the independent evidence the model is to be validated
  against beyond its training corpus, such as physical test data; the reference
  package's `C4_deployment_readiness` check declares it under the same name.
  `validation_anchor_status` says whether that evidence is available yet.
  `inference_target` is unchanged. Only these three names are read, and the
  model card's `V3` block carries them: a rules file written for 0.1.0 names the
  anchor and its status differently and fails V3 until it uses these names.
- `open-contract-ml check`: the `V011` message says the two validation
  ladders' reproducibility tolerances are four orders of magnitude apart, as
  the specification does (1e-6 against 2e-2); it said three.
- `opencontractml.model_card` requires the same eleven H2 sections as
  `open-contract-ml check` (rule `C003`): it reads them from
  `opencontractml.verify.CARD_SECTIONS`. 0.1.0 required nine, so a card that
  passed `load_model_card`, `opencontractml.manifest.load_model` or
  `python -m opencontractml.manifest` now also needs
  `## Training configuration` after `## Architecture` and `## Provenance`
  after `## Known failure modes`. The package's model-card template carries
  both sections.
- `open-contract-ml check`: rules `V010` (the A3 UQ-calibration check) and
  `V011` (the A5 reproducibility check) grade only a check that ran. A check
  reported as `NOT_RUN` is skipped by both, as `NOT_APPLICABLE` already was;
  in 0.1.0 both rejected it for lacking measurements that a check which did
  not run cannot have. `NOT_RUN` still blocks: the recomputed `overall` is
  `FAIL`, and `V008` rejects a report that declares otherwise.
- The package-v1 manifest schema accepts letters of either case after the
  first character of an input name: `inputs[].name` matches
  `^[a-z][A-Za-z0-9_]*$`, where 0.1.0 required `^[a-z][a-z0-9_]*$`. A unit
  suffix can keep its case (`peak_temp_K` for kelvin, rather than
  `peak_temp_k`, which reads as kilo). Every name 0.1.0 accepted is still
  accepted.
- `opencontractml.cc_common` names its tuple of the five corpus target
  columns (`T_max_K`, `T_min_K`, `T_mean_K`, `pass_fail_status`,
  `margin_K`) `CORPUS_TARGETS`. 0.1.0 exported the same tuple under a
  different name, which this release does not provide.
- The brake-disc worked example's model card (`examples/brake_disc_tmf_v1/`)
  marks its training-data source, its sampling bias and its cited validation
  report as illustrative; no such dataset or report exists.
- Worked cells and docs: comments that pointed at rules or notes outside this
  repository now name what they meant, and `docs/STANDARDS-ALIGNMENT.md`
  describes the Contract's licence in the present tense. Every generator
  still writes byte-identical data.
- Tests: names that still counted nine card sections, and comments that
  described an application outside this repository, are reworded. No test's
  behaviour changed.

### Removed

- The `gap` subcommand: `open-contract-ml gap`, also run as
  `python -m opencontractml.verify gap`. It compared the Contract's
  requirements with other producers' source checkouts at machine-specific
  default paths, which an installed package does not have. `check`, `rules`
  and `vocabulary` remain.

## [0.1.0] - 2026-09-17

The first release. Its files have since been withdrawn from the Python Package
Index.
