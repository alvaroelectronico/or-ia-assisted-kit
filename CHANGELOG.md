# Changelog

All notable changes to the methodology kit. Versions follow semver:
**major** = a phase, skill/agent name or file layout changes (targets must
adapt); **minor** = new templates/skills or new guidance; **patch** = fixes.

## 1.2.0 — 2026-12-22

Lessons folded back from a full P9 battery (three methods over a 130-instance
grid, run across several days and an infrastructure outage).

- Added `templates/experiment-batch-runner.template.py`: a resumable,
  time-boxed driver for a long battery. It encodes **the ledger is the
  progress** — no checkpoint file, pending work is derived from the
  append-only ledger — plus retrying statuses that mean the attempt never took
  place, a preflight that aborts before writing anything, and instance-major
  ordering so a battery stopped half way is still usable.
- `experiment-protocol.template.md`: the measured numbers now live in a
  separate **generated** results document (with three generator rules, each
  closing a way a generated table can lie) instead of being hand-written into
  the protocol, where they drift. Adds the resumability rules and the
  requirement that **the size guard be identical across backends of the same
  formulation** — otherwise the comparison is not like-for-like.
- `milp-implementation.template.py`: guidance for **several backends, one
  formulation** — mapping knobs per backend, the different meaning of "time
  limit reached" for an exact versus a heuristic backend (the latter proves
  nothing and has no dual bound), and the extra failure modes of a remote
  backend that receives the model as an exported file.
- `milp-formulation.template.tex`: implied upper bounds belong in the P5
  formulation, not only in the P6 code — with the obligation to prove the bound
  is implied and to say what it buys. An unbounded integer is a real problem
  once the model is exported to a third-party solver.
- `report.template.tex`: a checklist of honest caveats a comparison must state
  (no exact baseline above some size, wall-clock as cost-to-answer rather than
  solver time, a win against an incumbent that was never proved optimal), what
  the battery **ruled out**, what **not** to pursue, and the distinction between
  the method to operate with and one kept as an oracle.
- `docs/methodology/README.md`: P9 cites the new template and states the
  ledger-as-progress and generated-results properties.

## 1.1.1 — 2026-10-19

- The kit now lives in its own repository,
  `https://github.com/alvaroelectronico/or-ia-assisted-kit`; README paths use the
  sibling folder `../or-ia-assisted-kit/` and §4.1 explains how to clone it
  (the extraction steps were done once and removed).
- Internal identifiers are unchanged (`.methodology-kit.lock.json`, the
  `methodology-kit` CLAUDE.md markers), so existing installs keep working.

## 1.1.0 — 2026-10-16

- Added `kit.py` (install / status / update / resolve / promote / doctor) and a
  lock file (`.methodology-kit.lock.json`) for three-way syncing between the kit
  and the repositories that use it.
- Added registry **§0 Project binding** (problem slug, code package, objective
  sense, cornflow yes/no, solver stack); P0 now fills it and the playbook tells
  every phase to resolve `<problem>` / `<problem>_model` from it.
- Added `claude-snippet.md`, injected into the target's `CLAUDE.md` between
  `methodology-kit` markers.
- P6: solver stack is a kit *default* (Pyomo + Gurobi; HiGHS fallback), not a
  project decision; replaced the reference to a non-existent `verify` skill with
  an explicit end-to-end check.
- P9: gap sign stated for both minimisation and maximisation.
- P5: clarified that no `milp-modeler` agent ships with the kit.
- P8/P10: point at the existing templates instead of "extract on first run".
- Registry §B: P5/P8/P9/P10 rows list their shipped templates.
- README: corrected skill/agent counts and dependency phases; reuse instructions
  rewritten around `kit.py`.
- Removed a stray, repository-specific `.code-workspace` file.

## 1.0.0 — 2026-07 (initial export)

- First snapshot exported by hand from the warehouse case study: 17 templates,
  14 skills, 6 agents, playbook and a blank registry.
