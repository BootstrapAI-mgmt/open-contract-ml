# Problem-spec contract, version 2 — what a surrogate model must answer

A problem spec says what a surrogate model has to do, written down before
anyone builds one. A surrogate model is a fast stand-in for a slow simulation
or a test. Version 1 of the form is sixteen answers about one number predicted
from a few numbers. Version 2 keeps those sixteen answers and adds what
version 1 took for granted: what the model is for, what comes out and what
goes in. A temperature map, a load history or a set of new designs can now be
written down as easily as a peak stress.

**The form never asks for a method.** No field takes a kind of model as its
answer. If a question here seems to need one, the question is wrong and is
worth reporting.

- This sheet explains every field and every value.
- [`problem-spec-v2-template.yaml`](problem-spec-v2-template.yaml) is a blank
  form, and [`v2-examples/`](v2-examples) holds six filled ones.
- [`problem-spec.schema.json`](../../src/opencontractml/schemas/problem-spec-v2/problem-spec.schema.json)
  is the structure, as a JSON Schema.
- `opencontractml.problem_spec` checks a spec:

```console
python -m opencontractml.problem_spec check my-problem.yaml
```

---

## 1. How to write it

One document for each problem, in YAML or in JSON. Start with `goal`, then say
what comes out, then what goes in, then give the sixteen answers. The first
part of a spec looks like this:

```yaml
spec_version: "2.0"
problem_name: sound of a bell
goal: predict
learns_from: runs
outputs:
  - name: sound_level
    units: dB
    form: curve
    values: real
    components: scalar
    over: [frequency, list]      # 400 frequencies, at 6 microphones
    size: [400, 6]
inputs:
  choices: 1                     # the metal, one of three
  others:
    - {form: shape, given_as: surface_mesh}
```

- **Yes and no.** Write `yes` or `no`. `true`, `false`, `y`, `n`, `1`, `0`,
  `on` and `off` stand for the same, in any case.
- **Free text.** `problem_name`, `author`, `notes`, `date` and every
  `description` are free text. What the form does not ask goes into `notes`.
- **Nothing is filled in silently.** A field that is needed and missing stops
  the check, and the message names it. A field that is not on this sheet is an
  error, and so is a field of an output that says nothing where it stands, such
  as a `layout` for a single number.
- **Guesses are said aloud.** Where the problem leaves a question open, give
  the answer that something in it, or what you know of such problems, speaks
  for. Where nothing does, give the one that claims least: `unknown` for
  `response_class`, `no` for a need, and what this sheet names for some other
  fields. For the rest, keep what the blank form has. In every case, put its
  path in `assumed`. A path joins names with dots and counts entries from 0:
  `assumed: [N_bin, outputs.0.layout]`. The path of a block, such as `inputs`,
  stands for everything in it.
- **YAML or JSON.** The checker reads JSON and version 1 sheets by itself. It
  reads any other YAML file with PyYAML, which is installed with the package;
  where PyYAML is missing, the check fails and says so.

---

## 2. The problem

| field of the document | values | needed |
|---|---|---|
| `spec_version` | `2.0` | always |
| `goal` | `predict`, `find_inputs`, `make_samples` | always |
| `learns_from` | `runs`, `runs_and_equations` | always |
| `outputs` | a list, one entry for each thing predicted (2.2) | always |
| `inputs` | what is handed to the model (2.3) | always |
| `order_matters` | `yes`, `no` | when an input is a `history` |
| `assumed` | a list of paths | no |
| `problem_name`, `author`, `notes`, `date` | free text | no |

The sixteen answers of section 3 are fields of the document too, and all of
them are needed.

A **case** below is one run or one test: one set of inputs with its answer. A
design that was run at ten loads is ten cases if the load is an input.

### 2.1 What the model is for

**`goal`**

- **`predict`**: give the outputs of a case nobody has run. If you want the
  law or the reduced model that gives them, say `predict` as well, and also if
  you want the cause of something measured: the measurement then goes in.
- **`find_inputs`**: the model itself proposes inputs whose outputs meet a
  target. Describe the problem the usual way round: `outputs` are the
  quantities that must meet the target, and `inputs` are what is to be
  proposed. If the model only predicts and you do the searching with it, the
  goal is `predict`.
