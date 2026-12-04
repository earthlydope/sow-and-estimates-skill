# Engagement types

Set `meta.type` to one of the keys below. It changes how the SOW states price and payment, and which checks apply.

| Key | Price mechanics | SOW must include | Main risk to you | Main risk to client |
|---|---|---|---|---|
| `fixed_price` | One price for defined scope; paid on milestones (percentages add to 100) | Acceptance criteria per deliverable; fixed volumes; change control; assumptions that, if false, reopen price | Under-estimation, vague scope | Paying for scope that was never needed |
| `time_and_materials` | Days used x sell rate; invoiced monthly | Rate table; time approval; forecast; notice to stop | Slow approvals, unbilled work | No ceiling on cost |
| `capped_tm` | T&M up to a ceiling | Cap amount; warning thresholds; what happens at the cap (scope trade-off, not free work) | Hitting the cap with work undone | Believing the cap guarantees completion |
| `managed_service` | Recurring fee for a defined service; setup one-off | Service description, hours of cover, severity levels, targets, exclusions, volumes and bands, service credits, review meetings, exit | Volume growth, unpriced on-call | Targets that sound strong but are not resourced |
| `staff_augmentation` | Rate per person per day or month | Roles, seniority, location, duration, notice, direction and supervision, replacements, leave | Bench and replacement cost | Paying for time not outcomes |
| `discovery` | Fixed time box, fixed or capped fee | Questions to answer, activities, outputs, decision at the end, what is out | Scope creep into build | Expecting a built product |
| `retainer` | Monthly capacity fee | Capacity, roll-over, request process, priority rules | Unused or over-used capacity | Losing unused hours |
| `outcome_based` | Base plus outcome payments | Outcome definition, baseline, measurement, data access, floor and cap, dispute process | Outcomes you do not control | Paying for outcomes that would have happened anyway |

## Pricing shape notes
- Mixed engagements are normal (fixed build + managed service + options). Model build tasks, `support` blocks, `non_labour` and `price_options` separately; the estimate shows each.
- State what is included in "the price" and over what period (for example "five years including build, cloud, licences and support"). A reader should never wonder.
- Options and later phases are priced separately and excluded from the headline total unless the client asks otherwise.
- Indexation, currency movement and vendor price rises: state the rule (fixed, or capped to a named index) rather than leaving silence.

## How to model each type in the engagement file

| Type | Put the priced work in | Deliverables needed |
|---|---|---|
| `fixed_price`, `discovery` | `workstreams` tasks; `milestones` adding to 100 | Yes, with acceptance criteria |
| `time_and_materials`, `capped_tm` | `workstreams` tasks as a forecast; `meta.cap` for capped | Recommended |
| `managed_service` | `support` blocks, plus tasks for any set-up or transition | Only for set-up or transition work |
| `staff_augmentation` | One task per person or role, `days` = billable days agreed (say the basis) | No |
| `retainer` | A `support` block giving the days bought each year; set `meta.recurring_label` (for example "Retained capacity") | No |
| `outcome_based` | Tasks for the base fee; outcome payments in `price_options` until the contract fixes them | Yes |

`support` blocks work in days a year: full-year days = `days_per_year` x (`hours_per_day` / `shift_hours`, rounded up) x `people_per_shift`. For 120 retained days a year use 120 days, 8 hours, 8-hour shift, 1 person.

## Terms each type adds (`type_terms`)
Give the agreed wording for each key. A missing one shows in orange in the SOW and is flagged by `check.py`. Never write these for the parties.

| Type | Keys |
|---|---|
| `time_and_materials` | `time_approval`, `forecast_reporting`, `notice_to_stop` |
| `capped_tm` | `time_approval`, `cap_warnings`, `at_the_cap` |
| `managed_service` | `service_description`, `volumes`, `service_credits`, `service_reviews` |
| `staff_augmentation` | `notice_period`, `direction`, `replacement`, `leave` |
| `discovery` | `questions`, `decision` |
| `retainer` | `capacity`, `roll_over`, `request_process` |
| `outcome_based` | `outcome`, `baseline`, `measurement`, `floor_and_cap`, `disputes` |
