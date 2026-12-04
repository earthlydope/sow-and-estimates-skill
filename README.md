# SOW and Estimates (Claude skill)

Prepare Statements of Work and effort and cost estimates for any kind of engagement: fixed price, time and materials (capped or not), managed service, staff augmentation, discovery, retainer and outcome based.

One engagement file produces a matching estimate workbook (with formulas), a Statement of Work (Word) and a list of gaps and risky wording.

## Rules the skill keeps
- It does not invent rates, dates, volumes or prices. Missing values show as "to confirm".
- Cost rates and margin go only into a separate workbook marked INTERNAL.
- Legal terms are listed for a lawyer, not drafted.
- It never sends, submits or signs anything.

## Quick start
Needs Python 3. No extra packages.

```bash
python3 scripts/estimate.py assets/example-engagement.json --out out --internal
```

```bash
python3 scripts/sow.py assets/example-engagement.json --out out/SOW.docx
```

```bash
python3 scripts/check.py assets/example-engagement.json --doc out/SOW.docx
```

Start your own engagement from `assets/engagement-template.json`. Keep real engagement files and outputs out of this repository.

## Contents
| Folder | What is in it |
|---|---|
| `SKILL.md` | The instructions Claude follows |
| `references/` | Intake questions, engagement types, estimating methods, SOW and workbook structure, review checklist |
| `scripts/` | Build the estimate and the SOW, and check them |
| `assets/` | Blank template and a worked example. All names, rates and prices in the example are fictional |

## Status
Tested on made-up engagements. Sample SOWs open in Microsoft Word. Spreadsheet formulas were recalculated with a separate test script; the workbooks have not yet been checked in Microsoft Excel.