- **`make_samples`**: make new, realistic examples like the ones you have, for
  instance to enlarge a small set of measurements. `outputs` describes one
  example, and `inputs` what you want to choose for it, if anything. If the
  examples have to meet a target, the goal is `find_inputs`.

**`learns_from`**

- **`runs`**: results of runs or tests.
- **`runs_and_equations`**: those, and the governing equations with their
  boundary conditions, complete and written out for the model to be built on.
  That your solver holds the equations is not enough, and neither is a law of
  which a part is still to be found from the runs.

### 2.2 What comes out: `outputs`

One entry for each thing predicted, **the main one first**. If nobody has said
which one that is, take the one that the request names first.

List several only when one model has to give them all: because they have to fit
each other, as the pressure and the velocity of one flow do, because the next
call starts from all of them, or because the request wants all of them from one
model. Otherwise write one spec for each, with its own sixteen answers, even
when the same runs give all of them. What follows from another output by a
formula needs neither an entry nor a spec.

| field of an output | values | needed |
|---|---|---|
| `name` | a short name of its own: letters (a to z, A to Z), digits, `_`, `.` and `-`, starting with a letter or `_` | always |
| `description` | free text | no |
| `units` | the units; a value without units writes `1` | no |
| `form` | `single`, `curve`, `field`, `amplitudes`, `equation`, `shape` | always |
| `values` | `real`, `complex`, `label` | `single`, `curve`, `field` |
| `components` | `scalar`, `vector`, `symmetric_tensor`, `matrix`, `several` | `single`, `curve`, `field` |
| `n_components` | a whole number, 2 or more | with `matrix` and `several` |
| `labels` | the set of classes, below | with `label` |
| `over` | a list of words from the tables below | `curve`, `field` |
| `size` | a list, one whole number for each word of `over` | no |
| `layout` | `same_every_case`, `differs_by_case`, `changes_during_run` | `field` |
| `at` | `node`, `cell` | no; for a `field` over `grid` or `mesh` |
| `new_points` | `yes`, `no` | `field` |
| `returns` | `whole_history`, `next_step`, `rate` | when `over` names `time` or `step` |
| `judged_on` | `one_call`, `whole_history` | with `next_step` and `rate` |
| `rebuilds` | a list, below | `amplitudes` |

**`form`** is what one case gives.

- **`single`**: one value, or one short vector or group. A peak stress, the
  three components of a force, the place of the hottest spot, pass or fail.
  A value wanted at one moment is `single`, even if it changes with time.
- **`curve`**: values along something that is not a place. An acceleration
  over time, a sound level over frequency, a pump's head over its flow, the
  first ten natural frequencies.
- **`field`**: values at places. A temperature on a mesh, a pressure on an
  unrolled surface, a velocity for every particle.
- **`amplitudes`**: a short list of numbers that stands for a whole field or
  curve: modal coordinates, the weights of a few basis shapes, a compressed
  state. Say it when the short list itself is wanted, as in a reduced model of
  a large one. If you only want the full answer, say `field` or `curve`.
- **`equation`**: a readable equation, handed over as such. In section 3,
  `needs_equation_interpretability` is then `yes`. If you want numbers from the
  model and the equation only beside them, keep the form of the numbers and
  answer `yes` there all the same.
- **`shape`**: a geometry, such as the path a crack takes. A width and a depth
  are two numbers, not a `shape`, and a known shape that only deforms is a
  `field` of displacements.

**`values`** is what each value is.

- **`real`**: an ordinary number. A probability is one.
- **`complex`**: a number with a size and a phase, or a real and an imaginary
  part, both of which matter.
- **`label`**: one of a fixed set of classes, such as pass or fail, or a
  rating from 1 to 10. A map that says pass, marginal or fail at every point
  is a `field` of labels. `labels` describes the set:

| field of `labels` | values | needed |
|---|---|---|
| `count` | how many classes: 2 for pass or fail, 10 for a rating from 1 to 10 | always |
| `ordered` | `yes`, `no`: whether the classes have an order, as a rating does | always |

Two classes have no order to state: write `ordered: no`.

**`components`** is how many numbers each value has. For `matrix` and
`several`, `n_components` gives the count.

- **`scalar`**: one.
- **`vector`**: two or three, a direction in space, such as a force or a
  velocity. Its size alone is a `scalar`.
