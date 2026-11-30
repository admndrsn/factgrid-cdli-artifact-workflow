# BDTNS batch 121 reconciled and batch 122 prepared

Batch 121 completed all 5,410 planned P959 additions, with 21,640
existing claims skipped. Terminal successes across the resumed runs
match the canonical results, with unique CDLI/QID identities and no
remaining errors. The resume dry run selects zero. The final run added
1,114 IDs in 1h59m57s.

Batch 122 revisits deferred candidates, allowing the established P131
research-project statements alongside P959 additions. The 10,000-item
ceiling, five-second write interval, serial writes, preserved labels,
identity/conflict checks and resumable per-item results remain in place.
No FactGrid writer was started by the assistant.

Batch 122 reviewed and selected 288 deferred tablets. Fresh ownership
and item API checks confirmed their P692 identities and missing P959
values, with no holds. It adds 288 P959 values plus 854 P131 claims for
the established research projects: 1,142 total additions. Dry run and
offline claim construction passed. Allow about 31 minutes at the final
batch 121 run's pace, plus API delays and interruptions.

A fresh index check of the original 61,200 missing-P959 matches finds
60,323 now carrying the expected ID and 877 still missing it. Batch 122
addresses 288 of those 877; the other 589 remain outside this batch and
require further audit. This is not a full-source coverage certification.

Use the preparation workspace launcher `outputs/run_batch_122.sh --write`.
