"""TEMPLATE (methodology asset A-P6-tpl) — P6 MILP implementation.

Purpose
-------
A solver-agnostic Pyomo scaffold that turns the P5 MILP FORMULATION
(`docs/<problem>/milp_formulation.tex`) into runnable code, solves generated
instances, extracts the result into the P3 SOLUTION schema, and self-verifies
it with the P3 checker.

How to use
----------
Copy this file into the problem's code package (e.g.
`<problem>_model/milp_model.py`), rename, and fill every `<PLACEHOLDER>`.
Delete guidance comments once instantiated. The result must:
  * build a model whose sets / params / variables are NAMED EXACTLY as in the
    formulation `.tex` (parameters UPPERCASE, variables lowercase, sets
    calligraphic in the math → plain names here) so code and math stay in
    one-to-one correspondence and are reviewable side by side;
  * read an instance produced by the P2 generator (schema `schemas/instance.json`);
  * emit a solution in the shape of the P3 `schemas/solution.json`;
  * pass the P3 checker (all `[RQxx]`) on the emitted solution.

Design contract (keep all of it)
--------------------------------
  * Solver chosen via `pyo.SolverFactory(<SOLVER>)` — swapping the backend
    (HiGHS / CBC / Gurobi / CPLEX / a remote service) must not touch the model
    build. Record the chosen stack as a methodology decision.
  * `build_model(instance, ...)` returns a `ConcreteModel` and NOTHING ELSE
    (no solve) so the model can be inspected, reused, or exported (`.lp`/`.mps`).
  * Preprocessing (deriving index sets, bounds, horizons, candidate entities
    from raw instance data) lives in one helper and is stashed on the model
    (`m._prep`) so `solve_instance` can extract without recomputing.
  * Determinism: given the same instance and solver seed the run is reproducible.

Several backends, ONE formulation (OPTIONAL but recommended)
------------------------------------------------------------
A problem often gets a second backend (a different MILP solver, or a remote /
heuristic service) for the SAME formulation. Model it as a `solver=` argument
dispatched in ONE helper (`_run_solver`), never as a second module:
  * the build and the solution-extraction code stay shared — any divergence
    between backends would otherwise silently become a different experiment;
  * knobs are mapped per backend (option KEYS differ) and knobs that do not
    APPLY are simply not passed (e.g. a MIP-gap target is meaningless to a
    backend with no dual bound) — document that in the dispatch helper;
  * an EXACT backend proves optimality and yields a dual bound; a HEURISTIC
    backend does not, so for it "time limit reached with an incumbent" is the
    NORMAL successful outcome, not a failure. Say so where the status is read,
    and keep the P9 comparison like-for-like (same wall-clock budget).
  * a REMOTE backend (model shipped as a file to a service) adds failure modes
    the local case has not: no credentials, unreachable host, upload size. Keep
    those out of the model code — probe availability in the P9 harness (see the
    experiment-runner template) and keep the exported file clean (see the
    explicit-variable-bounds note in `build_model`).

Dependencies
------------
    pip install pyomo            # modeling layer
    # plus a solver backend, e.g. one of:
    #   highspy            (open source; SolverFactory("appsi_highs"))
    #   gurobipy           (commercial; SolverFactory("gurobi_direct"), no CLI needed)
    #   <remote backend>   (ships the model to a service; configured by env vars
    #                       / a licence file — NEVER commit credentials. Record
    #                       the install line + configuration in the code
    #                       package's requirements.txt.)
"""

from __future__ import annotations

import math
from collections import defaultdict

import pyomo.environ as pyo

# The P3 checker, to self-verify every emitted solution.
from <problem>_model.solution_checker import <Checker>


# ---------------------------------------------------------------------
# Instance preprocessing: derive index sets, bounds/horizons, lookups.
# Everything the model and the extractor need is computed ONCE here.
# ---------------------------------------------------------------------
def _prepare(instance: dict) -> dict:
    # --- pull raw entities / config out of the instance dict ---------------
    <entity_by_id> = {e["id"]: e for e in instance["<ENTITY_SET>"]}
    cfg = instance["config"]
    <CAP_PARAM> = cfg["<cap_param>"]          # e.g. resource count / capacity

    # --- aggregate sparse demand into a dense lookup ----------------------
    demand = defaultdict(int)
    for d in instance["demand"]:
        demand[(d["<index_ref>"], d["<entity_ref>"])] += d["<quantity>"]

    # --- derive index sets / candidate decision objects -------------------
    # Build only the (index, entity) pairs that actually appear (sparsity),
    # and any DERIVED objects the formulation quantifies over (e.g. candidate
    # boxes/vehicles/slots). Bound their count so the model stays finite;
    # choose a bound that PROVABLY admits a feasible solution, plus slack.
    <derived_objects> = []
    # <... construct derived objects with a feasibility-safe count ...>

    # --- horizon / big-M bounds -------------------------------------------
    # If the formulation indexes over an ordered horizon set K (steps, calls,
    # periods), size it here from a safe upper bound. Keep UMAX/BIG_M explicit.
    <HORIZON> = <safe_upper_bound_expression>
    <BIG_M> = <tight_big_m_expression>

    return dict(
        <entity_by_id>=<entity_by_id>, demand=demand, <CAP_PARAM>=<CAP_PARAM>,
        <derived_objects>=<derived_objects>, <HORIZON>=<HORIZON>, <BIG_M>=<BIG_M>,
        # ... every lookup solve_instance / build_model will need ...
    )