- **`symmetric_tensor`**: a stress or a strain. Six, fewer in two dimensions.
- **`matrix`**: a square table of one list against itself, such as the response
  of every port to every other; `over` then leaves that list out. One of 3 by 3
  has 9.
- **`several`**: a few numbers that belong together without being a vector,
  such as an angle and a speed. They belong together when they describe one
  thing and one of them alone is of little use.

**`over`** is what the values of one case run along. Name everything: a sound
level at six microphones over frequency is `[frequency, list]`. A `field`
names at least one place, and may name lines too. A `curve` names lines and no
place. `amplitudes` may name lines, such as `time`; they have no `over` when
one case gives one list. Nothing else has `over`.

| place in `over` | meaning |
|---|---|
| `grid` | a regular grid of cells or points, also when only some of its cells are kept; a surface or a section laid out flat as a rectangle, like a picture |
| `mesh` | the nodes or cells of an unstructured mesh, on the part as it is |
| `points` | many scattered locations, with no mesh between them |
| `particles` | the grains, drops or fluid parcels of a particle model |
| `contacts` | pairs of bodies that touch; when the same named pairs do so in every case, they are a `list` |
| `directions` | directions around a source |
| `distance` | positions along a line: the axis of a pipe, a weld, the front of a crack |

| line in `over` | meaning |
|---|---|
| `time` | clock time |
| `step` | an ordered step that is counted and is not clock time: a load step, a load cycle, a build layer |
| `frequency` | frequency |
| `variable` | an operating variable, such as speed, flow or travel; written twice for a map over two |
| `list` | a fixed list of named things: modes, ports, sensors, regions, plies, the bodies of a mechanism; written twice for a table of one list against another |

Three things to look out for:

- **Named spots are a `list`, however many.** Four strain gauges, six
  microphones or the ten most loaded welds are a list, not `points`. If the
  model is called for one spot at a time, with what is known of that spot, each
  spot is a case and `over` leaves the list out; one number for a spot is then
  `single`. Where a request does not say which of the two it wants, as in *per
  weld*, take the second.
- **What you name in the question is an input.** If you ask for the answer at
  one frequency, one moment or one operating point at a time, that frequency,
  moment or point is a plain input. `d_bin` counts it, and `over` leaves it
  out. Many fields are asked for in this way: a temperature map at the end of
  a heating cycle runs over `grid` alone, and a pressure field at a frequency
  that you name runs over `mesh` alone. Where a request leaves open whether it
  wants one point at a time or the whole curve, as in *the torque for each
  speed and current*, take the point.
- **Places are where you want the values.** Say `mesh` when they are wanted on
  the mesh of the part as it is, so whenever the request names the mesh, its
  nodes, its elements or a part of irregular shape. When a regular grid would
  do as well, or the request names nothing of that kind and speaks only of a
  field, a map, a surface, a volume or a location, say `grid`. What is laid out
  flat is always a `grid`, whatever it was computed on. The same holds for the
  full answer that amplitudes stand for.

**`size`** is about how many values there are along each word of `over`, in
the same order. A picture of 64 by 64 cells is `over: [grid]` and
`size: [4096]`.

**`layout`** asks whether the places are the same in every case, in the same
order.

- **`same_every_case`**: one grid for all cases, or one mesh that is stretched
  while its points keep their numbers.
- **`differs_by_case`**: each case has its own, as when every design is meshed
  anew. The mesh of a new case then comes with the question and needs no entry
  under `inputs`; a geometry that the plain inputs do not describe does.
- **`changes_during_run`**: they change while a case runs, as moving particles
  and remeshed parts do, also when each case starts from places of its own.
  Deleting elements is no such change while the others keep their numbers.

Where a request leaves it open, say `differs_by_case` for a mesh, points or
contacts, `changes_during_run` for particles, and `same_every_case` for the
other places.

**`at`** is where the values sit on a grid or a mesh.

- **`node`**: at its nodes.
- **`cell`**: one value for each cell.

**`new_points`** asks whether the answer is wanted free of any one grid.

- **`no`**: the answer is wanted on the grid or the mesh that the results are
  given on. That is so even if every case has a mesh of its own: `layout` says
  that.
