# Estimation methods

## 1. Choose a method (often combine two)
| Method | Use when | Note |
|---|---|---|
| Bottom-up work breakdown | Scope is reasonably defined | Primary method; traceable |
| Three-point (PERT) | Uncertainty matters | Expected = (O + 4M + P) / 6; spread = (P − O) / 6 |
| Analogous | A similar past project exists with actuals | State which project and adjust openly |
| Parametric | Repeating units (per integration, report, user group, data feed) | Calibrate the unit rate from evidence |
| T-shirt sizing | Early discovery only | Never turn sizes into a fixed price without breakdown |

Cross-check the bottom-up total against one other method. If they differ by more than about 25 %, find out why before quoting.

## 2. Work breakdown in delivery order
Mobilisation → discovery and design → environments and platform → build by deliverable (data, integration, application, analytics, AI) → testing (unit, integration, performance, security, accessibility, user acceptance) → data migration → training and change → deployment → hypercare → run and support → exit and handover.

Often forgotten: project management and governance, architecture, security reviews and penetration test, test data, environments and CI/CD, documentation, knowledge transfer, client meetings, defect fixing, releases during warranty.

## 3. Effort rules
- One task, one role, one deliverable. If a task needs two roles, split it.
- Write the basis for each figure ("6 integrations × 4 days, similar to project X"). A figure without a basis is a guess.
- Use whole or half days; false precision misleads.
- Check loading: add up days per role per month; one person cannot exceed available days (use the client's or your calendar; holidays and sickness are real). Flag peaks.
- Include ramp-up and context-switching for part-time roles.

## 4. Contingency and risk
- Show it as its own line with the reason; never hide it in task days.
- Options: a percentage (state it), or a statistical buffer from three-point spread (`method: "pert_sd"`, z ≈ 1.04 for about 85 % confidence, 1.28 for about 90 %), assuming independent tasks. Write `z` in the engagement file; it is a choice for the approver.
- Fixed price needs contingency or a stated reason for none. T&M shows a forecast range instead.
- Specific risks with a known cost can be priced as separate lines or options.

## 5. AI-assisted delivery
If the team will use AI tools: state it, keep estimates honest (no blanket productivity discount; apply a saving only to tasks where there is evidence, and record it as an assumption), and include tool and token costs as `ai_usage` non-labour lines with a source. Review, testing and security effort does not shrink just because code is generated faster.

## 6. Making it leaner (when asked to reduce price)
Offer levers, each with saving and risk, and keep the original scenario for comparison:
1. Reduce or defer scope (move to options or a later phase).
2. Reduce seniority mix or rebalance roles (keep review capacity).
3. Smaller team over the same duration (check skill coverage and single points of failure).
4. Location mix (onshore/offshore) where permitted; show as a separate scenario.
5. Cut parallel streams; sequence work.
6. Optimise cloud and licences (reservations, smaller tiers, fewer named users) with new sources.
7. Change service levels (hours of cover, targets).
Never quietly cut testing, security or handover. Record every change and who approved it.

## 7. Sanity checks
- Compare with the client's stated budget; explain a large gap or offer a leaner option.
- Build to run ratio; PM share (commonly 8–15 % of build, adjust to context); test share.
- Day rate × days totals reconcile to role and phase summaries.
- Price per outcome or per user, if the client will think that way.
