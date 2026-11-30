# BDTNS batch 122 reconciled and batch 123 prepared

Batch 122 completed all 288 items, adding 288 P959 values and 854 P131
research-project claims in 30m45s. Terminal successes match the canonical
results and expected per-item addition counts, with unique CDLI/QID
identities and no remaining errors. The resume dry run selects zero.

Batch 123 audits matches outside the prior tablet-only selection. It
retains the 10,000-item ceiling, five-second write interval, serial
writes, preserved labels, identity/conflict checks and resumable per-item
results. No FactGrid writer was started by the assistant.

Batch 123 reviewed and selected 578 items for 578 P959 additions and
35 P131 project claims, with no holds. Object types are 399 tablet &
envelope, 128 tag, 16 sealing, 14 Cylinder seal, 12 bulla, four envelope,
two unspecified, one jar, one Weight and one prism. These are source
classifications only: this batch does not change artifact-type claims.
Fresh ownership and item API checks confirmed P692 identities and missing
P959 values. Dry run and offline claim construction passed. Allow about
62 minutes at batch 122's pace, plus delays and interruptions.

The other 11 matches have no corresponding artifact rows in the staged
input pool and have not been selected in prior BDTNS batches. They remain
in batch_123_bdtns_remaining_audit.csv for separate source reconstruction.
Full-source coverage has not been certified.

Use the preparation workspace launcher `outputs/run_batch_123.sh --write`.
