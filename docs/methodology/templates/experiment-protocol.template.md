<!--
PROBLEM-AGNOSTIC TEMPLATE — phase P9 experiment protocol (battery style).
Fill every <PLACEHOLDER>, delete the guidance comments and this banner.
This is the companion doc to the experiment-runner and experiment-batch-runner
templates: it states HOW the battery is run and, crucially, HOW results are
judged, so comparisons are fair and reproducible rather than ad hoc. Lives at
`docs/<problem>/experiments.md`. It is HAND-WRITTEN and carries no measured
numbers — those live in the separate GENERATED results document.
-->

# Experiments — <PROBLEM NAME> (phase P9)

Protocol for running <METHODS: the exact/reference method and the heuristics>
**systematically** and comparing them. The harness is `<PACKAGE>/experiments.py`;
`<PACKAGE>/batch_runner.py` drives it in resumable batches. Every run is logged
(dual persistence: rich JSON + CSV ledger).

<!-- SPLIT THE PROTOCOL FROM THE RESULTS. This document is the hand-written
PROTOCOL (what is run, how, and how it is judged). The measured numbers belong
in a SEPARATE, GENERATED document — see "Results document" below — so the
protocol can be edited freely and the numbers can never drift from the ledger.
Link the two in both directions. -->

Measured results live in [<RESULTS_DOC>](<RESULTS_DOC>), generated from the
ledger by `<GENERATOR_SCRIPT>` — never edited by hand.

## How to run

```bash
# one-off: the full default battery, in a single process
python -m <PACKAGE>.experiments                 # full default battery
python -m <PACKAGE>.experiments <inst_substr>   # instance filter (substring on stem)
python -m <PACKAGE>.experiments "" <label>      # experiment filter (exact label)

# the normal way for a long study: resumable, time-boxed batches
python -m <PACKAGE>.batch_runner --budget-min <N>
python -m <PACKAGE>.batch_runner --labels <label_a>,<label_b> --budget-min <N>
python -m <PACKAGE>.batch_runner --dry-run
```

<!-- RESUMABILITY (state these three rules explicitly; readers will otherwise
assume a battery must run to completion in one sitting).
 1. THE LEDGER IS THE PROGRESS. There is no separate progress/checkpoint file: a
    run is pending when no ledger row holds that `(instance, label)` pair with a
    SETTLED status. Relaunching the same command continues where it stopped.
 2. UNSETTLED STATUSES RETRY THEMSELVES. List which statuses do NOT count as
    done (typically `error` and any `skipped_<reason>` caused by a transient
    condition — a missing licence, an unreachable service, a network blip), so a
    temporary failure is re-attempted on a later batch instead of being frozen
    into the study record. A genuine, permanent skip (e.g. the size guard) DOES
    count as settled.
 3. ONE BATCH AT A TIME. Two concurrent processes read the same pending list and
    duplicate work (and interleave rows in the append-only ledger). Say so.
Also state the batch ORDER (instance-major is the useful default: every label of
one instance before the next instance, so a battery stopped half way still has
complete, comparable rows for every instance it reached). -->

<!-- PREFLIGHT BEFORE RECORDING. If a method depends on an external service or
licence, the batch driver checks reachability ONCE up front and ABORTS having
written nothing, rather than filling the ledger with hundreds of
"skipped, unavailable" rows that must later be cleaned out by hand. Say here
what is preflighted and what the abort message tells the user to configure. -->

## Benchmark

Deterministic `(stem → instance)` grid built from the P2 generator
(`instance_generator.generate_instance`, fixed seeds), seed-first so a partial
battery still gives an early cross-size read:

| stem | <SIZE DIM A> | <SIZE DIM B> | seed |
|------|--------------|--------------|------|
| `<stem_pattern>` | ... | ... | ... |

<!-- Keep the grid SMALL enough that the exact/reference method solves to
optimality — it is the baseline. Grow it (more sizes, more seeds) as heuristics
land, and LOG WHAT YOU DROP. -->

