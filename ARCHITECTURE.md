# Starr Health · Decision support and rollout

## Start with the four-day delay

The baseline covers elapsed time. We do not know what fraction is spent reading, waiting for a missing page, rechecking a calculation or waiting for a system response. Before changing staffing or setting automation targets, observe five officers and sample the last 100 closed cases across product, amount and outcome. Record arrival, first touch, missing-document requests, responses, decision, submission and core confirmation. Report time on task separately from time in queue. Compare median and p90 by plan and complexity.

At 40,000 claims a month and 10–40 pages each, monthly volume is 400,000–1,600,000 pages. One minute saved per claim would release about 667 staff hours per month. This is a sensitivity estimate. Validate it with observed active handling time and include any rework.

The first screen answers which claim needs a human and what to check. Evidence alerts come first, then cases waiting at least 72 hours, missing information and standard reviews. Waiting time orders each group. The 72-hour trigger is an internal pilot assumption. A supervisor must watch the ageing queue separately to prevent starvation during an alert surge. A flag is grounds to investigate, never proof of intent.

## System boundaries

```mermaid
flowchart TD
  A[Officer upload] --> Q[Job key and queue]
  B[Evaluation POST] --> Q
  Q --> C[Fetch and classify pages]
  Q --> D[SOAP Login and GetPolicy]
  C --> E[Extract fields and line items]
  D --> F[Check identity and dates]
  E --> F
  F --> G[Compare invoices and totals]
  G --> H[Select rules by admission]
  H --> I[Calculate payment and reasons]
  I --> J[Private records and events]
  J --> K[Evaluation status GET]
  J --> L[Officer review and evidence]
  M[Policy excerpts] --> N[Optional local LLM]
  I --> N
  N --> L
  L --> O[Log officer decision]
  O --> P[SubmitClaimDecision]
  P --> R[GetClaimStatus]
  R --> J
```

- **api/index.py** checks the flag and contract, stores the queue record and returns a random status link. The evaluator receives only the contract fields. The browser uses separate review routes.
- **workflow.py** overlaps read-only policy retrieval with downloads. Direct public HTTPS addresses are resolved and checked. The TLS connection uses the validated address and original host. A bounded worker serialises OCR within each instance. A deployment can have several instances.
- **demo_scans.py** renders the seven fictional examples as image-only PDFs. The same JPEGs appear inline. **demo_ocr.py** holds precomputed Tesseract output and template row positions for fast demos. Only these fixed examples have public PDF routes. No handler reads uploaded files by claim ID.
- **scan.py** uses PDF text where available, otherwise deskews scans by row contrast and runs Tesseract locally. When a scanned PDF bill fails reconciliation, retry at 2000 and 2200 pixels. Accept a single changed amount only with matching labels, matching new amounts, unchanged printed total and balanced arithmetic. Retain the first reading and log a recheck. Correlated OCR errors remain possible. **extract.py** classifies pages by their contents. It keeps the printed total and recalculated line sum separately. The first bill and discharge pages are the primary sources. Distinct multi-page invoices require manual verification.
- **rules.py** takes facts and returns an immutable-by-convention recommendation. It reads no network or clock. The comparison panel calls the same function twice with an explicit rule selector. The normal API chooses by admission only.
- **public/app.js** renders escaped text, links fields to source transcripts and shows the current upload where available. Claim chat retrieves lines only from the selected case plus the relevant plan. The separate local model sees policy excerpts and rule-generated facts. Its selected clause is advisory. The original policy excerpt and deterministic evidence appear together. The calculator and submit route never consume its text.
- **core.py** sends SOAP 1.1, renews the session before five minutes or 25 calls, and retries transient busy, session and transport failures. A submission uses the job key as RequestId. An uncertain response keeps the same intended payload for a retry. Reconciliation compares reference, amount and status. A mismatch stays unconfirmed.

## Data model

| Entity | Key | Stored evidence and relationship |
| --- | --- | --- |
| Job | random 128-bit UUID | Claim ID, policy number, state, step, time, pages, input facts and decision |
| Page | job + file index + page | Classified OCR transcript. A field points back to its page index |
| Invoice index | digest of bill number or normalised text | First observed claim ID. Repeated pages inside the same claim are distinct from reuse across claims |
| Policy snapshot | job | Product, date of birth or age, first start, coverage, network and version |
| Calculation | job | Per-line amount, allowed value, clause, ratio, caps, share, recommendation, replay and signals |
| Review and audit | job + ordered events | Timestamp, reason, proposed decision, pending payload, core receipt and final outcome |

