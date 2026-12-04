#!/usr/bin/env python3
"""Build an estimate from an engagement file.

  python3 estimate.py engagement.json --out out/              client-safe workbook + summary (Markdown)
  python3 estimate.py engagement.json --out out/ --internal   also an INTERNAL cost-and-margin workbook

Engagement file fields (see assets/engagement-template.json):
  meta: engagement_name, client, supplier, type (fixed_price, time_and_materials, capped_tm, managed_service,
        staff_augmentation, discovery, retainer, outcome_based), currency, currency_symbol, tax_label, tax_rate,
        years (run years after the build), rounding (none|half|whole), start_basis (relative|date), start_date, status,
        version, duration, payment_terms, indexation, recurring_label (default "Support"), cap (for capped_tm),
        milestones_apply_to (build|total)
  roles[]: id, title, seniority, location, sell_rate (per day), cost_rate (internal, optional), rate_source
  workstreams[]: id, name, tasks[]: id, name, deliverable, role, optimistic, likely, pessimistic (or days), basis, refs[]
  overheads[]: name, percent (of task days), role
  contingency: method (percent|pert_sd|none), percent, z, reason
  non_labour[]: id, name, category, amount, frequency (one_off|monthly|annual), years[], year_fraction{}, markup_percent,
        pass_through, source, checked_on, basis
  support[]: id, name, role, hours_per_day, days_per_year, shift_hours, people_per_shift, day_multiplier, years[],
        year_fraction{}, extra[]: name, role, days_per_year
  price_options[]: id, name, amount, basis
  scenarios[]: id, name, notes, role_map{base_role: other_role}, effort_multiplier, exclude_tasks[], contingency_percent
  client_context: background, objectives[], budget_stated, budget_source
  scope{in[],out[]}, users[], deliverables[], milestones[], assumptions[], dependencies[], exclusions[], risks[],
  responsibilities[], governance[], change_control, acceptance_process, approach, service_levels[], exit[],
  type_terms{} (extra terms for the engagement type, see references/engagement-types.md), terms_to_agree[],
  open_items[], approvals[], internal_notes

Missing values are never invented: they appear as 'to confirm' and in the summary's open list."""
import argparse, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _model as M
from _ooxml import Sheet, F, write_xlsx, col, DEF, HDR, MONEY, DAYS, FLAG, BOLD, BMONEY, WRAP, PCT, TITLE, BDAYS

TC = "to confirm"


def slug(s):
    return re.sub(r"[^\w\- ]+", "", s or "Engagement").strip() or "Engagement"


def v(x, style=DEF):
    return (TC, FLAG) if x is None or x == "" else (x, style)


