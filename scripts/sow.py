#!/usr/bin/env python3
"""Build a Statement of Work (.docx) from an engagement file. The figures come from the same calculation as the estimate.

  python3 sow.py engagement.json --out out/SOW.docx

Missing facts are shown in orange as [To confirm: ...]. Cost rates and internal notes are never written. Legal terms are
listed for a lawyer, not drafted. Signature blocks are left blank."""
import argparse, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _model as M
from _ooxml import Doc, Run, todo, ORANGE


def build(e):
    safe = M.strip_internal(e)
    c = M.compute(safe)
    meta = safe.get("meta", {})
    sym = meta.get("currency_symbol", "")
    etype = meta.get("type")
    d = Doc()

    def val(x, what):
        return Run(x) if x not in (None, "") else todo(what)

    def money(x, what="amount"):
        return Run(M.money(x, sym)) if x is not None else todo(what)

    def listing(items, what, section=None):
        if not items:
            d.p(todo(what)); return
        for it in items:
            if isinstance(it, str):
                d.bullet(it)
            else:
                txt = it.get("text") or it.get("name") or ""
                extra = []
                if it.get("owner"):
                    extra.append(f"owner: {it['owner']}")
                if it.get("needed_by"):
                    extra.append(f"needed by: {it['needed_by']}")
                if it.get("impact_if_wrong"):
                    extra.append(f"if not true: {it['impact_if_wrong']}")
                d.bullet(f"{(it.get('id') + '  ') if it.get('id') else ''}{txt}" + (f"  ({'; '.join(extra)})" if extra else ""))

    number = [0]

    def sec(title):
        number[0] += 1
        d.h1(f"{number[0]}. {title}")

    capacity = etype in M.CAPACITY_TYPES
    rec = M.recurring_label(safe)
    status = (meta.get("status") or "draft").lower()
    complete = not c["missing"]
    d.title(f"Statement of Work: {meta.get('engagement_name') or '[To confirm: engagement name]'}")
    if status != "final":
        d.p(Run("DRAFT for review. Not an offer until approved by the named approvers.", bold=True, color=ORANGE))
    d.table([["Client", [val(meta.get("client"), "client")]], ["Supplier", [val(meta.get("supplier"), "supplier")]],
             ["Engagement type", [val(M.TYPES.get(etype), "engagement type")]], ["Version", [val(meta.get("version"), "version")]],
             ["Date", M.today()]], [2600, 6900], header=False)

    sec("At a glance")
    rows = [["Item", "Summary"]]
    head = "Forecast" if etype in ("time_and_materials", "capped_tm", "staff_augmentation") else "Price"
    rows.append([f"{head} (excluding tax)", [money(c["total"] if c["total"] else None, "price")] + ([Run("  incomplete: some inputs are missing", color=ORANGE)] if not complete else [])])
    if etype == "capped_tm":
        rows.append(["Cap (excluding tax)", [money(M.num(meta.get("cap")), "cap")]])
    yrs = c["N"]
    rows.append(["Term", [val(meta.get("duration"), "duration")]])
    rows.append(["Start basis", "Timing is stated relative to the contract start date." if meta.get("start_basis", "relative") == "relative" else [val(meta.get("start_date"), "start date")]])
    ms = safe.get("milestones", [])
    by_milestone = etype in ("fixed_price", "discovery", "outcome_based")
    if ms or by_milestone:
        rows.append(["Key milestones", "; ".join(f"{m.get('name')} ({m.get('timing') or 'timing to confirm'})" for m in ms) if ms else [todo("milestones")]])
    d.table(rows, [2600, 6900])

    ctx = safe.get("client_context", {})
    sec("Background and need")
    d.p(val(ctx.get("background"), "background, in the client's own words"))
    sec("Objectives and scope")
    d.h2("Objectives"); listing(ctx.get("objectives"), "objectives")
    scope = safe.get("scope", {})
    d.h2("In scope"); listing(scope.get("in"), "what is in scope")
    d.h2("Out of scope"); listing(scope.get("out"), "what is out of scope")
    if safe.get("users"):
        sec("Users and stakeholders"); listing(safe["users"], "users")

    dels = safe.get("deliverables", [])
    # people, capacity and pure run services need not have deliverables; everything else must
    needs_dels = not capacity and not (etype == "managed_service" and not c["rows"])
    if dels or needs_dels:
        sec("Deliverables and acceptance")
    if not dels and needs_dels:
        d.p(todo("deliverables with acceptance criteria"))
    for dl in dels:
        d.h2(f"{dl.get('id','')}  {dl.get('name','')}")
        d.p(val(dl.get("description"), f"description of {dl.get('id')}"))
        if dl.get("format"):
            d.p(Run("Format: ", bold=True), Run(dl["format"]))
        d.p(Run("Accepted when:", bold=True), keep=True)
        listing(dl.get("acceptance_criteria"), f"testable acceptance criteria for {dl.get('id')}")
        if dl.get("refs"):
            d.p(Run("Requirements: ", bold=True), Run(", ".join(dl["refs"])))

    sec("Approach and timeline")
    if safe.get("approach"):
        d.p(safe["approach"])
    ws = safe.get("workstreams", [])
    if not safe.get("approach") and not ws and not ms:
        d.p(todo("how the work or service starts, runs and is reviewed, with timing"))
    if ws:
        t = [["Workstream", "Main activities", "Timing"]]
        for w in ws:
            t.append([w.get("name"), "; ".join(x.get("name", "") for x in w.get("tasks", [])), [val(w.get("timing"), "timing")]])
        d.table(t, [2400, 5300, 1800])
    if ms:
        t = [["Milestone", "Timing", "Acceptance"]]
        for m in ms:
            t.append([f"{m.get('id','')} {m.get('name','')}", [val(m.get("timing"), "timing")], [val(m.get("acceptance"), "acceptance evidence")]])
        d.table(t, [3200, 2400, 3900])

    sec("Team and roles")
    used = {x["role_id"] for x in c["rows"]} | {s["role_id"] for s in c["support"]} | {o["role_id"] for o in c["overheads"]}
    t = [["Role", "Seniority", "Location"]]
    for r in safe.get("roles", []):
        if r.get("id") in used:
            t.append([r.get("title"), [val(r.get("seniority"), "seniority")], [val(r.get("location"), "location")]])
    d.table(t, [4500, 2300, 2700])

    sec("Client responsibilities and dependencies")
    listing(safe.get("responsibilities", []) + safe.get("dependencies", []), "client responsibilities and dependencies")
    sec("Assumptions")
    listing(safe.get("assumptions"), "assumptions")
    sec("Exclusions")
    listing(safe.get("exclusions"), "exclusions")
    if dels or needs_dels:
        sec("Acceptance process")
        d.p(val(safe.get("acceptance_process"), "review period, what counts as acceptance, and how defects are graded"))
    sec("Governance and reporting")
    listing(safe.get("governance"), "meetings, reports and escalation")
    sec("Change control")
    d.p(val(safe.get("change_control"), "how changes are raised, estimated and approved before work starts"))
    shared = [r for r in safe.get("risks", []) if r.get("share")]
    if shared:
        sec("Shared risks")
        t = [["Risk", "Likelihood", "Impact", "Mitigation"]]
        for r in shared:
            t.append([r.get("text"), r.get("likelihood") or "", r.get("impact") or "", r.get("mitigation") or ""])
        d.table(t, [3600, 1100, 1100, 3700])

    if c["support"] or safe.get("service_levels"):
        sec("Capacity" if capacity else f"Service levels and {rec.lower()}")
        if c["support"] and capacity:
            t = [["Capacity block", "Days in a full year", "Years"]]
            for s in c["support"]:
                it = s["item"]
                t.append([it.get("name"), [val(None if s["full"] is None else f"{s['full']:g}", "days in a year")], ", ".join(str(y) for y in (it.get("years") or range(1, c["N"] + 1)))])
            d.table(t, [5000, 2500, 2000])
        elif c["support"]:
            t = [["Cover", "Hours a day", "Days a year", "Shift length", "People a shift", "Years"]]
            for s in c["support"]:
                it = s["item"]
                g = lambda k, w: [val(None if it.get(k) is None else f"{it.get(k):g}" if isinstance(it.get(k), (int, float)) else it.get(k), w)]
                t.append([it.get("name"), g("hours_per_day", "hours"), g("days_per_year", "days"), g("shift_hours", "shift length"), g("people_per_shift", "people"),
                          ", ".join(str(y) for y in (it.get("years") or range(1, c["N"] + 1)))])
            d.table(t, [2900, 1300, 1300, 1300, 1300, 1400])
        if safe.get("service_levels"):
            t = [["Severity", "Meaning", "Response", "Resolution or workaround"]]
            for s in safe["service_levels"]:
                t.append([s.get("severity"), s.get("meaning") or "", [val(s.get("response"), "response target")], [val(s.get("resolution"), "resolution target")]])
            d.table(t, [1500, 3800, 1900, 2300])
        elif not capacity:
            d.p(todo("severity levels with response and resolution targets, checked against the team that is priced"))

    terms = M.TYPE_TERMS.get(etype, [])
    if terms:
        sec(f"{M.TYPES.get(etype)} terms")
        given = safe.get("type_terms") or {}
        t = [["Term", "Agreed position"]]
        for key, label in terms:
            t.append([label, [val(given.get(key), label.lower())]])
        d.table(t, [3600, 5900])

    sec("Price and payment")
    d.p(f"All figures exclude {meta.get('tax_label','tax')} unless stated. Currency: ", val(meta.get("currency"), "currency"), ".")
    if c["tax"] is not None:
        d.p(f"{meta.get('tax_label','Tax')} at {c['tax_rate']:g}% would be {M.money(c['tax'], sym)}.")
    if not complete:
        d.p(Run("These figures are incomplete: some inputs are still missing.", color=ORANGE))
    label_rows = [("Build (labour)", lambda a: a["labour"] + a["overhead"] + a["contingency"]), ("Cloud, licences and other costs", lambda a: a["other"]), (rec, lambda a: a["support"])]
    label_rows = [(lab, fn) for lab, fn in label_rows if any(fn(a) for a in c["annual"])]
    year_name = lambda y: "Build" if y == 0 else f"Year {y}"
    if not c["total"]:
        d.p(todo("price: nothing can be priced until the missing inputs are filled in"))
    else:
        if yrs <= 4:  # years across the page
            t = [["Price element"] + [year_name(a["year"]) for a in c["annual"]] + ["Total"]]
            for lab, fn in label_rows:
                vals = [fn(a) for a in c["annual"]]
                t.append([lab] + [M.money(x, sym) for x in vals] + [M.money(sum(vals), sym)])
            t.append(["Total"] + [M.money(a["total"], sym) for a in c["annual"]] + [M.money(c["total"], sym)])
            width = min(1500, int((9638 - 2900) / (yrs + 2)))  # stay inside the text width of the page
            widths = [2900] + [width] * (yrs + 2)
        else:  # long terms: one row a year, so the figures do not wrap
            t = [["Year"] + [lab for lab, _ in label_rows] + ["Total"]]
            for a in c["annual"]:
                t.append([year_name(a["year"])] + [M.money(fn(a), sym) for _, fn in label_rows] + [M.money(a["total"], sym)])
            t.append(["Total"] + [M.money(sum(fn(a) for a in c["annual"]), sym) for _, fn in label_rows] + [M.money(c["total"], sym)])
            width = int((9638 - 1600) / (len(label_rows) + 1))
            widths = [1600] + [width] * (len(label_rows) + 1)
        d.table(t, widths, bold_last=True)
        d.p("Figures are shown rounded; totals are worked out before rounding.")
    if etype in ("time_and_materials", "capped_tm", "staff_augmentation"):
        rt = [["Role", "Seniority", "Location", "Rate per day"]]
        for r in safe.get("roles", []):
            if r.get("id") in used:
                rt.append([r.get("title"), r.get("seniority") or "", r.get("location") or "", [money(M.num(r.get("sell_rate")), "rate")]])
        d.h2("Rates"); d.table(rt, [3800, 1700, 2000, 2000])
        d.p("Charges are for days worked and approved by the client. The totals above are a forecast, not a fixed price.")
        if etype == "capped_tm":
            d.p("Charges will not exceed the cap of ", money(M.num(meta.get("cap")), "cap"), " without written approval.")
    if etype in ("fixed_price", "discovery", "outcome_based") and ms:
        base_name = meta.get("milestones_apply_to", "build")
        base = c["annual"][0]["total"] if base_name == "build" else c["total"]
        d.h2("Payment milestones")
        d.p(f"Percentages apply to the {'build price' if base_name == 'build' else 'total price'}.")
        pt = [["Milestone", "Percent", "Amount", "Paid when"]]
        pcs = [M.num(m.get("percent")) for m in ms]
        amounts = [None if p is None or not base else round(base * p / 100.0) for p in pcs]
        if base and None not in pcs and abs(sum(pcs) - 100) < 0.01:
            amounts[-1] = round(base) - sum(amounts[:-1])  # the last milestone absorbs the rounding
        for i, m in enumerate(ms):
            pc = pcs[i]
            pt.append([f"{m.get('id','')} {m.get('name','')}", [val(None if pc is None else f"{pc:g}%", "percent")], [money(amounts[i], "amount")], [val(m.get("acceptance"), "acceptance")]])
        d.table(pt, [3200, 1100, 1700, 3500])
        if base_name == "build" and c["total"] - base > 0.5:
            d.p(f"The other {M.money(c['total'] - base, sym)} (charges after the build year) is not covered by these milestones and is invoiced under the payment terms below.")
    d.p(Run("Invoicing and payment terms: ", bold=True), val(meta.get("payment_terms"), "invoicing frequency and payment period, from the contract"))
    d.p(Run("Price changes: ", bold=True), val(meta.get("indexation"), "fixed for the term, or how and when prices may change"))

    sec("Options")
    if c["options"]:
        t = [["Option", "Price (excl. tax)", "Basis"]]
        for o in c["options"]:
            t.append([o["item"].get("name"), [money(o["amount"], "option price")], o["item"].get("basis") or ""])
        d.table(t, [4200, 1900, 3400])
        d.p("Options are not included in the price above.")
    else:
        d.p("None.")
    sc = [(s, r) for s, r in M.scenarios(safe) if s.get("show_in_sow")]
    if sc:
        d.h2("Alternative scenarios")
        t = [["Scenario", "Price (excl. tax)", "Conditions"]]
        for s, r in sc:
            t.append([s.get("name"), M.money(r["total"], sym), s.get("notes") or ""])
        d.table(t, [3000, 1900, 4600])

    sec("Exit and transition")
    listing(safe.get("exit"), "handover, data return and deletion, knowledge transfer, and whether they are priced")
    sec("Terms to be agreed")
    d.p("These are to be drafted or confirmed by qualified legal advisers. This document does not provide legal terms.")
    listing(safe.get("terms_to_agree") or ["Intellectual property", "Confidentiality", "Data protection", "Liability and indemnities", "Warranties", "Insurance", "Termination", "Governing law and disputes"], "terms")
    if safe.get("open_items"):
        sec("Open items")
        for o in safe["open_items"]:
            d.bullet(Run(o if isinstance(o, str) else o.get("text", ""), color=ORANGE))
    d.h1("Approval and signature")
    t = [["", "Client", "Supplier"], ["Name", "", ""], ["Role", "", ""], ["Signature", "", ""], ["Date", "", ""]]
    d.table(t, [1900, 3800, 3800])
    return d, c


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("engagement"); ap.add_argument("--out", default="out/SOW.docx")
    a = ap.parse_args()
    e = M.load(a.engagement)
    d, c = build(e)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    m = e.get("meta", {})
    foot = f"{m.get('engagement_name','')} | Statement of Work | version {m.get('version') or '-'} | {(m.get('status') or 'draft').upper()}"
    d.save(a.out, footer_text=foot)
    print("wrote", a.out)
    if c["missing"]:
        print(f"{len(c['missing'])} inputs still missing; they show in orange and the price may be incomplete.")


if __name__ == "__main__":
    main()
