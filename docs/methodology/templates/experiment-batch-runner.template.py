"""Resumable, time-boxed batch driver for a P9 battery — PROBLEM-AGNOSTIC TEMPLATE.

Fill every <PLACEHOLDER> and delete this banner. Companion to
`experiment-runner.template.py`: the runner knows how to execute and record ONE
run; this driver decides WHICH runs are still missing and executes them within a
wall-clock budget. Lives at `<PACKAGE>/batch_runner.py`.

Why it exists: a full battery (many size types x many seeds x several methods,
each with a per-run time limit) takes hours or days. On a shared machine, or one
that may be shut down, a driver that must run to completion in one sitting is
unusable — and re-running it from scratch corrupts the record with duplicates.

Key patterns this template encodes (keep them; they are the point):
  * THE LEDGER IS THE PROGRESS — no separate progress/checkpoint file. The
        runner persists every run the moment it finishes, so "what is pending"
        is derived from the append-only ledger: a run is pending when no row
        holds that `(instance, label)` pair with a SETTLED status. Relaunching
        the same command continues where it stopped. A checkpoint file would be
        a second source of truth, and the two would eventually disagree.
  * UNSETTLED STATUSES RETRY THEMSELVES — statuses that mean "the attempt never
        really took place" (an error, an unavailable licence/service) do NOT
        count as done, so a transient failure is re-attempted on a later batch
        instead of being frozen into the study record. A PERMANENT skip (the
        size guard) does count as done.
  * PREFLIGHT BEFORE RECORDING — anything external a selected method needs is
        checked ONCE up front; if it is missing the whole batch aborts having
        written NOTHING, instead of filling the ledger with hundreds of
        identical "skipped" rows that must later be cleaned out by hand.
  * INSTANCE-MAJOR ORDER — every label of one instance before moving to the
        next instance, so a battery stopped half way still has complete,
        comparable rows for every instance it reached.
  * ONE BATCH AT A TIME — two concurrent processes read the same pending list,
        duplicate work and interleave rows in the append-only ledger. Say so in
        the protocol doc; there is no locking here by design (keep it simple).
  * GRACEFUL STOP — on budget exhaustion or Ctrl+C, finished runs are already on
        disk; at most the run in flight is lost, and it is simply retried next
        time. Always print how many runs are still pending.

Run:  python -m <PACKAGE>.batch_runner --budget-min <N>
      python -m <PACKAGE>.batch_runner --labels <label> --dry-run
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import time

# Allow running the file directly (not only as a module).
if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from <PACKAGE> import experiments as X  # the P9 harness (runner template)

# A recorded run counts as done UNLESS its status says the attempt never really
# took place. <PLACEHOLDER: list your transient statuses> — typically "error"
# plus every `skipped_<reason>` raised by a missing licence / unreachable
# service. Do NOT put a permanent skip (e.g. "skipped_large", the size guard)
# here, or the driver will retry it forever.
_RETRY_STATUSES = {"error", "<skipped_transient_reason>"}


def recorded(label: str) -> set[str]:
    """Instance stems already SETTLED in the ledger for `label`."""
    done: set[str] = set()
    if not X._LEDGER.exists():
        return done
    with open(X._LEDGER, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("label") == label and row.get("status") not in _RETRY_STATUSES:
                done.add(row["instance"])
    return done


def _experiments(labels: list[str]) -> list[dict]:
    """Resolve labels against the harness's EXPERIMENTS; fail loudly on a typo."""
    known = {e["label"]: e for e in X.EXPERIMENTS}
    out = []
    for label in labels:
        if label not in known:
            raise SystemExit(f"unknown label {label!r}; known: {sorted(known)}")
        e = known[label]
        out.append({**e, "config": dict(e["config"])})
    return out


def _preflight(exps: list[dict]) -> None:
    """Fail fast instead of writing a batch of identical 'skipped' rows.

    <PLACEHOLDER: one check per external dependency a selected method needs.>
    Reuse the harness's cached availability probe so the check happens once.
    The message must name exactly what to configure AND state that nothing was
    recorded, so the user can safely relaunch.
    """
    if any(e["method"] == "<METHOD_NEEDING_SERVICE>" for e in exps) and not X._<backend>_available():
        raise SystemExit(
            "<SERVICE> not reachable: set <ENV VARS / CREDENTIALS> before\n"
            "launching a batch. Nothing was recorded."
        )


def run_batch(
    labels: list[str] | None = None,
    budget_min: float = <DEFAULT_BUDGET_MIN>,
    dry_run: bool = False,
) -> int:
    labels = labels or [e["label"] for e in X.EXPERIMENTS]
    exps = _experiments(labels)
    bench = X.build_benchmark()
    done = {label: recorded(label) for label in labels}

    # INSTANCE-MAJOR: all labels of one instance before moving on, so a batch
    # that stops early leaves whole, comparable instances behind.
    pending = [
        (stem, inst, exp)
        for stem, inst in bench
        for exp in exps
        if stem not in done[exp["label"]]
    ]

    total = len(bench) * len(exps)
    for exp in exps:
        print(f"label={exp['label']:16} config={exp['config']}")
    print(
        f"benchmark={len(bench)} x {len(exps)} labels = {total} runs; "
        f"already recorded={total - len(pending)}  pending={len(pending)}"
    )
    if dry_run:  # inspect the plan without touching the ledger
        for stem, _, exp in pending:
            print(f"  pending: {stem} x {exp['label']}")
        return 0
    if not pending:
        print("nothing left to run -- every label is complete.")
        return 0

    _preflight(exps)
    git, env = X._git_commit(), X._env()      # stamps computed ONCE per batch
    budget_s = budget_min * 60
    t0 = time.perf_counter()
    records = []
    try:
        for i, (stem, inst, exp) in enumerate(pending, start=1):
            left = budget_s - (time.perf_counter() - t0)
            if left <= 0:
                print(f"\n[budget] {budget_min:.0f} min spent; stopping cleanly.")
                break
            print(
                f"[{i}/{len(pending)}] {stem} x {exp['label']} "
                f"({left/60:.0f} min of budget left)",
                flush=True,
            )
            rec = X.run_one(stem, inst, exp, git, env)   # persists immediately
            records.append(rec)
            print(
                f"      status={rec['status']} obj={rec['objective']} "
                f"feasible={rec['feasible']} {rec['runtime_s']}s",
                flush=True,
            )
    except KeyboardInterrupt:
        # Every finished run is already on disk; only the one in flight is lost.
        print("\n[interrupted] stopping; finished runs are already recorded.")

    if records:
        log = X._write_battery_log(records, git, env)
        print(f"\n[batch] {len(records)} runs this batch; ledger={X._LEDGER}; log={log}")
    left = len(pending) - len(records)
    print(
        f"[batch] {left} runs still pending"
        + ("  -- relaunch the same command to continue." if left else "  -- DONE.")
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--labels", default=None,
        help="comma-separated experiment labels (default: all)",
    )
    ap.add_argument(
        "--budget-min", type=float, default=<DEFAULT_BUDGET_MIN>,
        help="wall-clock budget for THIS batch, in minutes",
    )
    ap.add_argument(
        "--dry-run", action="store_true",
        help="list what is pending and exit without solving",
    )
    a = ap.parse_args(argv)
    labels = a.labels.split(",") if a.labels else None
    return run_batch(labels, a.budget_min, a.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