Local execution uses SQLite. The deployed sandbox uses a private Mumbai Blob store and an instance-local SQLite cache. The browser keeps synthetic upload copies in session storage when quota permits and saves a list of random job keys and training rows. A job key is a bearer capability. The demo has no production authentication. On Vercel the first status read starts the queued job. Each poll waits up to four seconds for the worker. While queued or processing, the record contains private inputs for recovery, removed from the final record. A 115-second lease reduces duplicate processing but is not atomic across instances. Abandoned records require a retention policy. The background executor and locks are process-local. Blob persistence alone cannot guarantee a worker survives termination. Replace this mechanism before handling real claims with a durable queue, leases, dead-letter handling, a transactional unique invoice index and a submission outbox. Enforce one active review per claim revision across all officers. Treat retrying a job and re-uploading the same claim as distinct until that constraint exists.

## Policy and ambiguity register

1. Choose the policy at admission. Entry dates, processing dates and release dates cannot move the cutoff. A missing date sends the case to review.
2. Determine age from date of birth when available. Admission proxies for illness onset in the pilot. Confirm onset if a case is near the initial wait. Accidents bypass only the initial 30-day wait. Specific conditions use two calendar years of continuous cover.
3. Mark a post-cutoff case day-care on either explicit summary wording or equal dates. The client identification condition controls classification. The missing historical Annexure II and unlisted same-day procedures need underwriting guidance. Historical same-day ambiguity is referred.
4. Apply exclusions regardless of stay type. For a regular stay, pay the lesser of eligible and actual rent and scale only linked professional, nursing and theatre lines. Keep pharmacy, implants, eligible consumables and diagnostics intact. One room category is assumed. Round linked rupee lines to nearest integer with ties to even.
5. Cap cataract by eye, then by sum insured. No annual utilisation balance is provided. Apply the sum of plan and dated network percentages once, capped at 30%. Require network confirmation when it affects the decision. The sandbox lacks an authoritative hospital directory.
6. Missing evidence or quality signals produce query with a provisional calculation. Otherwise zero gives reject, less than billed gives partial, and full gives approve. The six conflicted gold labels are retained in the evaluation report.
7. Never let a hospital note issue instructions to the model, change a rule or invoke SOAP. OCR is untrusted evidence. Human overrides require reasons.

## Five-officer rollout

| Stage | Responsible people and scope | Proposed exit criteria |
| --- | --- | --- |
| Baseline | Four claims officers plus one senior reviewer trace 100 closed cases and adjudicate disputed labels | Operations and underwriting agree on definitions and a signed reference set |
| Shadow | All five compare recommendations on 200 stratified claims without core writes. Senior reviewer adjudicates disagreements blind | At least 98% correct critical fields, 95% exact rupee amounts and 100% escalation of seeded critical discrepancies |
| Assisted | Four officers review a capped daily cohort. Senior officer checks all overrides, high-value exceptions and 10% of standard reviews | No unreconciled writes, no duplicate submissions, at least 25% reduction in median active handling time, no increase in confirmed underpayments |
| Expand | Operations compares similar untreated cases and grows volume in steps | Median receipt-to-confirmation under 48 hours, p90 under 96 hours and stable weekly quality across all plans |

Targets are proposed gates. The synthetic pack does not establish production performance. Track re-open rate, alert precision and recall, changes in both directions, ₹ error, cost per completed claim and queue age per stage. Audit false negatives by randomly sampling unflagged claims. Never report all deductions as fraud prevented.

**Change and rollback.** Deploy the two versions together. For the pilot, compute the version only after extracting the admission, save that version with the recommendation and leave already confirmed rows untouched. The policy preview never writes. On a real upgrade, drain old workers, route remaining jobs through the dated selector and compare before/after on both sides of midnight. Require a fresh review after an admission correction. On a wrong-date payment, duplicate write, residency incident or reconciliation failure, pause submissions, reconcile outstanding request IDs, restore the last verified release for legacy cases and send affected new claims to manual review. Applying legacy rates to new admissions would be unsafe.

## Residency and operational risks

The public demonstration accepts synthetic material only. Compute and private storage are configured for Mumbai. The mock core is external. Global edge routing, provider logs, client devices and any upstream URLs have not been certified as India-only. Production requires an India-hosted private ingress, India-only workers, policy service, object storage, database, keys, logs, backups and recovery, plus approved India workstations and locally mirrored model files. Verify vendors and egress before any real data enters. Disable the evaluation hook and public routes, require role-based sign-in, least privilege, audit identity, encryption, deletion schedules and tested recovery. Keep patient text, URLs and identifiers out of telemetry.

A single observed 31.42-second job is insufficient for sizing. At a uniform 40,000 claims per 22 eight-hour days, arrival averages about 0.063 claims per second. At that observed duration about two jobs would be in flight on average. Measure real page counts, peak arrivals and p95 OCR and SOAP delays before deciding worker counts. Use backpressure and a SOAP concurrency budget agreed with the insurer.