- **`yes`**: the answer is wanted as a function of position, at any point you
  may ask for and not only where the runs have values, or on a finer grid than
  the runs had. Interpolating between the values afterwards does not count.

Requests put it in other words. A map *from the inputs to the whole field* asks
for the function itself and says `yes`, unless it names the grid or the mesh that
the values are wanted on. A grid that only helps the calculation does not count.
A map in the sense of a picture, such as a temperature map, does not ask for the
function. Where a request leaves it open, `no` claims less.

**`returns`** is what one call gives back when the answer runs over time or
steps.

- **`whole_history`**: all of it, in one call.
- **`next_step`**: the state one step later. The model is then called again
  with the state it gave.
- **`rate`**: the rate of change, for an integrator to add up, your own or one
  that comes with the model.

Where a request only asks for the history, say `whole_history`. Where it says
that the model learns a rate of change, say `rate`.

An answer that is built up step by step still runs over `time` or `step`, so
`over` names it. A rate alone, such as a reaction rate for one state, is a
`single` value with `returns: rate`; an `equation` for a rate says
`returns: rate` as well.

**`judged_on`** is what makes the answer of a `next_step` or a `rate` good.

- **`one_call`**: each call, checked by itself, as when the model takes the
  place of a look-up table.
- **`whole_history`**: the history that many calls add up to, as when an
  integrator or the model itself runs on from its own answers.

**`rebuilds`** lists what the amplitudes stand for, one entry for each full
field or curve.

| field of a `rebuilds` entry | values | needed |
|---|---|---|
| `name` | a short name, as above | no |
| `form` | `curve`, `field` | always |
| `values`, `components`, `over` | as above, for the full answer | always |
| `n_components`, `labels` | as above | with `matrix` and `several`; with `label` |
| `size`, `layout` | as above | no |
| `by` | `fixed_formula`, `any` | always |
| `shapes` | `given`, `not_given` | always |

- **`fixed_formula`**: your tool already has the formula that rebuilds the
  full answer, such as a sum of shapes times amplitudes, or the request names
  it.
- **`any`**: any reliable way back will do.
- **`given`**: you hold the shapes that the amplitudes multiply, such as the
  modes of a modal analysis.
- **`not_given`**: the shapes have to come from the data. Say it too when
  nobody has said who holds them.

If the amplitudes run over `time` or `step`, so does the full answer, and both
name it under `over`.

### 2.3 What goes in: `inputs`

`d_bin` in section 3 counts the plain inputs: numbers, and picks from a list.
`inputs` says the rest. With `next_step` and `rate`, both say what one call is
given, and the present state is an entry of `others` like any other. The numbers
that a law of a material takes in, such as a stress and a temperature, are plain
inputs.

| field of `inputs` | values | needed |
|---|---|---|
| `choices` | how many of the inputs that `d_bin` counts are a pick from a list without an order, such as a material; a thickness that comes in four sizes is a number | always |
| `others` | a list, one entry for each input that is neither a number nor a pick, the main one first; `[]` when there is none | always |

| field of an `others` entry | values | needed |
|---|---|---|
| `form` | `history`, `recording`, `profile`, `field`, `shape`, `particles`, `state` | always |
| `given_as` | `points`, `surface_mesh`, `grid_image`, `cad` | `shape` |
| `description` | free text | no |
| `values`, `components`, `over`, `layout` | as in 2.2 | no |
| `n_components`, `labels` | as in 2.2 | with `matrix` and `several`; with `label` |
| `size` | as in 2.2; without `over`, one number: how many numbers are handed over | no |

**`form`** of an input is what is handed over.

- **`history`**: a load or a condition over time or steps, measured or not. It
  may vary over places too.
- **`recording`**: a signal or its spectrum, recorded or computed, such as the
  sound of a machine. A load over time is a `history`.
- **`profile`**: a quantity that varies along a boundary, a line or a region
  and differs from case to case, such as a heat flux along a wall.
- **`field`**: a full field from another analysis, also one over a surface.
- **`shape`**: the geometry itself.
- **`particles`**: the positions and states of a set of particles.
- **`state`**: the present state of the system, as one list of numbers.

**`given_as`** is how a shape is handed over.

- **`points`**: a cloud of points.
- **`surface_mesh`**: a mesh of its surface.
- **`grid_image`**: a picture on a regular grid.
- **`cad`**: a CAD file.