<!-- SIZE GUARD (document it explicitly). When the grid is grown into a scaling
study (many size types x K seeds), the exact/reference method stops being viable
past some size. Guard it OFF beyond a documented threshold (e.g. skip the exact
method when `<size proxy> > <THRESHOLD>`) so the battery stays tractable, and run
only the heuristics on the larger types. State the threshold and its rationale
here — a reader must know which types HAVE an exact baseline (and therefore a
gap) and which do not. Never let the guard silently drop the exact method. -->

## Methods

Registered in `experiments.py` (`METHODS`) and swept as `EXPERIMENTS`
(`{label, method, config}`, configs composed by dict-splat from shared bases):

- **`<BASELINE_LABEL>`** — the exact/reference method (e.g. the P6 MILP), the
  baseline everything is compared against.
- **heuristics (from P8)** — register as `METHODS["heuristic:<name>"]` and add an
  experiment row; each is paired against the cached baseline.

<!-- SEVERAL BACKENDS OF THE SAME FORMULATION. A second solver backend for the
reference model is NOT a new method in the algorithmic sense — it solves the
same formulation through the same build + extraction code. List it here as its
own experiment label, and state for each backend: exact (proves optimality,
gives a dual bound) or heuristic (feasible incumbents only — "time limit
reached with an incumbent" is then the NORMAL outcome, and a gap target does not
apply); local or remote (a remote backend adds credentials / reachability /
upload-size failure modes); and its size-guard threshold. Keep the
wall-clock budget IDENTICAL across backends so the comparison is like-for-like;
if anything else differs, say so.

**The size guard must be IDENTICAL across backends of the same formulation.**
The guard is per-experiment (different *methods* legitimately give up at
different sizes), but two backends that are being compared head-to-head on the
same model must be guarded at the same threshold — otherwise each is measured
on a different subset of the benchmark and the comparison is silently invalid.
Pick the threshold the most restrictive backend can honour, state the number
here, and state which size types it turns off for BOTH. -->

<!-- AVAILABILITY. If a method needs something external (a licence, an optional
package, a remote service), the harness probes it ONCE per battery and records
its runs as a single `skipped_<reason>` status. Say here what configuration the
method needs (e.g. which environment variables) and that a battery run WITHOUT
it is a skip, never a negative result for the method. -->


## Rules