# ---------------------------------------------------------------------
# Pyomo model build — mirrors <problem>/milp_formulation.tex section by section.
# Keep symbol names identical to the formulation.
# ---------------------------------------------------------------------
def build_model(instance: dict, <horizon>: int | None = None) -> pyo.ConcreteModel:
    p = _prepare(instance)
    demand = p["demand"]
    HORIZON = <horizon> or p["<HORIZON>"]

    m = pyo.ConcreteModel()
    m._prep = p  # stash preprocessing for the extractor

    # --- sets (calligraphic in the .tex) ----------------------------------
    m.<SET_A> = pyo.Set(initialize=<...>)             # e.g. m.B
    m.<SET_B> = pyo.Set(initialize=<...>)             # e.g. m.S
    m.K = pyo.RangeSet(1, HORIZON)                    # ordered horizon, if any
    # Multi-dimensional index sets restricted to the pairs that exist:
    m.<SET_AB> = pyo.Set(dimen=2, initialize=<sparse_pairs>)

    # --- variables (lowercase in the .tex) --------------------------------
    # One Var per formulation symbol; match domains (Binary / NonNegativeIntegers
    # / NonNegativeReals) to the variable-domain block of the formulation.
    #
    # GIVE EVERY UNBOUNDED INTEGER/CONTINUOUS VAR AN EXPLICIT, *VALID* UPPER
    # BOUND — one already IMPLIED by the constraints (a demand quantity, a
    # capacity, a horizon length), so the optimum is provably unchanged. Two
    # payoffs: it tightens the LP relaxation, and it keeps an exported `.mps`
    # free of "infinite" integer bounds (written as 1e20-style sentinels), which
    # some MPS readers — notably remote backends that receive the model as a
    # file — reject outright. Derive the bound in `_prepare` / a small
    # `bounds=` rule, and say in a comment WHICH constraint implies it.
    # If the bound is not provably valid, it is a heuristic restriction: do NOT
    # add it here — it would silently change what "optimal" means.
    def _<var1>_bounds(m, *idx):
        return (0, <implied_upper_bound_expression>)   # implied by <eq:family>

    m.<var1> = pyo.Var(m.<SET_AB>, domain=pyo.NonNegativeIntegers,
                       bounds=_<var1>_bounds)          # e.g. x[b,s]
    m.<var2> = pyo.Var(m.<SET_A>, domain=pyo.Binary)                 # e.g. y[b]
    # ... one per symbol: g, w, h, n, delta, ...

    # --- objective (single expression from the formulation) ---------------
    m.obj = pyo.Objective(
        expr=<objective_expression>, sense=pyo.minimize   # or pyo.maximize
    )

    # --- constraints: ONE Pyomo Constraint per constraint family in the .tex.
    # Name each after its \label{eq:...} so reviewers can cross-check 1:1.
    def <family1>_rule(m, *idx):
        return <linear_relation>
    m.<family1> = pyo.Constraint(<index_set>, rule=<family1>_rule)

    # For families that only apply to a filtered index (skip the rest):
    def <family2>_rule(m, *idx):
        if not <applies>:
            return pyo.Constraint.Skip
        return <linear_relation>
    m.<family2> = pyo.Constraint(<index_set>, rule=<family2>_rule)

    # Symmetry-breaking / valid inequalities / implied variable bounds are
    # legitimate additions here even if absent from the pure formulation; note
    # them as implementation choices and decide EXPLICITLY whether the P5 `.tex`
    # should state them too. DEFAULT ANSWER FOR IMPLIED VARIABLE BOUNDS: yes,
    # put them in the P5 variable-domain block as well — especially when the
    # model is handed to a backend AS A FILE (MPS/LP export), because then the
    # bound is not a private optimization but part of what makes the exported
    # model acceptable, and a reader of the formulation cannot otherwise tell
    # why the code bounds a variable the `.tex` leaves free. A bound that is
    # provably implied costs the formulation nothing (the optimum is unchanged;
    # sometimes the bound was already implied by a constraint that is written
    # down, so stating it adds no restriction at all). A purely computational
    # tightening (cut pools, solver-specific symmetry breaking) may stay here.
    # Either way, record the choice — an unrecorded code-only tightening is
    # drift between the P5 and P6 layers.

    return m


# ---------------------------------------------------------------------
# Solve + extract to the P3 solution.json shape.
# ---------------------------------------------------------------------
# Termination conditions that NEVER come with a solution to extract.
_NO_SOLUTION = {
    "infeasible", "infeasibleOrUnbounded", "unbounded", "noSolution",
    "error", "userInterrupt",
}


