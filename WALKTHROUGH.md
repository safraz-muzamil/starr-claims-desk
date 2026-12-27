# Walkthrough and code reading guide

The portal describes a 20-minute walkthrough worth half the total score. Review the actual code and disclose the AI contribution described in README before making any personal declaration.

## A useful opening

A four-day turnaround could come from documents, missing information, queueing or the core system. Measure those separately. The pilot gives each officer a next check, a source page and an arithmetic trail. An analyst can compare policy versions without changing booked decisions.

## Follow one claim

1. **Open DEMO-101.** A printed ₹53,500 conflicts with ₹48,000 of lines. The customer should not be rejected on suspicion alone. Ask the evidence chat about a mismatch and open the bill.
2. **Recalculate it by hand.** Smart coverage ₹5 lakh allows ₹5,000 a day. Actual rent ₹8,000 gives 62.5%. Two room days become ₹10,000. Doctor fees ₹4,800 become ₹3,000. Pharmacy stays ₹27,200. The estimate is ₹40,200 and the decision is query. Verify the original figures before any release.
3. **Open DEMO-100.** Same-day cataract excludes the ₹500 kit and caps the remaining ₹80,000 at ₹30,000. The prior 20% share gives ₹24,000. The new 20 + 15 points cap at 30, leaving ₹21,000. No money is moved by replay.
4. **Open DEMO-102.** Unknown network is a missing input. Set non-network. Verify the 15% share. Review the new event.
5. **Use a training row for overrides.** Enter a reason, reopen Reviewed and inspect the original estimate and revised outcome. The demonstration is local. Actual uploaded review uses the sandbox write path.
6. **Run the integration check.** The generated scan exercises URL download, queued OCR, member lookup, fraud signals and the status contract. It performs no write to the insurer.

## Code reading order

- Start with test_claims.py and trace the December and January cases into rules.py. Predict each line before running it.
- Read scan.py and extract.py. Explain how source indices refer back to uploaded pages and where poor OCR can affect a number.
- Follow submit in api/index.py through workflow.process, store.save and the status branch. Distinguish processing failure from an insurance query.
- Read Core.call and Core.submit in core.py. Explain why a timeout is ambiguous, what can be retried and why the RequestId must stay stable.
- In public/app.js find priority, inspect, review, chat and operations. Identify which fields come from the server and which metrics are browser-local.
- Compare policy excerpts with public/policies.js. Explain why any AI explanation can be wrong without changing the arithmetic.

## Questions to answer in your own words

**What stays outside the LLM?** Date selection, eligibility, rupee arithmetic, caps, co-pay addition, quality signals, decisions and writes. The local model can explain a supplied clause. Its output is never executable.

**Why trust the amount?** Check a source, a specific clause, a line-level operation, and a final reconciliation. A suspicious amount remains provisional. There is no automatic payment.

**Why did six decisions differ?** The written API says reduced amounts are partial. Six reference cases call them approved. Ask underwriting to define any permitted tolerance before changing that logic.

**What still fails at scale?** The process-local worker can die, two instances can race, and the synthetic workbench has no authenticated shared team queue. Move to leased work, transactional reservations, role-based approval and an India-hosted audit ledger before a real pilot.

**What has actually been measured?** One hosted synthetic check and a local 20-claim benchmark with assumed prior cover. No production savings, hidden-set score or service-level guarantee has been established.