**Say what is really handed over.** A recording that you first turn into six
indicators is six numbers, not a `recording`. A shape described by five
dimensions is five numbers, not a `shape`. A load history told by its peak and
its length is two numbers, not a `history`.

**`order_matters`** asks whether the answer depends on the order in which the
loads or conditions were applied, and not only on their final, peak or mean
value. Wear, plastic deformation, ageing, and damage under a load that varies
usually say `yes`, and so does an answer that lags behind its load or swings on
after it. One load cycle that is repeated without change says `no`, whatever
happens within it: the question is about one cycle after another. For an answer
over time or steps, ask it of the last value. If nobody knows, say `yes`: `no`
claims that the order can be left out.

---

## 3. The sixteen answers

These are version 1's fields, with version 1's values and meaning. Three
values of `d_bin` are new: `d0`, `d21_100` and `d101_up`.

| field of the document | values |
|---|---|
| `response_class` | `known_physics_low_order`, `smooth_nonlinear`, `kinked_nonsmooth`, `discontinuous`, `unknown` |
| `deterministic` | `yes`, `no` |
| `noise` | `none`, `low`, `high` |
| `doe` | `full_factorial`, `space_filling`, `observational` |
| `N_bin` | `tiny`, `small`, `medium`, `large` |
| `d_bin` | `d0`, `d1_3`, `d4_10`, `d11_20`, `d21_100`, `d101_up` |
| `needs_inverse` | `yes`, `no` |
| `needs_gradients` | `yes`, `no` |
| `needs_smooth_sweeps` | `yes`, `no` |
| `needs_monotonicity` | `yes`, `no` |
| `needs_native_uq` | `yes`, `no` |
| `conformal_ok` | `yes`, `no` |
| `needs_honest_extrapolation` | `yes`, `no` |
| `deployment_tiny` | `yes`, `no` |
| `needs_equation_interpretability` | `yes`, `no` |
| `low_tuning_budget` | `yes`, `no` |

**`response_class`** is how the answer changes from case to case. For a curve
or a field it is not about the shape inside one case. With several outputs,
answer for the roughest of them. For a `label`, answer for the quantity that
the classes are cut from; where there is none, as for the best of five
materials, say `discontinuous`. With `make_samples`, say `unknown`.

- **`known_physics_low_order`**: a known physical relation underlies it and,
  in the right variables, it is close to linear or quadratic, with no kink and
  no jump. A steady energy balance, a similarity law, a beam formula.
- **`smooth_nonlinear`**: curved but smooth, with no kinks and no jumps.
- **`kinked_nonsmooth`**: continuous, with kinks, thresholds or changes of
  regime. Contact that closes, flow that reattaches, a largest value whose
  place jumps, the first natural frequency where two modes change places.
- **`discontinuous`**: it jumps across some boundary, as the shape of the first
  mode does where two modes change places.
- **`unknown`**: not known yet, or different from region to region. This is a
  proper answer.

**`deterministic`** and **`noise`** describe one fact, whether running a case
again gives the same answer. If it does, write `deterministic: yes` and
`noise: none`. If it does not, write `deterministic: no`, and `noise: low` or
`noise: high` for how far repeated runs scatter: low if that is little beside
the difference between cases.

**`doe`** is how the cases were chosen.

- **`full_factorial`**: every combination of a few levels.
- **`space_filling`**: spread over the range by a plan, such as a Latin
  hypercube.
- **`observational`**: taken as they came, such as old designs or field data.

**`N_bin`** is how many cases there are to learn from. Count cases, not time
steps or mesh points: 200 crash runs of a thousand steps each are 200 cases.

- **`tiny`**: under 30.
- **`small`**: 30 to 300.
- **`medium`**: more than 300, up to 5,000.
- **`large`**: over 5,000.

**`d_bin`** is how many plain inputs change from case to case: dimensions,
loads, material constants, operating conditions, and picks from a list.

- **`d0`**: none. Every input is under `others`, or there is no input. Say it
  too when a request names inputs and none of them is a plain one.
- **`d1_3`**: 1 to 3.
- **`d4_10`**: 4 to 10.
- **`d11_20`**: 11 to 20.
- **`d21_100`**: 21 to 100.
- **`d101_up`**: more than 100.