- **Compliance gate.** Every solution is verified with the P3 checker
  (`<CHECKER>`, requirements `[RQ01]…[RQnn]`). A non-compliant solution is
  recorded infeasible and NEVER counts as a result (no objective, no gap).
  <!-- EMPTY-SOLUTION SIGNATURE (tell the reader how "no incumbent" looks in the
  ledger). Behind a checker gate, a method that returned NOTHING within the
  budget is still passed through the checker, so it surfaces as a violation of
  the first/most basic requirement (typically `[RQ01]` — the "everything is
  served/covered" one) together with an EMPTY objective. That row means *no
  incumbent*, not *a wrong answer*; spell out the exact signature here
  (`rqNN` + empty objective) so nobody reads it as a correctness defect, and
  count such rows separately from genuine infeasibilities in the coverage
  table. -->
- **Wall-clock runtimes are not solver time.** Recorded runtimes are wall clock:
  they include model build, any upload/transfer, and anything else that happened
  to the host. A machine suspend, a swap storm or a competing job can therefore
  produce a runtime that is physically meaningless.
  **Preferred remedy: RE-RUN the contaminated measurement, do not annotate it.**
  An annotation is permanent overhead — every future reader of the results, the
  report and the paper has to be told about the exception and carry it forward,
  and someone eventually copies the number without it. A re-run removes the
  problem instead of documenting it, and it is usually cheap: because the ledger
  is the progress state, deleting the superseded row (and its per-run JSON —
  back them up OUTSIDE the study record, never silently drop them) makes the
  batch driver see that `(instance, label)` pair as pending again and redo it
  with no manual bookkeeping. Re-state the outcome afterwards: if it matches
  what comparable runs produce, the only thing that changed is the timing.
  <!-- ESCAPE HATCH, not the default. Keep a DECLARATIVE outlier list in the
  results generator — e.g. `OUTLIERS: dict[(<instance>, <label>) -> reason]`,
  EMPTY in the normal case — for measurements that genuinely cannot be redone
  (a one-off environment, a decommissioned service, a prohibitively long run).
  Listing a pair there must do two things automatically: exclude its number from
  every aggregate, and emit it in the caveats section with its reason. Two
  properties matter: it is data, not a hard-coded constant buried in a function
  (so adding/removing a case is one line and nothing else has to change), and
  the caveats section is emitted ONLY when the list is non-empty — a document
  that carries an empty caveat heading teaches readers to expect caveats. In
  every case: keep the row's OUTCOME, never let a bad number inflate a mean, and
  never silently delete a measurement. -->
  <!-- Record either remedy in the methodology decision log: a re-run is
  evidence the resumable design works, and a listed outlier is a standing
  limitation of the study. -->
- **Cached baseline.** The reference result is fixed reference data; don't re-run
  it while iterating on a heuristic — pair each heuristic run against the cached
  baseline by instance. If the reference model changes, refresh the cache.
- **Gap** `= (baseline_obj − method_obj) / baseline_obj`. Fix the sign meaning by
  the objective direction: for a **<MINIMISATION / MAXIMISATION>**, gap
  `<> 0` means the method BEATS the baseline objective. Always cross-read the
  **absolute Δ** (in <OBJECTIVE UNIT>) — the relative gap is unstable when the
  baseline is tiny.
- **Judging order.** (1) mean gap, (2) absolute Δ, (3) compliance. A heuristic
  only "wins" if it is checker-valid AND beats the baseline by more than the
  run-to-run noise.
- **Noise floor & honesty.** Report run-to-run variance for stochastic methods; a
  delta below it is noise, not an improvement. If the baseline is unconverged at
  scale, a heuristic "win" means "better feasible solution within the time
  limit", not proven superiority — say so.
- **Log what you drop.** If you cap the grid (time limits, subset of sizes/seeds),
  record exactly what was excluded and why — never silently truncate.
- **Plumbing validation ≠ measurement.** A method may be exercised end-to-end
  against a STAND-IN (a mock service, a smaller/other solver, a stub) to prove
  the integration works before the real thing is available. Such a run validates
  the plumbing ONLY and says nothing about the real method's solution quality or
  runtime — especially when the stand-in has different properties (e.g. a mock
  that is exact standing in for a heuristic). Two rules: (1) keep stand-in
  numbers OUT of the tracked ledger — redirect the smoke battery to a scratch
  output directory so the study record only ever contains real runs; (2) state
  in this doc which methods are measured and which are only plumbing-validated,
  and what is still pending (credentials, access, a re-measurement) before their
  results may be reported.
- **Aggregate reporting for a scaling study.** When the benchmark spans many size
  types (N size types x K seeds), report results **per type — mean $\pm$ sd over
  the K seeds** — NOT per individual instance (a per-instance table stops being
  readable at scale; keep it only for the small correctness benchmark). The
  means-per-type table carries: size descriptor, mean objective $\pm$ sd,
  **median AND max** runtime (median = robust central tendency, max = exposes
  worst-case variance — do not hide a spike behind the median), feasibility count
  (how many of K passed the P3 checker), and gap-vs-exact **only where the exact
  baseline exists** (dash where the size guard turned it off — see the Benchmark
  size-guard note). State explicitly which types have no exact baseline.

## Results document (generated, never hand-edited)

The measured record lives in a SECOND document, `<RESULTS_DOC>` (e.g.
`docs/<problem>/experiments_results.md`), rewritten end-to-end by
`<GENERATOR_SCRIPT>` from the append-only ledger (plus the benchmark folder)
after every batch. Generating it is what guarantees it can never drift from the
data; a hand-maintained results table always does. Its header must say so and
name the command to re-run.

<!-- Sections that have proven worth generating, in this order:
 1. COVERAGE — one row per method, with these columns:
        benchmark covered | solved | no incumbent | size-skipped | unsettled |
        ledger rows
    "benchmark covered" counts instances with a SETTLED outcome (out of the full
    benchmark size); "unsettled" counts instances whose only outcome so far is a
    failed attempt — pending work, not a result; "ledger rows" is the raw count
    of attempts and exceeds the others wherever a run was retried. Emit an
    automatic warning (a blockquote) for every method whose coverage is below
    100%, naming what is missing and whether it is blocked (retried
    automatically by the batch driver) or abandoned. A partial leg must be
    impossible to mistake for a finished one by glancing at the table.
    Add a RETRIED RUNS list naming every `(instance, method)` pair that holds
    more than one ledger row and the status it finally settled on, so the
    difference between "ledger rows" and "covered" is explained, not merely
    stated.
 2. BENCHMARK GRID — one row per size type with its size parameters, so the
    numbers downstream are interpretable without opening the generator.
 3. RESULTS BY TYPE — mean per type over the K seeds (see the aggregate-
    reporting rule above), feasibility counts, and per-method runtimes.
 4. HEAD-TO-HEAD QUALITY — one pairwise table per method pair, restricted to
    instances where BOTH returned a checker-valid solution; report n, ties,
    wins each way, and the mean gap. Pairwise tables (rather than one table
    against the baseline) are what let a reader compare methods that have
    DIFFERENT coverage without an unfair implicit baseline.
 5. APPENDIX — every single run, one row per instance, with explicit distinct
    markers for "not attempted", "no incumbent", "size-skipped" and "error".
 6. MEASUREMENT CAVEATS — the flagged wall-clock outliers (see the rule above).
    CONDITIONAL: generate this section only when the outlier list is non-empty,
    so a clean study says nothing rather than printing an empty heading. The
    normal state, once contaminated measurements have been re-run, is no
    section at all.
Keep the generator deterministic and dependency-free (stdlib + the ledger), and
have it print the path it wrote.

THREE GENERATOR RULES (each closes a way a generated table can lie):
 a. RETRY-AWARE ROW SELECTION (a correctness rule, not a nicety). The ledger may
    hold several rows for one `(instance, label)`: a failed attempt and a later
    real result, in EITHER order. Selecting "the last row" lets a transient
    failure recorded after a good run silently erase a measurement. Define an
    UNSETTLED status set once (error + the transient `skipped_<reason>` values;
    a PERMANENT skip such as the size guard is settled) and prefer any settled
    row over an unsettled one whatever the order; count attempts separately.
 b. NEVER RENDER "NOT ATTEMPTED" WITH THE SAME GLYPH AS "ATTEMPTED AND FAILED".
    A size-guarded method shown as `0/K` reads as K failures; write `guarded
    off` (or `not attempted`) instead, and put `—` in every derived column that
    has no meaning for it (proof counts, runtimes, gaps). The same applies in
    the appendix: distinct markers for not attempted / no incumbent /
    size-skipped / error.
 c. EVERY AGGREGATE STATES ITS DENOMINATOR. A mean, a feasibility count or a gap
    must say over how many runs it was computed, and the count must be the
    settled rows of that method — not the ledger row count, and not the
    benchmark size. -->

<!-- Template layer: this section IS the current template layer of the generated
results document. Extract a standalone generator skeleton (ledger reader →
per-section writers → rewrite the markdown) once a second problem has exercised
it and the skeleton is confirmed to carry over. -->

## Logs & outputs

- `<PACKAGE>/outputs/solutions/<stem>__<label>__<ts>.json` — one rich record per
  run (full solution + config + git/env stamps). *(typically gitignored)*
- `<PACKAGE>/outputs/solutions/results.csv` — the append-only ledger (flat
  metrics: objective, runtime, status, feasibility, violations, git, config).
  *(kept in git)*
- `<PACKAGE>/outputs/logs/battery_<ts>.log` — per-battery human log with the git
  commit, environment, summary table and gap table. *(typically gitignored)*

## Reproducibility

Each run stamps: seed (in the stem), full config, objective, status, runtime,
feasibility + violations, timestamp, git commit (`+dirty` if the working tree has
changes), host, and library versions (<KEY LIBS / SOLVER>). Requires
<RUNTIME DEPS> (see `<PACKAGE>/requirements.txt`; pin the solver to your license
major version if applicable).