def _run_solver(m: pyo.ConcreteModel, solver: str, time_limit: float,
                mip_gap: float, tee: bool):
    """Dispatch to the chosen backend; return Pyomo's SolverResults.

    ONE place where backends differ — the build above and the extraction below
    are shared, so every backend solves exactly the same formulation. With a
    single backend this collapses to the two-option body of the first branch.
    Option KEYS are backend-specific; a knob that does not APPLY to a backend
    is not passed (and say why).
    """
    if solver == "<SOLVER_A>":                     # e.g. "gurobi" (exact)
        opt = pyo.SolverFactory("<SOLVER_A_FACTORY>")   # e.g. "gurobi_direct"
        opt.options["<TIME_LIMIT_OPT>"] = time_limit    # e.g. "TimeLimit"
        opt.options["<MIP_GAP_OPT>"] = mip_gap          # e.g. "MIPGap"
        return opt.solve(m, tee=tee)
    if solver == "<SOLVER_B>":                     # OPTIONAL second backend
        # <PLACEHOLDER: any plugin registration import, e.g.
        #   import <backend>.pyomo  # noqa: F401  registers SolverFactory(...)>
        # `mip_gap` is deliberately NOT passed when the backend has no dual
        # bound (a heuristic backend cannot act on a gap target).
        return pyo.SolverFactory("<SOLVER_B_FACTORY>").solve(
            m, timelimit=time_limit, tee=tee)
    raise ValueError(f"unknown solver {solver!r}")


def _solution_loaded(m: pyo.ConcreteModel) -> bool:
    """True when the backend actually wrote values into the model's variables.

    A heuristic (or a time-limited exact) backend can stop WITHOUT any
    incumbent; the variables are then still `None` and extraction would raise.
    Probe one variable that is always present in any solution.
    """
    return all(m.<var2>[i].value is not None for i in m.<SET_A>)


def solve_instance(
    instance: dict,
    <horizon>: int | None = None,
    solver: str = "<SOLVER>",          # e.g. "appsi_highs" or "gurobi_direct"
    time_limit: float = 60,
    mip_gap: float = 0.0,
    tee: bool = False,
) -> dict:
    m = build_model(instance, <horizon>=<horizon>)
    res = _run_solver(m, solver, time_limit, mip_gap, tee)
    status = str(res.solver.termination_condition)

    # NO-INCUMBENT GUARD — return an EMPTY solution with `objective: None`
    # instead of raising on None-valued variables, so a P9 battery logs the run
    # as infeasible/empty and carries on rather than aborting.
    if status in _NO_SOLUTION or not _solution_loaded(m):
        return {
            # ... one empty block per solution-schema decision block ...
            "<solution_block_1>": [],
            "objective": None,
            "_solver_status": status,
        }

    p = m._prep

    def iv(var) -> int:  # rounded integer value of a variable
        return int(round(pyo.value(var)))

    # --- extract each realized-decision block of the solution schema -------
    # Read ONLY the decision variables; recompute nothing the checker recomputes.
    # Emit exactly the keys the P3 solution schema declares.
    <block1> = []
    # <... walk the relevant variables, append schema-shaped dicts ...>

    return {
        "<solution_block_1>": <block1>,
        # ... one key per solution-schema decision block ...
        "objective": <objective_value_from_solution>,
        "_solver_status": status,
    }


# ---------------------------------------------------------------------
# Demo: generate a tiny instance, solve, verify with the P3 checker.
# Run with:  python -m <problem>_model.<module>
#            python -m <problem>_model.<module> --solver <SOLVER_B>
#                                               --time-limit SECONDS --tee
# ---------------------------------------------------------------------
def _demo(solver: str = "<SOLVER>", time_limit: float = 60,
          tee: bool = False) -> int:
    from <problem>_model.instance_generator import generate_instance

    instance = generate_instance(<small_args>, seed=<seed>)
    sol = solve_instance(instance, solver=solver, time_limit=time_limit, tee=tee)
    print("solver:", sol.pop("_solver_status"), "| objective:", sol["objective"])

    checks = <Checker>(instance, sol).check()
    print("checker:", checks if checks else "{}  (feasible — all RQ pass)")
    ok = (checks == {})   # empty dict from the P3 checker == feasible
    print("P6 DEMO", "PASSED" if ok else "FAILED")
    return 0 if ok else 1


# A tiny CLI makes the demo the smoke test for EACH backend (and for the
# time-limit / log-streaming knobs) without editing the file.
def _main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Solve a tiny demo instance.")
    ap.add_argument("--solver", choices=("<SOLVER_A>", "<SOLVER_B>"),
                    default="<SOLVER>")
    ap.add_argument("--time-limit", type=float, default=60)
    ap.add_argument("--tee", action="store_true", help="stream the solver log")
    a = ap.parse_args(argv)
    return _demo(solver=a.solver, time_limit=a.time_limit, tee=a.tee)


if __name__ == "__main__":
    raise SystemExit(_main())
