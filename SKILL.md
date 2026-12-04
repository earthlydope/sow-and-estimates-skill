---
name: sow-and-estimates
description: Prepare Statements of Work (SOW) and effort and cost estimates for any kind of engagement, including fixed price, time and materials, capped time and materials, managed service and support, staff augmentation, discovery or proof of concept, retainer and outcome-based work, across software, data, cloud, AI, consulting and other professional services. Builds one engagement model that produces a matching estimate workbook (with formulas) and a Statement of Work document, checks them for gaps, unsupported numbers, inconsistencies and risky wording, and prices support rotas, cloud, licences and contingency transparently. Use this whenever someone asks for an SOW, statement of work, scope document, effort estimate, estimation sheet, pricing, resource plan, rate-card costing, support cost, onshore and offshore options, a price re-estimate or to make a quote leaner, or a review of an existing SOW or estimate, even if they do not use those exact words.
---

# SOW and Estimates

Turn a loosely described piece of work into two things that agree with each other: an **estimate** anyone can trace line by line, and a **Statement of Work** that promises exactly what was priced. The skill works for any engagement type; the type changes the pricing mechanics and clauses, not the method.

## The principles (learned the hard way, keep them)

1. **Never invent.** No assumed rates, dates, volumes, client facts or prices. If a value is missing, leave it marked "to confirm" (orange in the outputs) and ask. A plausible invented number is worse than a gap, because nobody checks it.
2. **Every number has a source and a date.** Rates name the rate card; cloud and licence prices link to the vendor calculator or price page with the date read; effort says why (basis).
3. **Everything promised is priced; everything priced is promised.** Each deliverable has effort; each effort line belongs to a deliverable; support, exit, warranty and training promised in words appear in the numbers.
4. **One model, two outputs.** The estimate and the SOW are generated from the same engagement file, so they cannot drift. Edit the file, regenerate; do not hand-edit numbers in one output.
5. **Keep internal and client material apart.** Cost rates and margin go only into a file named INTERNAL that the client never sees. Never place a cost or margin sheet in a client-facing workbook.
6. **Be honest about what is not met.** If a requirement cannot be met, say so and offer the nearest option; do not word around it.
7. **Keep it simple and plain.** Short sentences, the client's own terms, no repetition. A support price should be explainable as "this many shifts times this day rate". Prefer references (deliverable and requirement codes) over repeating text.
8. **People approve; the skill does not.** Prices, discounts, terms and signatures are decisions for named approvers. Never send, submit or sign anything; never copy a signature.

## Workflow

### 1. Understand the engagement
Read what exists first (client brief, RFP, emails, earlier estimates, rate card). Then ask only what is missing, using `references/intake.md`. Settle early: engagement type, currency and tax, the client's stated budget if any, who approves, the deadline, and whether delivery is onshore, offshore or both. Pick the type with `references/engagement-types.md`.

### 2. Create the engagement file
Copy `assets/engagement-template.json` to the working folder and fill it. Add the extra terms for the chosen type under `type_terms` (list in `references/engagement-types.md`). `assets/example-engagement.json` is a fully worked, **fictional** example. Leave unknown values as `null` or `""`; the tools will flag them. Run `python3 scripts/estimate.py --help` for the field reference.

### 3. Estimate
Use `references/estimation-methods.md`:
- Break work down in delivery order (mobilise, design, build, test, deploy, hypercare, run, exit).
- Give each task optimistic, likely and pessimistic days (or one likely figure with a written basis).
- Cover the work people forget: project management, architecture, testing, data migration, environments, security, documentation, training, handover.
- Price support from coverage, not from guesswork: hours a day × days a year ÷ shift length × people per shift (`references/non-labour-and-run.md`).
- Price cloud, licences, AI usage and third parties from linked, dated sources.
- Show contingency and its reason explicitly; never hide it inside task days.
- Add scenarios (for example onshore versus offshore, or leaner team) as separate calculations, not edits to the base case.

Then run:
```
python3 scripts/estimate.py engagement.json --out ./out            # client-safe workbook + summary
python3 scripts/estimate.py engagement.json --out ./out --internal # adds an INTERNAL cost and margin workbook
```

### 4. Write the SOW
Read `references/sow-structure.md`, then:
```
python3 scripts/sow.py engagement.json --out ./out/SOW.docx
```
The generated SOW is a strong first draft: refine the prose in the engagement file (background, descriptions, acceptance criteria) and regenerate. Legal terms (liability, IP, data protection, warranties, termination) are listed as items for the lawyers; do not write legal terms yourself.

### 5. Check
```
python3 scripts/check.py engagement.json                  # model gaps and inconsistencies
python3 scripts/check.py --doc out/SOW.docx engagement.json  # wording, placeholders, leaked internal terms
```
Work through `references/review-checklist.md`. Fix every HIGH finding or record why not.

### 6. Review with the person and iterate
Show the headline numbers first: total, by year, by phase, by role, support, non-labour, contingency, options, and the biggest risks. When asked to reduce price, use the levers in `references/estimation-methods.md` ("Making it leaner"): show what is removed and what risk it adds; never quietly shrink effort. Keep one current version of each file with a clean name; move old versions to an archive folder.

### 7. Hand over
Only after named approval: set `meta.status` to `final`, regenerate, rerun the checks, and deliver the SOW, the client workbook, the summary, the open-items list and (separately, clearly labelled) the INTERNAL workbook. State plainly anything still unconfirmed.

## Scripts (Python 3, no extra packages)

| Script | Purpose |
|---|---|
| `scripts/estimate.py` | Validate the engagement file; build the estimate workbook (formulas) and a summary; optional INTERNAL margin workbook and scenarios |
| `scripts/sow.py` | Build the SOW (.docx) from the same file; unknowns appear in orange as "to confirm" |
| `scripts/check.py` | Gaps, inconsistencies, unsupported prices, risky wording, placeholders and leaked internal terms |
| `scripts/_model.py`, `scripts/_ooxml.py` | Shared calculation and Office writers |

## References (read when needed)

| File | Read it when |
|---|---|
| `references/intake.md` | Starting: what to ask for each engagement type |
| `references/engagement-types.md` | Choosing the type and its pricing mechanics and clauses |
| `references/estimation-methods.md` | Estimating effort, contingency, AI-assisted delivery, making it leaner |
| `references/non-labour-and-run.md` | Support rotas, cloud, licences, AI usage, expenses, multi-year costs |
| `references/sow-structure.md` | Writing or reviewing the SOW |
| `references/estimate-structure.md` | What each workbook sheet shows |
| `references/review-checklist.md` | Before anything goes to anyone |

## Working with an existing SOW or estimate
Run `check.py --doc` on the document, extract its scope, deliverables, numbers and assumptions into an engagement file, recompute, and report differences (sums that do not add up, promises without cost, cost without promise) before changing anything. Do not alter a customer's own pricing template's layout or formulas; fill their cells and keep your calculation in a separate file.
