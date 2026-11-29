# BDTNS batch 120 reconciled and batch 121 prepared

Batch 120 completed all 9,998 planned P959 additions, with 39,992
existing claims skipped. Terminal successes across the resumed runs
match the canonical results, with unique CDLI/QID identities and no
remaining errors. The resume dry run selects zero. The final run added
404 IDs in 40m16s.

The next batch retains the 10,000-item ceiling, five-second write interval,
serial writes, preserved labels, identity/conflict checks, and resumable
per-item results. No FactGrid writer was started by the assistant.

Batch 121 reviewed the remaining 5,411 unprocessed tablets in the current
audited candidate pool and selected 5,410 for 5,410 P959 additions. Fresh
ownership and item API checks confirmed their P692 identities and missing
P959 values. One needs a project claim and is deferred from this ID-only
batch. Dry run and offline claim construction passed. At the final batch
120 run's measured pace, allow about 9 hours, plus API delays and
interruptions. This does not establish full BDTNS coverage: deferred
records and source records outside the candidate pool still need audit.

Use the preparation workspace launcher `outputs/run_batch_121.sh --write`.