The other ten are questions. Answer `yes` only for what you will really do or
need.

- **`needs_inverse`**: will the model be solved backwards numerically, for the
  input that gives a wanted output? With `goal: find_inputs`, say `no`.
- **`needs_gradients`**: will something differentiate the model itself, such
  as an optimiser that follows its slopes?
- **`needs_smooth_sweeps`**: will somebody read a design trend off a fine
  sweep of the model?
- **`needs_monotonicity`**: would an answer that moves the wrong way be
  rejected as invalid, and not only be a surprise?
- **`needs_native_uq`**: must every answer carry an uncertainty band?
- **`conformal_ok`**: may that band be calibrated afterwards, on cases kept
  aside, and may a guard against queries out of range be added beside the
  model? Write `no` if either has to come from the model itself, and `yes` if
  you need neither.
- **`needs_honest_extrapolation`**: must a query outside the range of the runs
  be flagged?
- **`deployment_tiny`**: will the finished model ship inside a spreadsheet or
  a small stand-alone program?
- **`needs_equation_interpretability`**: is a readable equation itself
  something you have to hand over, as in a design guide or a hand calculation?
  Wanting to understand the model is not this.
- **`low_tuning_budget`**: is there little or no time to tune the model? If
  nobody has said, write `yes`.

---

## 4. How to say it

Each line gives the answers that set it apart from the others. The entry still
needs its other fields.

| what is wanted | how the form says it |
|---|---|
| the largest stress in a bracket | `form: single` |
| the place of the hottest spot | `form: single`, `components: vector` |
| a rating from 1 to 10 | `form: single`, `values: label`, `labels: {count: 10, ordered: yes}` |
| the first ten natural frequencies | `form: curve`, `over: [list]` |
| the forces on all bolts of a flange at once | `form: curve`, `over: [list]` |
| the life of a weld, one weld at a time, from the loads on it | `form: single`, and each weld is a case |
| the efficiency of a pump over speed and flow | `form: curve`, `over: [variable, variable]` |
| the strain at four gauges through a test | `form: curve`, `over: [time, list]`, `returns: whole_history` |
| the vibration of a point over frequency, with its phase | `form: curve`, `values: complex`, `over: [frequency]` |
| the temperature through a block, on a regular grid | `form: field`, `over: [grid]`, `layout: same_every_case`, `new_points: no` |
| the stress at every node, each design with its own mesh | `form: field`, `components: symmetric_tensor`, `over: [mesh]`, `layout: differs_by_case`, `new_points: no` |
| the stress anywhere in a part of irregular shape | `form: field`, `components: symmetric_tensor`, `over: [mesh]`, `layout: differs_by_case`, `new_points: yes` |
| the velocity at any point of a channel, as a map from its dimensions to the whole field | `form: field`, `components: vector`, `over: [grid]`, `layout: same_every_case`, `new_points: yes` |
| the shape of each of the first ten modes, on a mesh | `form: field`, `components: vector`, `over: [mesh, list]` |
| pass or fail at every point of a pressed panel, laid out flat | `form: field`, `values: label`, `over: [grid]` |
| the temperature at the nodes of a part all through a heating cycle | `form: field`, `over: [mesh, time]`, `returns: whole_history` |
| the same temperature at one moment that you name | `form: field`, `over: [mesh]`, and the moment is a plain input |
| the angle and the speed of a pendulum a moment later | `form: curve`, `components: several`, `n_components: 2`, `over: [time]`, `returns: next_step` |
| the grains in a hopper a moment later | `form: field`, `over: [particles, time]`, `layout: changes_during_run`, `returns: next_step` |
| the loudness of a horn in every direction | `form: field`, `over: [directions]` |
| the temperature of each node, from its rate of change and an integrator | `form: field`, `over: [mesh, time]`, `returns: rate`, `judged_on: whole_history` |
| the amplitudes of the first modes, which your tool adds up into a response over frequency | `form: amplitudes`, no `over`, `rebuilds: [{form: curve, over: [frequency], by: fixed_formula, shapes: given}]` |
| a reduced model of a large thermal model: a few numbers that carry the temperature at all its nodes | `form: amplitudes`, no `over`, `rebuilds: [{form: field, over: [mesh], by: any, shapes: not_given}]` |
| the same through a heating cycle | `form: amplitudes`, `over: [time]`, `returns: whole_history`, `rebuilds: [{form: field, over: [mesh, time], by: any, shapes: not_given}]` |
| a law for the growth of a crack that you can print | `form: equation`, `returns: rate` |
| a life from a load history | `others: [{form: history}]`, and `order_matters` |
| a score from a sound recording | `others: [{form: recording}]` |
| the drag of a body from its surface mesh | `others: [{form: shape, given_as: surface_mesh}]` |
| the dimensions that give a wanted load curve | `goal: find_inputs` |
| new signals like the ones measured | `goal: make_samples` |