def build_client(e, c):
    meta = e.get("meta", {})
    N, rounding = c["N"], meta.get("rounding", "none")
    # ---- Roles (built first so Effort can look rates up)
    roles = Sheet("Roles", [10, 34, 12, 14, 12, 40, 12, 14])
    roles.header(["Role ID", "Title", "Seniority", "Location", "Day rate", "Rate source", "Build days", "Build value"])
    eff_last = max(2, len(c["rows"]) + 1)
    for r in e.get("roles", []):
        n = len(roles.rows) + 1
        days = sum(x["days"] or 0 for x in c["rows"] if x["role_id"] == r.get("id"))
        val = sum(x["cost"] or 0 for x in c["rows"] if x["role_id"] == r.get("id"))
        roles.add([r.get("id"), r.get("title"), r.get("seniority"), r.get("location"), v(M.num(r.get("sell_rate")), MONEY),
                   v(r.get("rate_source")),
                   (F(f"SUMIF(Effort!$E$2:$E${eff_last},A{n},Effort!$I$2:$I${eff_last})", round(days, 4)), DAYS),
                   (F(f"SUMIF(Effort!$E$2:$E${eff_last},A{n},Effort!$K$2:$K${eff_last})", round(val, 2)), MONEY)])
    rr = len(roles.rows)
    rate_f = lambda cell: f'IFERROR(IF(INDEX(Roles!$E$1:$E${rr},MATCH({cell},Roles!$A$1:$A${rr},0))="","",INDEX(Roles!$E$1:$E${rr},MATCH({cell},Roles!$A$1:$A${rr},0))),"")'
    # ---- Effort
    eff = Sheet("Effort", [8, 24, 46, 11, 9, 10, 10, 11, 10, 11, 13, 44, 16, 6])
    eff.header(["Task", "Workstream", "Activity", "Deliverable", "Role", "Optimistic", "Likely", "Pessimistic", "Days", "Day rate", "Cost", "Basis of estimate", "Requirement refs", "SD"])
    for x in c["rows"]:
        n = len(eff.rows) + 1
        t = x["task"]
        o, m, p = M.num(t.get("optimistic")), M.num(t.get("likely")), M.num(t.get("pessimistic"))
        if m is None:
            m = M.num(t.get("days"))
        expr = f"IF(COUNT(F{n}:H{n})=3,(F{n}+4*G{n}+H{n})/6,G{n})"
        if rounding == "whole":
            expr = f"CEILING({expr},1)"
        elif rounding == "half":
            expr = f"CEILING({expr},0.5)"
        days_f = f'IF(AND(COUNT(F{n}:H{n})<>3,COUNT(G{n})=0),"",{expr})'
        eff.add([t.get("id"), x["ws"].get("name"), (t.get("name"), WRAP), v(t.get("deliverable")), x["role_id"],
                 (o, DAYS), (m, DAYS) if m is not None else (TC, FLAG), (p, DAYS),
                 (F(days_f, round(x["days"], 4) if x["days"] is not None else ""), DAYS),
                 (F(rate_f(f"E{n}"), x["rate"] if x["rate"] is not None else (TC if x["role"] else "")), MONEY),
                 (F(f'IF(COUNT(I{n},J{n})=2,I{n}*J{n},"")', round(x["cost"], 2) if x["cost"] is not None else ""), MONEY),
                 v(t.get("basis")), ", ".join(t.get("refs", []) or []),
                 (F(f"IF(AND(ISNUMBER(I{n}),COUNT(F{n},H{n})=2),(H{n}-F{n})/6,0)", round(x["sd"] if x["days"] is not None else 0, 4)), DAYS)])
    el = max(2, len(eff.rows))
    # ---- Build total
    bld = Sheet("Build", [36, 12, 12, 12, 16, 40])
    bld.header(["Line", "Percent", "Days", "Day rate", "Value", "Note"])
    bld.add(["Tasks", "", (F(f"SUM(Effort!I2:I{el})", round(c["lab_days"], 4)), DAYS), "", (F(f"SUM(Effort!K2:K{el})", round(c["lab_cost"], 2)), MONEY), "From the Effort sheet"])
    first_over = len(bld.rows) + 1
    for o in c["overheads"]:
        n = len(bld.rows) + 1
        bld.add([o["item"].get("name"), v(M.num(o["item"].get("percent")), DAYS),
                 (F(f'IF(ISNUMBER(B{n}),B{n}/100*$C$2,0)', round(o["days"] or 0, 4)), DAYS),
                 (F(rate_f(f'"{o["role_id"]}"'), o["rate"] if o["rate"] is not None else TC), MONEY),
                 (F(f"IF(COUNT(C{n},D{n})=2,C{n}*D{n},0)", round(o["cost"] or 0, 2)), MONEY), f"Share of task days, role {o['role_id']}"])
    sub_row = len(bld.rows) + 1
    bld.add([("Subtotal before contingency", BOLD), "", (F(f"SUM(C2:C{sub_row-1})", round(c["lab_days"] + c["over_days"], 4)), BDAYS), "",
             (F(f"SUM(E2:E{sub_row-1})", round(c["lab_cost"] + c["over_cost"], 2)), BMONEY)])
    cont = e.get("contingency", {})
    n = len(bld.rows) + 1
    if c["cont_method"] == "percent":
        bld.add(["Contingency", v(M.num(cont.get("percent")), DAYS), (F(f"IF(ISNUMBER(B{n}),B{n}/100*C{sub_row},0)", round(c["cont_days"], 4)), DAYS), "",
                 (F(f"IF(ISNUMBER(B{n}),B{n}/100*E{sub_row},0)", round(c["cont_cost"], 2)), MONEY), v(cont.get("reason"))])
    elif c["cont_method"] == "pert_sd":
        z = M.num(cont.get("z"))
        bld.add(["Contingency (z x spread of the three-point estimates)", v(z), (F(f"IF(ISNUMBER(B{n}),B{n}*SQRT(SUMSQ(Effort!N2:N{el})),0)", round(c["cont_days"], 4)), DAYS),
                 (F(f"IF(C{sub_row}>0,E{sub_row}/C{sub_row},0)", round(c["blended"], 4)), MONEY),
                 (F(f"C{n}*D{n}", round(c["cont_cost"], 2)), MONEY), v(cont.get("reason"))])
    else:
        bld.add(["Contingency", 0, (0, DAYS), "", (0, MONEY), v(cont.get("reason"))])
    cont_row = n
    tot_row = len(bld.rows) + 1
    bld.add([("Build labour total", BOLD), "", (F(f"C{sub_row}+C{cont_row}", round(c["lab_days"] + c["over_days"] + c["cont_days"], 4)), BDAYS), "",
             (F(f"E{sub_row}+E{cont_row}", round(c["build_labour"], 2)), BMONEY)])
    # ---- Support
    sup = Sheet("Support", [8, 30, 8, 9, 9, 9, 9, 11, 10, 8] + [9, 9, 13] * N)
    head = ["Block", "Cover", "Role", "Hours a day", "Shift hours", "Days a year", "People a shift", "Shifts a full year", "Day rate", "Day mult."]
    for y in range(1, N + 1):
        head += [f"Y{y} share", f"Y{y} shifts", f"Y{y} cost"]
    sup.header(head)
    block_rows = []
    for s in c["support"]:
        it = s["item"]
        n = len(sup.rows) + 1
        frac = {str(k): val for k, val in (it.get("year_fraction") or {}).items()}
        yrs = [int(y) for y in (it.get("years") or range(1, N + 1))]
        row = [it.get("id"), (it.get("name"), WRAP), s["role_id"], v(M.num(it.get("hours_per_day"))), v(M.num(it.get("shift_hours"))),
               v(M.num(it.get("days_per_year"))), v(M.num(it.get("people_per_shift"))),
               (F(f'IF(COUNT(D{n}:G{n})=4,F{n}*CEILING(D{n}/E{n},1)*G{n},"")', s["full"] if s["full"] is not None else ""), DAYS),
               (F(rate_f(f"C{n}"), s["rate"] if s["rate"] is not None else TC), MONEY), s["mult"]]
        for y in range(1, N + 1):
            base = 10 + (y - 1) * 3
            fr = 0 if y not in yrs else (M.num(frac.get(str(y))) if M.num(frac.get(str(y))) is not None else 1)
            fc, sc, cc = f"{col(base)}{n}", f"{col(base+1)}{n}", f"{col(base+2)}{n}"
            row += [fr, (F(f"IF(ISNUMBER(H{n}),ROUND(H{n}*{fc},0),0)", int(s["per_days"][y])), DAYS),
                    (F(f"IF(ISNUMBER(I{n}),{sc}*I{n}*J{n},0)", round(s["per_days"][y] * (s["rate"] or 0) * s["mult"], 2)), MONEY)]
        sup.add(row)
        block_rows.append(n)
        for x in s["extras"]:
            m_ = len(sup.rows) + 1
            xrow = [it.get("id"), (f"  + {x['item'].get('name')}", WRAP), x["role_id"], "", "", v(x["days"]), "", "",
                    (F(rate_f(f"C{m_}"), x["rate"] if x["rate"] is not None else TC), MONEY), ""]
            for y in range(1, N + 1):
                base = 10 + (y - 1) * 3
                fc = f"{col(base)}{n}"
                sc = f"{col(base+1)}{m_}"
                dd = x["per_days"].get(y, 0)
                share = f"{fc}" if y in yrs else "0"
                xrow += ["", (F(f"IF(ISNUMBER(F{m_}),ROUND(F{m_}*{share},0),0)", int(dd)), DAYS),
                         (F(f"IF(ISNUMBER(I{m_}),{sc}*I{m_},0)", round(x["per"][y], 2)), MONEY)]
            sup.add(xrow)
    sup_last = len(sup.rows)
    stot = len(sup.rows) + 1
    trow = [(f"Total {M.recurring_label(e).lower()}", BOLD), "", "", "", "", "", "", "", "", ""]
    for y in range(1, N + 1):
        base = 10 + (y - 1) * 3
        cc = col(base + 2)
        total_y = sum(s["per"][y] for s in c["support"])
        trow += ["", "", (F(f"SUM({cc}2:{cc}{max(2,sup_last)})", round(total_y, 2)) if sup_last > 1 else 0, BMONEY)]
    sup.add(trow)
    # ---- Other costs
    oc = Sheet("Other costs", [8, 36, 12, 13, 10, 8, 9] + [12] * (N + 1) + [13, 50, 12, 9, 30])
    oc.header(["ID", "Item", "Category", "Amount", "Frequency", "x", "Markup %"] + [f"Year {y}" for y in range(N + 1)] + ["Total", "Source", "Checked on", "Pass-through", "Basis"])
    for x in c["non_labour"]:
        it = x["item"]
        n = len(oc.rows) + 1
        row = [it.get("id"), (it.get("name"), WRAP), it.get("category"), v(x["amount"], MONEY), it.get("frequency", "one_off"), x["factor"], x["markup"]]
        for y in range(N + 1):
            base_amt = (x["amount"] or 0) * x["factor"] * (1 + x["markup"] / 100.0)
            share = (x["per"][y] / base_amt) if base_amt else 0
            row.append((F(f"IF(ISNUMBER($D{n}),$D{n}*$F{n}*(1+$G{n}/100)*{share:.12g},0)", round(x["per"][y], 2)), MONEY))
        row += [(F(f"SUM({col(7)}{n}:{col(7+N)}{n})", round(x["total"], 2)), MONEY), v(it.get("source")), v(it.get("checked_on")),
                "yes" if it.get("pass_through") else "no", (it.get("basis") or "", WRAP)]
        oc.add(row)
    oc_last = len(oc.rows)
    # ---- Years
    yr = Sheet("Years", [30] + [14] * (N + 2))
    yr.header(["Cost type"] + [("Build (Year 0)" if y == 0 else f"Year {y}") for y in range(N + 1)] + ["Total"])
    labels = [("Build: tasks", lambda y: F("Build!E2", round(c["lab_cost"], 2)) if y == 0 else 0),
              ("Build: overheads", lambda y: (F(f"SUM(Build!E{first_over}:E{sub_row-1})", round(c["over_cost"], 2)) if c["overheads"] else 0) if y == 0 else 0),
              ("Build: contingency", lambda y: F(f"Build!E{cont_row}", round(c["cont_cost"], 2)) if y == 0 else 0),
              ("Cloud, licences and other costs", lambda y: F(f"SUM('Other costs'!{col(7+y)}2:{col(7+y)}{max(2,oc_last)})", round(c["annual"][y]["other"], 2)) if c["non_labour"] else 0),
              (M.recurring_label(e), lambda y: F(f"Support!{col(10+(y-1)*3+2)}{stot}", round(c["annual"][y]["support"], 2)) if (y >= 1 and c["support"]) else 0)]
    for lab, fn in labels:
        n = len(yr.rows) + 1
        vals = [fn(y) for y in range(N + 1)]
        rowtot = sum((x.v if isinstance(x, F) else x) or 0 for x in vals)
        yr.add([lab] + [(x, MONEY) for x in vals] + [(F(f"SUM(B{n}:{col(N+1)}{n})", round(rowtot, 2)), MONEY)])
    tr = len(yr.rows) + 1
    yr.add([("Total (excluding tax)", BOLD)] + [(F(f"SUM({col(y+1)}2:{col(y+1)}{tr-1})", round(c["annual"][y]["total"], 2)), BMONEY) for y in range(N + 1)]
           + [(F(f"SUM({col(N+2)}2:{col(N+2)}{tr-1})", round(c["total"], 2)), BMONEY)])
    total_ref = f"Years!{col(N+2)}{tr}"
    # ---- Summary
    sm = Sheet("Summary", [44, 22, 16, 40], freeze=False)
    sm.add([(f"{meta.get('engagement_name') or TC}: estimate", TITLE)])
    for lab, val in [("Client", meta.get("client")), ("Supplier", meta.get("supplier")), ("Engagement type", M.TYPES.get(meta.get("type"), meta.get("type"))),
                     ("Currency", meta.get("currency")), ("As of", M.today()), ("Status", (meta.get("status") or "draft").upper())]:
        sm.add([lab, v(val)])
    sm.add([])
    sm.header(["Headline (excluding tax)", "Amount", "", ""])
    total_row = sm.add([("Total price", BOLD), (F(total_ref, round(c["total"], 2)), BMONEY)])
    sm.add(["of which build (one-off labour)", (F(f"Build!E{tot_row}", round(c["build_labour"], 2)), MONEY)])
    sm.add(["of which cloud, licences and other costs", (F(f"Years!{col(N+2)}5", round(c["other_total"], 2)), MONEY)])
    sm.add([f"of which {M.recurring_label(e).lower()}", (F(f"Years!{col(N+2)}6", round(c["support_total"], 2)), MONEY)])
    sm.add(["Optional items (not in the total)", (F(f"SUM(Options!C2:C{max(2, len(c['options']) + 1)})", round(c["options_total"], 2)), MONEY)])
    if c["tax"] is not None:
        sm.add([f"{meta.get('tax_label','Tax')} at {c['tax_rate']:g}%", (F(f"B{total_row}*{c['tax_rate']:g}/100", round(c["tax"], 2)), MONEY)])
    else:
        sm.add([meta.get("tax_label", "Tax"), (TC + " (prices shown excluding tax)", FLAG)])
    budget = M.num(e.get("client_context", {}).get("budget_stated"))
    if budget is not None:
        brow = sm.add(["Client's stated budget", (budget, MONEY), "", v(e.get("client_context", {}).get("budget_source"))])
        sm.add(["Price against budget", (F(f"B{total_row}-B{brow}", round(c["total"] - budget, 2)), MONEY), "", "positive means above the stated budget"])
    sm.add([])
    sm.header(["Build effort by workstream", "Days", "Value", ""])
    for w in e.get("workstreams", []):
        n = len(sm.rows) + 1
        d = sum(x["days"] or 0 for x in c["rows"] if x["ws"] is w)
        val = sum(x["cost"] or 0 for x in c["rows"] if x["ws"] is w)
        sm.add([w.get("name"), (F(f'SUMIF(Effort!$B$2:$B${el},A{n},Effort!$I$2:$I${el})', round(d, 4)), DAYS),
                (F(f'SUMIF(Effort!$B$2:$B${el},A{n},Effort!$K$2:$K${el})', round(val, 2)), MONEY)])
    sm.add([("Overheads and contingency (days, value)", WRAP), (F(f"Build!C{tot_row}-Build!C2", round(c["over_days"] + c["cont_days"], 4)), DAYS),
            (F(f"Build!E{tot_row}-Build!E2", round(c["over_cost"] + c["cont_cost"], 2)), MONEY)])
    sm.add([])
    sm.header([f"Still to confirm ({len(c['missing'])})", "", "", ""])
    for item in c["missing"] or ["Nothing found missing in the engagement file."]:
        sm.add([(item, FLAG if c["missing"] else DEF)])
    # ---- text sheets
    opt = Sheet("Options", [8, 46, 16, 60])
    opt.header(["ID", "Optional item (not in the total)", "Amount", "Basis"])
    for o in c["options"]:
        opt.add([o["item"].get("id"), (o["item"].get("name"), WRAP), v(o["amount"], MONEY), v(o["item"].get("basis"))])
    sc = Sheet("Scenarios", [28, 12, 14, 14, 14, 14, 14, 60])
    sc.header(["Scenario", "Build days", "Build labour", "Other costs", M.recurring_label(e), "Total", "Against base", "Notes"])
    sc.add(["Base", (round(c["lab_days"] + c["over_days"] + c["cont_days"], 2), DAYS), (round(c["build_labour"], 2), MONEY), (round(c["other_total"], 2), MONEY), (round(c["support_total"], 2), MONEY), (round(c["total"], 2), MONEY), (0, MONEY), "The estimate in this workbook"])
    for s, r in M.scenarios(e):
        sc.add([s.get("name"), (round(r["lab_days"] + r["over_days"] + r["cont_days"], 2), DAYS), (round(r["build_labour"], 2), MONEY), (round(r["other_total"], 2), MONEY), (round(r["support_total"], 2), MONEY),
                (round(r["total"], 2), MONEY), (round(r["total"] - c["total"], 2), MONEY), (s.get("notes") or "", WRAP)])
    sc.add([])
    sc.add([("Scenario figures are worked out when the workbook is built. Change the engagement file and rebuild to update them.", WRAP)])
    asm = Sheet("Assumptions", [8, 80, 14, 50])
    asm.header(["ID", "Assumption / dependency / exclusion / open item", "Owner", "Effect if wrong / needed by"])
    for a in e.get("assumptions", []):
        asm.add([a.get("id"), (a.get("text"), WRAP), v(a.get("owner")), v(a.get("impact_if_wrong"))])
    for d in e.get("dependencies", []):
        asm.add([d.get("id"), ("Dependency: " + (d.get("text") or ""), WRAP), v(d.get("owner")), v(d.get("needed_by"))])
    for i, x in enumerate(e.get("exclusions", []), 1):
        asm.add([f"X{i}", ("Excluded: " + x, WRAP)])
    for key, label in M.TYPE_TERMS.get(meta.get("type"), []):
        text = (e.get("type_terms") or {}).get(key)
        asm.add([f"T-{key}", (f"{label}: {text}", WRAP) if text else (f"{label}: {TC}", FLAG)])
    for i, x in enumerate(e.get("open_items", []), 1):
        asm.add([f"Q{i}", (("Open: " + (x if isinstance(x, str) else x.get("text", ""))), FLAG)])
    rk = Sheet("Risks", [8, 60, 12, 10, 60, 14])
    rk.header(["ID", "Risk", "Likelihood", "Impact", "Mitigation", "Owner"])
    for r in e.get("risks", []):
        rk.add([r.get("id"), (r.get("text"), WRAP), v(r.get("likelihood")), v(r.get("impact")), (r.get("mitigation") or "", WRAP), v(r.get("owner"))])
    src = Sheet("Sources", [14, 36, 70, 14])
    src.header(["Kind", "Item", "Source", "Checked on"])
    for r in e.get("roles", []):
        src.add(["Rate", r.get("title"), v(r.get("rate_source")), v(r.get("rate_checked_on"))])
    for x in e.get("non_labour", []):
        src.add(["Cost", x.get("name"), v(x.get("source")), v(x.get("checked_on"))])
    if budget is not None:
        src.add(["Budget", "Client's stated budget", v(e.get("client_context", {}).get("budget_source")), ""])
    return [sm, eff, roles, bld, sup, oc, yr, opt, sc, asm, rk, src]


