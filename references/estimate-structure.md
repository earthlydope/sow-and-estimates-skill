# Estimate workbook structure

| Sheet | Shows | Reader question |
|---|---|---|
| Summary | Headline totals, tax, budget comparison, effort by workstream, what is still to confirm | "What does it cost and why?" |
| Effort | Every task: workstream, deliverable, role, O/M/P, expected days, rate, cost (formulas), basis | "Where do the days come from?" |
| Roles | Days and value by role, with seniority and location | "Who is on it?" |
| Support | Cover arithmetic per support block | "How was support priced?" |
| Other costs | Cloud, licences, AI usage, third party, expenses with source, date, years | "Show me the source" |
| Years | Year 0 and Years 1..N by cost type | "What do we pay when?" |
| Options | Optional items, outside the headline total | "What else could we buy?" |
| Scenarios | Base against each scenario, with difference | "What if we go offshore or leaner?" |
| Assumptions | Assumptions, dependencies, exclusions, open items | "What is this based on?" |
| Risks | Risks with likelihood, impact, mitigation, owner | "What could change it?" |
| Sources | Rate and price sources with dates | "Can I verify it?" |

`--internal` adds a separate workbook named `... (INTERNAL).xlsx` with cost rates, cost and margin. It is never sent to the client.

## Rules
- Formulas for derived values, so a reviewer can change an input and see the effect. Missing inputs stay blank and orange; totals then show what is known and the summary says what is missing.
- If the client supplies a pricing template, do not alter its layout or formulas: fill its cells from this model and keep the model as the working paper.
- Money is shown excluding tax unless stated; tax is a separate line.