---

## 5. Reading a version 1 sheet

A file without a `spec_version` line is a version 1 sheet. Its sixteen answers
are taken over unchanged, and what version 1 took for granted is written out
beside them:

```yaml
spec_version: "2.0"
goal: predict
learns_from: runs
outputs:
  - {name: output, form: single, values: real, components: scalar}
inputs: {choices: 0, others: []}
```

`python -m opencontractml.problem_spec upgrade my-sheet.yaml` prints the whole
document, in JSON.

---

## 6. What the checker checks

`python -m opencontractml.problem_spec check my-problem.yaml` exits 0 when the
spec is valid and 1 when it is not, with one line for each fault it finds. `F004`
to `F017` are checked once `F001` to `F003` find nothing.

| check | what it checks |
|---|---|
| `F001` | the file can be read, holds one mapping, and gives no field twice |
| `F002` | a version 1 sheet has all sixteen fields, each once and with one of its values, and no other field |
| `F003` | the document has every field it needs and none that is unknown, each with one of its values |
| `F004` | an output that is a field names a place in `over`, a curve names lines alone, amplitudes may name lines, and the rest have no `over`; only `variable` and `list` are written twice |
| `F005` | a single value, a curve and a field state `values` and `components`, and an equation and a shape have neither; `labels` goes with `label`, and `n_components` with `matrix` and `several` |
| `F006` | an output that is a field states `layout` and `new_points`, and no other output does; `at` goes with a field that names `grid` or `mesh` |
| `F007` | an output over time or steps states `returns`; any other output may state it only as `rate`, and a shape never; `judged_on` goes with `next_step` and `rate` |
| `F008` | amplitudes state what they rebuild, and no other output does |
| `F009` | units, where stated, are units: a value without units writes `1` |
| `F010` | no two outputs have one name |
| `F011` | there is an input, unless the goal is `make_samples`: `d_bin` is not `d0`, or `others` has an entry |
| `F012` | an input that is a history needs `order_matters`; one that is a shape needs `given_as`, and no other input has it |
| `F013` | `deterministic: yes` goes with `noise: none`, and `deterministic: no` with `low` or `high` |
| `F014` | `size` has one number for each word of `over`, and one number where an input has no `over` |
| `F015` | every path in `assumed` is in the document |
| `F016` | an equation goes with `needs_equation_interpretability: yes` |
| `F017` | there are no more `choices` than `d_bin` counts |

**Valid means complete, and free of the faults in this table.** It does not mean
that the answers are true, or that they all fit together.

---

## 7. Six filled specs

They are textbook problems. No such study was made, and the numbers of runs
are made up.

| spec | the problem |
|---|---|
| [`strut-buckling-load.yaml`](v2-examples/strut-buckling-load.yaml) | one number from a few numbers: the load at which a hollow strut buckles |
| [`plate-deflection-field.yaml`](v2-examples/plate-deflection-field.yaml) | a field on a fixed grid: the deflection of a plate under a patch of pressure |
| [`bar-torsion-from-section.yaml`](v2-examples/bar-torsion-from-section.yaml) | numbers from a shape: how a bar takes torsion, from a picture of its section |
| [`beam-tip-response.yaml`](v2-examples/beam-tip-response.yaml) | a complex curve over frequency: how the tip of a beam answers a force |
| [`pendulum-step.yaml`](v2-examples/pendulum-step.yaml) | one step of a moving system: a driven pendulum, judged on a long run |
| [`disc-spring-for-load-curve.yaml`](v2-examples/disc-spring-for-load-curve.yaml) | a search for inputs: the disc spring that gives a wanted load curve |