def build_internal(e, c):
    sh = Sheet("INTERNAL margin", [44, 10, 14, 12, 14, 14, 12, 40])
    sh.header(["Role (INTERNAL: never send to the client)", "Days", "Sell value", "Cost rate", "Cost", "Margin", "Margin %", "Note"])
    roles = M.role_index(e)
    agg = {}

    def add(rid, days, sell):
        a = agg.setdefault(rid, [0.0, 0.0]); a[0] += days or 0; a[1] += sell or 0
    for x in c["rows"]:
        add(x["role_id"], x["days"], x["cost"])
    for o in c["overheads"]:
        add(o["role_id"], o["days"], o["cost"])
    for s in c["support"]:
        add(s["role_id"], sum(s["per_days"].values()), sum(s["per_days"].values()) * (s["rate"] or 0) * s["mult"])
        for x in s["extras"]:
            add(x["role_id"], sum(x["per_days"].values()), sum(x["per"].values()))
    tot_sell = tot_cost = tot_days = 0.0
    unknown = []

    def line(label, days, sell, rate, cost, note=""):
        n = len(sh.rows) + 1
        known = cost is not None
        sh.add([label, (days, DAYS) if days != "" else "", (round(sell, 2), MONEY), rate,
                cost if isinstance(cost, tuple) else ((round(cost, 2), MONEY) if known else (TC, FLAG)),
                (F(f'IF(ISNUMBER(E{n}),C{n}-E{n},"")', None), MONEY), (F(f'IF(AND(ISNUMBER(E{n}),C{n}<>0),F{n}/C{n},"")', None), PCT), note])
        row = sh.rows[-1]
        cost_v = cost if known else None
        row[5][0].v = round(sell - cost_v, 2) if known else ""
        row[6][0].v = round((sell - cost_v) / sell, 4) if known and sell else ""
        return n

    for rid, (d, sell) in agg.items():
        r = roles.get(rid, {})
        cr = M.num(r.get("cost_rate"))
        cost = d * cr if cr is not None else None
        if cost is None:
            unknown.append(rid)
        n = line(f"{rid} {r.get('title', '')}", round(d, 4), sell, (cr, MONEY) if cr is not None else (TC, FLAG), cost)
        if cr is not None:
            sh.rows[n - 1][4] = (F(f"B{n}*D{n}", round(cost, 2)), MONEY)
            tot_cost += cost
        tot_sell += sell
        tot_days += d
    nl_sell = c["other_total"]
    nl_cost = sum(x["total"] / (1 + x["markup"] / 100.0) for x in c["non_labour"])
    line("Cloud, licences and other costs", "", nl_sell, "", nl_cost, "Cost is the amount before markup")
    line("Contingency (sell value; no cost until used)", round(c["cont_days"], 4), c["cont_cost"], "", 0.0)
    last = len(sh.rows)
    sell_all = tot_sell + nl_sell + c["cont_cost"]
    if not unknown:
        n = len(sh.rows) + 1
        m_unused = sell_all - tot_cost - nl_cost
        sh.add([("Total, if contingency is not used", BOLD), "", (F(f"SUM(C2:C{last})", round(sell_all, 2)), BMONEY), "",
                (F(f"SUM(E2:E{last})", round(tot_cost + nl_cost, 2)), BMONEY), (F(f"C{n}-E{n}", round(m_unused, 2)), BMONEY),
                (F(f'IF(C{n}<>0,F{n}/C{n},"")', round(m_unused / sell_all, 4) if sell_all else ""), PCT)])
        extra = c["cont_days"] * (tot_cost / tot_days if tot_days else 0)
        u = n + 1
        sh.add([("Total, if contingency is fully used", BOLD), "", (F(f"C{n}", round(sell_all, 2)), BMONEY), "",
                (F(f"E{n}+{extra:.12g}", round(tot_cost + nl_cost + extra, 2)), BMONEY), (F(f"C{u}-E{u}", round(m_unused - extra, 2)), BMONEY),
                (F(f'IF(C{u}<>0,F{u}/C{u},"")', round((m_unused - extra) / sell_all, 4) if sell_all else ""), PCT), "Contingency days at the average cost rate"])
    else:
        sh.add([(f"Total margin cannot be worked out: no cost rate for {', '.join(str(u) for u in unknown)}", FLAG)])
    return [sh]


