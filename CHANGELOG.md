# Release notes

## 1.4.1 · 28 December 2026 · Browser inference

The full-text selection prompt timed out in a clean browser. Limit the input to the claim issue and short policy excerpts. Keep the complete text and citations in the review pane.

## 1.4 · 28 December 2026 · OCR and review follow-up

- Handle a currency separator misread as a hyphen on an ID card and compare zero with O in names while retaining the source spelling.
- Move quantised inference into a browser worker to keep the review controls responsive. Display applicable evidence immediately, with a two-minute fallback.
- Restore uploaded originals on same-tab reload within browser quota. Added local pack verification and further fraud and day-care tests.

## 1.3 · 28 December 2026 · Post-deadline verification

- One hosted check stopped polling while the job still showed processing. On Vercel the first poll now starts queued work and polls wait up to four seconds to keep the worker active. Pending inputs are stored privately until completion. A stalled lease can be retried after 115 seconds.
- A sandbox receipt had DECIDED on read-back but did not reconcile. Check final status, reference and amount separately from the submission acknowledgement. Log both status values and expose pending confirmations.
- Added five sequential live checks, officer-entered identity with old and new values, day-first dates, explicit hospital network labels and a constrained clause selector to reduce unsupported citations.

## 1.2 · 27 December 2026 · Source documents

- Added seven synthetic scanned PDFs, matching inline previews, OCR transcripts and highlighted rows so officers can trace each figure to the page.
- Added two higher-resolution OCR checks for scanned PDF invoices with mismatched totals. Keep the first reading in the transcript when a single amount is corrected. Preserve unresolved differences for review.

## 1.1 · 27 December 2026 · FDE pilot

Starr approved a day-care exemption and a network incentive for its next policy year. The release date and the effective date differ.

- Admissions from 1 January 2027 use the new policy. Earlier admissions keep the previous room and cost-sharing logic even when processed or retried in January.
- Same-day dates or a discharge summary marked day care or day-care bypass §4.1 and §4.2. Waiting periods, exclusions, per-eye cataract limits and co-pay survive.
- Outside the network add 15 percentage points to the plan rate and cap the sum at 30%. Unknown network status triggers review when relevant.
- The officer sees the type, dated rules, both simulated amounts and the reason. Only the claim_type field was added to the hook result.
- Added nine boundary and impact scenarios, a synthetic public integration check and an audit summary. See README for measured results.
