# BDTNS batch 123 reconciled and batch 124 prepared

Batch 123 completed all 578 items, adding 578 P959 values and 35 P131
research-project claims in 57m26s. Terminal successes match the canonical
results and expected per-item addition counts, with unique CDLI/QID
identities and no remaining errors. The resume dry run selects zero.

The final 11 candidate matches lack artifact rows in the staged pool;
the inspected CDLI ZIP also lacks P330624. Cleanup preparation therefore
uses only the explicit saved BDTNS-CDLI crosswalk and fresh FactGrid
identity/ownership checks. Minimal artifact rows carry no inferred
artifact metadata. Existing labels and descriptions are preserved.
No FactGrid writer was started by the assistant.

All 11 matches passed fresh P692/P959 ownership checks and item API review.
Batch 124 adds 11 P959 values and 13 established P131 project claims, with
no holds. Dry run and offline claim construction passed. Allow about
two minutes, plus API delays. A targeted ownership query independently
confirmed the same identities and absence of the planned P959 values.

These are the final missing IDs from the original audited gap pool.
Full-source coverage still requires a broader reconciliation after writing.
Use the preparation workspace launcher `outputs/run_batch_124.sh --write`.