def summary_md(e, c):
    meta = e.get("meta", {})
    sym = meta.get("currency_symbol", "")
    fm = lambda x: M.money(x, sym) if x is not None else TC
    L = [f"# {meta.get('engagement_name') or TC}: estimate summary", "",
         f"As of {M.today()} | {M.TYPES.get(meta.get('type'), meta.get('type'))} | status {(meta.get('status') or 'draft').upper()}", "",
         "| Headline (excluding tax) | Amount |", "|---|---|",
         f"| Total price | **{fm(c['total'])}** |", f"| Build labour ({c['lab_days']+c['over_days']+c['cont_days']:.1f} days incl. overheads and contingency) | {fm(c['build_labour'])} |",
         f"| Cloud, licences and other costs | {fm(c['other_total'])} |", f"| {M.recurring_label(e)} | {fm(c['support_total'])} |",
         f"| Optional items (not in total) | {fm(c['options_total'])} |", ""]
    L += ["## By year", "", "| Year | Total |", "|---|---|"] + [f"| {'Build (0)' if a['year']==0 else a['year']} | {fm(a['total'])} |" for a in c["annual"]]
    L += ["", "## Build effort by workstream", "", "| Workstream | Days | Value |", "|---|---|---|"]
    for w in e.get("workstreams", []):
        d = sum(x["days"] or 0 for x in c["rows"] if x["ws"] is w); val = sum(x["cost"] or 0 for x in c["rows"] if x["ws"] is w)
        L.append(f"| {w.get('name')} | {d:.1f} | {fm(val)} |")
    sc = M.scenarios(e)
    if sc:
        L += ["", "## Scenarios", "", "| Scenario | Total | Against base |", "|---|---|---|"] + [f"| {s.get('name')} | {fm(r['total'])} | {fm(r['total']-c['total'])} |" for s, r in sc]
    L += ["", f"## Still to confirm ({len(c['missing'])})", ""] + ([f"- {m}" for m in c["missing"]] or ["- Nothing found missing in the engagement file."])
    if c["missing"]:
        L += ["", "**The totals above are incomplete until these are filled in.**"]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("engagement"); ap.add_argument("--out", default="out"); ap.add_argument("--internal", action="store_true")
    a = ap.parse_args()
    e = M.load(a.engagement)
    c = M.compute(e)
    os.makedirs(a.out, exist_ok=True)
    name = slug(e.get("meta", {}).get("engagement_name"))
    safe = M.strip_internal(e)
    xp = os.path.join(a.out, f"{name} - Estimate.xlsx")
    write_xlsx(xp, build_client(safe, M.compute(safe)))
    md = os.path.join(a.out, f"{name} - Estimate summary.md")
    open(md, "w", encoding="utf8").write(summary_md(e, c))
    print("wrote", xp); print("wrote", md)
    if a.internal:
        ip = os.path.join(a.out, f"{name} - Estimate (INTERNAL).xlsx")
        write_xlsx(ip, build_internal(e, c))
        print("wrote", ip, "(keep inside the team; never send to the client)")
    sym = e.get("meta", {}).get("currency_symbol", "")
    print(f"\nTotal (excl. tax): {M.money(c['total'], sym)} | build {M.money(c['build_labour'], sym)} | other {M.money(c['other_total'], sym)} | support {M.money(c['support_total'], sym)} | options {M.money(c['options_total'], sym)}")
    if c["missing"]:
        print(f"{len(c['missing'])} items still to confirm; totals are incomplete:")
        for m in c["missing"][:20]:
            print("  -", m)


if __name__ == "__main__":
    main()
