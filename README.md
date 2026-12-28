# Starr Claims Desk

[Open the officer workbench](https://starr-claims-desk-safraz.vercel.app/) · [Run a live integration check](https://starr-claims-desk-safraz.vercel.app/check.html) · [Architecture and pilot](ARCHITECTURE.md) · [Release notes](CHANGELOG.md)

**Which claim needs attention next, and what evidence will resolve it?** This pilot orders work by discrepancies, waiting time and missing information. The officer can trace each charge back to a page, see how policy rules changed it, then confirm or override the recommendation.

Only synthetic documents belong in this public sandbox. Test login is unnecessary. No production account, money transfer or real patient data is involved.

## Five-minute review

1. Open **Rohan Ali**. The printed bill is ₹53,500 and the lines add to ₹48,000. Open the bill, then choose **Ask this claim → Any mismatch?** The ₹40,200 estimate remains provisional. A query holds the case for investigation.
2. Open **Meera Das**. The admission and discharge dates match. The Senior cataract ceiling reduces the eligible amount to ₹30,000. The combined 35% share stops at 30%, leaving ₹21,000. Compare the earlier ₹24,000 in Policy replay.
3. Open **Anya Bose**. Resolve the unknown network as non-network. Her ₹16,400 becomes ₹13,940. Change the selection back to compare.
4. In a DEMO row, enter a reason and change a recommendation. Reopen it in Reviewed to inspect the history. Demo decisions stay in browser storage. Uploads use the sandbox core for final submission.
5. Open **Operations** for queue age, overrides and a comparison of policy versions. The difference in projected payments is a scenario result, not booked savings.
6. Run the integration check above. It generates a two-page raster PDF, calls the real evaluation endpoint, polls it, and reports extraction and lookup events without submitting a decision.

Each of the seven fictional cases has a two-page image-only PDF. Open **Evidence** to compare the bill and discharge summary with the OCR transcript. Clicking a field or bill line highlights its row using template coordinates. Receipt times are simulated. Run `python3 demo_scans.py` to regenerate the OCR cache used by the parser and rules. The tests read the pixels again and check the cache, fields and calculations. Uploaded files use live OCR or embedded text and page-level links. Original uploads are available while reviewing the claim. Same-tab reload recovery depends on browser storage quota.

A fresh offline pass through all 286 pages of the 60 supplied cases identified one false invoice discrepancy from a misread digit. Two higher-resolution OCR passes corrected it while retaining both other invoice discrepancies. Only 20 claims have gold labels.

 New claim accepts synthetic PDF, PNG and JPEG files with a combined size up to 3 MB. Use the matching policy number from the supplied index. The evaluator accepts direct HTTPS file URLs, with separate limits described below.

## Verification update · 28 December

The 27 December submission window has ended. This revision adds `test_release.py` and a sequential five-case test on the integration page. On Vercel keep polling the status URL to advance queued work. Only use fictional material. Pending inputs may remain in private storage if a client abandons a job. Pre-2027 claims return inpatient for compatibility. An explicit hospital network label on the invoice is used if no network choice is supplied. The test hook boolean always wins. Officer IDs are self-reported in the pilot.

**Reproduce the pack audit** with `python3 verify_pack.py /path/to/extracted/pack` after setup. It verifies excerpts against the policy PDFs, runs the upload handler with an isolated shared invoice index and a stubbed tenure lookup, and then runs the labelled evaluation from the original files. It never sends the supplied files to Vercel. For the offline score, Paid API fees are zero and turnaround excludes the network. On 28 December a local pass reached review for 60/60 jobs with 286 classified pages and 609 item rows. Five sequential public test-hook cases also finished, including a two-JPEG case. They intentionally use different fictional names from the mock member, so all five required review. They validate plumbing and schema, not hidden-set accuracy.

## Setup

Python 3.12 is recommended. Run from the repository root.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
# Set CORE_PASSWORD in .env from the assignment sandbox instructions
set -a
. ./.env
set +a
python api/index.py
```

Open http://127.0.0.1:8000. Use the hosted HTTPS site for the integration check because the URL downloader blocks loopback addresses. The ID-only fallback issues a query if the core cannot verify coverage. To run OCR offline, place Tesseract's English fast eng.traineddata in the project root or point TESSDATA_PREFIX at its directory. Otherwise the first scan downloads the hash-checked English weights from the Tesseract project. Browser AI is optional for viewing the evidence and runs on request.

| Setting | Purpose |
| --- | --- |
| ENABLE_EVAL | Set to 1 for assessment. The test endpoints default to disabled. |
| CORE_USER / CORE_PASSWORD / CORE_URL | SOAP sandbox credentials and endpoint. Inject the password through the host, never through Git. |
| CLAIMS_DB | Local SQLite cache path. Use a writable directory. |
| BLOB_STORE_ID | Private Vercel Blob store with workload identity. In the hosted pilot this store is in Mumbai. |
| BLOB_READ_WRITE_TOKEN | Alternative server-side credential. Leave blank when using workload identity. |

**Hosting.** The Vercel Hobby project uses the deployment mirror starr-claims-desk-safraz. Import as a Python function plus static public assets, configure production variables, connect a dedicated private Mumbai Blob store and deploy main. Compute is pinned to bom1. Free-tier capacity and external sandbox availability are dependencies. No paid model API is required.

## Evaluation contract

```sh
curl -X POST https://starr-claims-desk-safraz.vercel.app/api/eval/claims \
  -H 'Content-Type: application/json' \
  -d '{"claim_id":"DEMO-CHECK","policy_number":"STH2400074","network":true,"files":["https://starr-claims-desk-safraz.vercel.app/api/sample.pdf"]}'
```

GET the returned status_url until queued or processing becomes ready or failed. The result contains decision, payable_amount, fields, fraud_flags and claim_type. Claim type is inpatient or daycare. A query may have an estimated payable amount. A processing failure is distinct from rejection. The evaluation route never submits a decision to SOAP.

Direct URLs require public HTTPS on port 443 without redirects, up to 40 files, 10 MB per download and 50 pages per PDF. Untrusted input never supplies a policy rule or an executable instruction. Keep status links private.

## Reproduce the numbers

```sh
python -m unittest discover -v
python test_claims.py
# Optional view smoke test with Node 18+
node test_ui.cjs
python evaluate.py /path/to/unzipped_pack
```

The last command reads the original pack locally. The answer key is used only for scoring. Do not publish the pack. The offline benchmark uses the plan, date of birth and sum insured read from the ID, assumes established continuous cover since 2000 and in-network treatment. It isolates OCR, extraction and rules from the remote sandbox. It cannot assess live policy lookups, short waits, hidden cases or historical duplicates.

| Offline gold metric | Previous rules | Dated rules |
| --- | ---: | ---: |
| Exact fields | 99/100 | 99/100 |
| Exact amount | 20/20 | 20/20 |
| Mean absolute payment error | ₹0 | ₹0 |
| Exact label under the written contract | 14/20 | 14/20 |

Every gold admission is in 2026, so both columns use the same legacy calculation. The field score treats each of five single-valued fields as one prediction per claim. Micro-F1 is 0.99 under that convention. One engineering finding was that rounding only the subtotal missed two amounts by ₹1. Rounding linked lines individually resolved both.

**Two open conflicts.** Six gold rows label a reduced payment approve. We kept the written full-payment condition and reported the discrepancy. CLM016 prints an impossible discharge date, while the answer key supplies a later date. The application preserves the observed date and flags it. For a mismatched invoice the field total uses the reconciled line sum, and the workbench shows the printed value separately. No rejected claim exists in the supplied gold set.

### January change evaluation

Nine authored fixtures use the same calculation with the legacy branch forced for the first column, then the actual admission-date selector for the second. The expected pair of amount and type matched in **1/9 before and 9/9 after**. The December case is a control. All values are rupees. Same-day and explicit day-care examples deliberately include a room rate to exercise the exemption.

| Case | Before | After | Actual type |
| --- | ---: | ---: | --- |
| Senior outside network, 31 Dec admission | 40,000 | 40,000 | inpatient |
| Senior outside network, 1 Jan admission | 40,000 | 35,000 | inpatient |
| Smart outside network at 61 | 45,000 | 37,500 | inpatient |
| Smart outside network at 60 | 50,000 | 42,500 | inpatient |
| Family outside network | 50,000 | 42,500 | inpatient |
| Same-day dialysis plus excluded gloves | 10,000 | 20,000 | daycare |
| Explicit day-care chemotherapy | 15,000 | 30,000 | daycare |
| Same-day Senior cataract outside network | 24,000 | 21,000 | daycare |
| Smart day-care at 61 outside network | 45,000 | 37,500 | daycare |

The 27 December local suite passed 24 tests (12 core cases, 9 integration and edge tests, and 3 scan tests) including retries, expiry, duplicate invoices, age boundaries, exclusions, waits and the hook result shape. A fresh offline run averaged 851.81 ms for reading and OCR, 0.288 ms for extraction and 0.082 ms for rules per claim on the development Mac. A live generated-scan run took 31.42 seconds in the worker, including core lookup. It returned ₹40,200, query, name_age_mismatch and total_mismatch. This is one observation, not a latency percentile. Paid inference API fees were ₹0. Compute, network, staff time and future hosting costs are unmeasured.

## Feature status and limits

| Area | Pilot status |
| --- | --- |
| Discovery and rollout | See ARCHITECTURE.md for proposed targets, trade-offs and five-officer rollout. |
| Ingestion | Queued English OCR and text PDFs, classification, source transcripts, multi-file progress and network retries. Template-dependent. Poor handwriting, Hindi and arbitrary layouts are not validated. |
| Adjudication | Dated, per-line calculations and clause excerpts. Ask this claim can run on-device clause selection in a worker. The screen shows policy text while it loads and times out after two minutes. Model compatibility, download and device memory affect availability. The fallback shows policy text. |
| Quality | Cross-claim invoice fingerprint plus date, identity and total checks. Closely similar names and OCR errors need human review. |
| Workbench | Evidence chat, overrides, source links, local queue and operational metrics. Demo rows persist per browser. Reopened uploads retain transcripts. Same-tab recovery uses session storage when space permits. |
| SOAP | Login and policy read exercised live. Submit and reconciliation implemented with mocked retry tests. A separate synthetic live query reached DECIDED but initially failed reconciliation. The revised live test returned RECORDED, then DECIDED with the same reference and ₹42,200. Session expiry and retry faults were injected locally. |
| Change | Dated release, simulations, tests and changelog. |
| Audit | Timestamped workflow actions. Production identity, tamper-evident retention and distributed transactional locks remain open. |

## AI usage log

- Brief and policy review. The candidate set the priorities of turnaround, operating cost, fraud control and a zero-cost demo. OpenAI Codex analysed the brief, compared it with the pack and surfaced conflicting labels.
- Implementation. Codex generated substantial application code, extraction and rule logic, tests, documentation and deployment configuration, and operated GitHub and Vercel. The candidate must review the code and explain the decisions personally.
- Validation. Codex ran local OCR and payment comparisons, unit tests and synthetic live checks including a sandbox decision and status reconciliation. No hidden-set results are claimed.
- Runtime. Tesseract performs OCR. A browser language model or a locally executed quantised Qwen model can select the relevant clause from a shortlist, with its original text and the deterministic reason displayed together. The evidence search works independently. Neither model can set a payable, suppress an alert, submit a decision or alter a policy.

See [walkthrough notes](WALKTHROUGH.md) for a code reading guide.
