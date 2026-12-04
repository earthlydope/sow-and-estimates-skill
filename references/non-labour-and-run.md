# Support, cloud, licences and other costs

## 1. Support cover: keep the arithmetic visible
Shifts per year = days per year × ceil(hours per day ÷ shift length) × people per shift.
Example arithmetic: 24 hours, 8-hour shifts, 1 person, 365 days = 3 × 365 = 1,095 shifts.
Cost = shifts × role day rate (if one shift is billed as one day; state it, and set `day_multiplier` for night or weekend uplift only if the rate card or client says so).

Also price separately, if promised: third line on call (days or standby fee), service manager, maintenance and patching, monitoring tooling, service desk licences (named users: count every person who logs in), phone numbers, setup fees. If something is promised "at no extra charge", say so and make sure it is still resourced.

**Staffing reality check.** The people needed to cover the shifts = shifts ÷ working shifts per person per year (after leave, sickness and training). Use the organisation's real figure; if none is given, ask. A 24 × 7 cover with one person per shift usually needs five or more people.

## 2. Cloud costs
- Use the provider's official pricing calculator, save a shareable link, and record the date, region, currency, reservation or savings plan choice and every assumption (size, hours, storage, traffic).
- Include non-production environments, the standby or disaster-recovery region, monitoring and egress.
- Mark list prices as list prices; say whether they are pass-through (billed at cost) or marked up, and whether there is a cap.
- Re-check prices before final; a calculator link older than 90 days should be re-read.

## 3. Licences and third parties
- Vendor price page or written quote, with date; number of users and growth assumption (if growth is assumed, say where it comes from).
- Billing frequency, minimum quantities, setup fees, renewal uplifts.
- If a licence can be avoided by design, show the trade-off rather than just removing the line.
- Subcontractor quotes: name, date, validity, what is excluded.

## 4. Other lines to consider
Travel and expenses (included or billed at cost, with a cap); hardware; security testing and certifications; accessibility audit; training material; data purchases; insurance changes required by the contract; social value or sustainability commitments; platform or marketplace fees charged to the winner.

## 5. Multi-year view
Year 0 (build, one-off) plus Years 1..N. Show: build, run (cloud, licences), support, options, tax (if shown). State fixed-price or indexation rule. Part years: state the fraction used for year 1 (for example support from go-live week).
