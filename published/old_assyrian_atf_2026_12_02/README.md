# FactGrid Old Assyrian ATF API batches

The package contains the batch runner and Bash pilot launcher, the snapshot dry-run TSV, a wikitext and ATF payload ZIP, and a local HTML pilot. Keep the files together. Python 3.9 or later is sufficient.

| Snapshot outcome | Rows |
|---|---:|
| Draft candidates | 3,829 |
| Layout comparison, Q499899 | 1 |
| Item or edition review | 7,280 |
| Skipped | 2,122 |

The ledger covers 13,232 catalog rows and 12,927 distinct QIDs. It records the 32 repeated QIDs, the exact archive member and checksum, and the reason for each hold or skip. The candidate set requires a unique QID, matched catalog CDLI ID and ATF header, verified UTF-8 ATF bytes, a Native ATF status, numbered lines, and an identifiable CDLI source. Multi-component sources are held for item-level review. Each payload directory has `page.wiki`, `source.atf`, and `reading.txt`. The payloads use the QID-specific infobox and transcript markup confirmed from the live layout reference. Keep the ledger local because it contains review notes.

## Preflight the pilot

The pilot is **Q1359018**, Or 36, 396A.2. Workbook row 8 identifies CDLI **P361681** and OARE **80547963-f2a2-4d5d-9544-fc7ada60d3b2**. Its ATF cells match the archive in the live sheet. The earlier pilot Q1358936 and Q1372537 share CDLI P361098 in the workbook and are held for identity review.

In the workbook's `FG_OA` tab, A is the QID, F is the CDLI ID, H is the OARE ID, and J is the catalog key. The ledger holds 479 draft rows with shared IDs and one with multiple OARE values. All 3,829 remaining candidates have CDLI IDs. Of these, 3,741 have an OARE ID and 88 have a blank OARE cell. A blank field yields no proposed OARE statement.

Run the Bash launcher by absolute path from any directory, or run this from the package directory:

```sh
bash ./run_atf_pilot.sh
```

The launcher uses the same `FG_USER` and `FG_PASS` environment variables as batch 124. It prompts for any missing credential and keeps the password in memory. The direct Python runner also accepts `--bot-user` to override the username. It saves the reference wikitext and reports its live P251 statements. For a missing or exact-match page needing a link, it runs `action=parse` and checks the reading text and line breaks, the verbatim ATF, the item backlink, and the source URL. Inspect `checks/D-Q1359018-parsed.html` and compare the draft with `checks/D-Q499899-live.wiki`. The paired TSV records live state for completed checks, and JSONL records intermediate states and errors. A different existing page is held for edition comparison and a targeted revision-based diff where appropriate.

The authenticated pilot completed. FactGrid verified document revision 22066269, item revision 22066288, and matching P251, P692 and P1085 claims. Q499899 supplied the layout and remains the comparison record.

## Apply the approved pilot

The launcher defaults to a six-second minimum delay between writes. Set `AGREED_SECONDS` to a value from 5 through 8 to override it. Use write mode after reviewing the live preview, confirming the item identity and approving the edition.

```sh
bash ./run_atf_pilot.sh --write
```

The runner checks the item and document, creates a missing page with `createonly=1`, verifies the saved revision and content, and then adds missing P251, P692 and P1085 statements from the ledger. Each claim uses the current item revision and is re-read after saving. Matching claims are reused. Existing conflicting external IDs stop the item before any writes. An existing canonical URL with `#Transcript` counts as equivalent. Each write uses `assert=user` and `maxlag=5`. Redirects, existing pages with different wikitext, duplicate equivalent URLs, parser differences, and API failures stop an apply run. Review the error and honor any `Retry-After` before rerunning the same command. The runner starts from live state and can add a missing P251 after a successful page creation. Use one writer process at a time.

## Publish the remaining candidates

The full-list launcher processes the 3,828 remaining candidates in ledger order with one authenticated session. Each item receives a live check and a parser preview before any required edit. Use a single writer and the agreed FactGrid import pacing. The launcher waits six seconds between writes by default.

```sh
bash ./run_atf_batch.sh --write
```

With no arguments, the launcher runs a full read-only preflight. In write mode, a record that needs item review is logged and the runner continues to the next candidate. An API failure or failed verification after a write stops the run. After resolving an error and observing any Retry-After, rerun the same command. It skips matching payloads previously verified as complete and rechecks incomplete items against FactGrid before issuing any write.

Results go to `checks/full-apply.jsonl` and `checks/full-apply.tsv`. The final summary counts newly processed complete items, previously verified items, and items requiring review. A complete record has the verified document and P251 plus every supplied external ID. The snapshot ledger identifies held workbook rows and skipped records.

The preview compares ATF text after standardizing CRLF, CR and LF line endings. The source archive and checksum still preserve the exact original bytes. A preview content mismatch detected before a write goes to item review. A verification failure after a write stops the run.


## Completed import

The December 2, 2026 audit reconciled all 3,829 candidates, including the pilot. Each item has a verified document revision and one matching P251. CDLI identifiers were verified for all candidates and OARE identifiers for the 3,741 candidates with an OARE value supplied in the catalog.

The input ledger contains the published candidates and Q499899, the layout reference. The logs contain pilot and bulk checkpoints, revisions, claim GUIDs, and final results. Preview error messages retain the error description. Source text excerpts from diagnostic diffs and local workbook review notes are omitted. The ZIP contains the CDLI-derived ATF, reading display, and FactGrid wikitext for each ledger record. [CDLI terms of use](https://cdli.earth/terms-of-use)
