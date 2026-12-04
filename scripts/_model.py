"""The engagement model: load the JSON file, compute days and money, and record everything that is missing.
Nothing is invented: a missing input produces None and an entry in `missing`, never a default price."""
import copy, datetime, json, math

TYPES = {
    "fixed_price": "Fixed price", "time_and_materials": "Time and materials", "capped_tm": "Capped time and materials",
    "managed_service": "Managed service", "staff_augmentation": "Staff augmentation", "discovery": "Discovery / proof of concept",
    "retainer": "Retainer", "outcome_based": "Outcome based",
}

# Terms each engagement type needs on top of the common sections. Text comes from meta-free field `type_terms`
# in the engagement file; a term with no text is shown as "to confirm", never written for the reader.
TYPE_TERMS = {
    "fixed_price": [],
    "time_and_materials": [("time_approval", "How time is recorded and approved"), ("forecast_reporting", "How spend is forecast and reported"),
                           ("notice_to_stop", "Notice needed to stop or reduce the work")],
    "capped_tm": [("time_approval", "How time is recorded and approved"), ("cap_warnings", "When and how the client is warned before the cap"),
                  ("at_the_cap", "What happens when the cap is reached")],
    "managed_service": [("service_description", "What the service covers"), ("volumes", "Volumes or bands the fee is based on"),
                        ("service_credits", "Service credits, or a statement that none apply"), ("service_reviews", "Service review meetings and reports")],
    "staff_augmentation": [("notice_period", "Notice period"), ("direction", "Who directs and supervises the work"),
                           ("replacement", "Replacing a person"), ("leave", "Holiday, sickness and other absence")],
    "discovery": [("questions", "Questions the work must answer"), ("decision", "The decision to be taken at the end, and by whom")],
    "retainer": [("capacity", "Capacity bought in each period"), ("roll_over", "Whether unused capacity rolls over"),
                 ("request_process", "How work is requested and prioritised")],
    "outcome_based": [("outcome", "Definition of each outcome"), ("baseline", "Baseline and how it was measured"), ("measurement", "How results are measured and with what data"),
                      ("floor_and_cap", "Minimum and maximum payment"), ("disputes", "How a disputed measurement is settled")],
}
# Types that sell people or capacity, where tasks need not belong to a deliverable.
CAPACITY_TYPES = ("staff_augmentation", "retainer")


def recurring_label(e):
    return e.get("meta", {}).get("recurring_label") or "Support"


def half_up(x):
    """Round like Excel's ROUND (halves go up), so cached values match a recalculation."""
    return int(math.floor(x + 0.5 + 1e-9))


def load(path):
    with open(path, encoding="utf8") as f:
        e = json.load(f)
    return e


def num(x):
    if x is None or x == "":
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def today():
    return datetime.date.today().isoformat()


def money(x, sym="", dp=0):
    if x is None:
        return None
    s = f"{abs(x):,.{dp}f}"
    return ("-" if x < 0 else "") + sym + s


def role_index(e):
    return {r.get("id"): r for r in e.get("roles", [])}


def expected_days(t, rounding="none"):
    o, m, p = num(t.get("optimistic")), num(t.get("likely")), num(t.get("pessimistic"))
    d = num(t.get("days"))
    if None not in (o, m, p):
        v = (o + 4 * m + p) / 6.0
    else:
        v = m if m is not None else d
    if v is None:
        return None
    if rounding == "whole":
        v = math.ceil(v - 1e-9)
    elif rounding == "half":
        v = math.ceil(v * 2 - 1e-9) / 2.0
    return v


def pert_sd(t):
    o, p = num(t.get("optimistic")), num(t.get("pessimistic"))
    return (p - o) / 6.0 if None not in (o, p) else 0.0


def tasks(e):
    for w in e.get("workstreams", []):
        for t in w.get("tasks", []):
            yield w, t


def years_n(e):
    return int(num(e.get("meta", {}).get("years")) or 0)


def compute(e, role_map=None, effort_multiplier=1.0, exclude_tasks=(), contingency_override=None):
    """Return a dict of all computed figures. role_map swaps role ids (used by scenarios)."""
    role_map = role_map or {}
    meta = e.get("meta", {})
    roles = role_index(e)
    rounding = meta.get("rounding", "none")
    N = years_n(e)
    missing = []
    rows, lab_days, lab_cost, sd2 = [], 0.0, 0.0, 0.0
    cost_total, cost_known = 0.0, True

    def role(rid, where):
        rid = role_map.get(rid, rid)
        r = roles.get(rid)
        if r is None:
            missing.append(f"{where}: role '{rid}' is not in the roles list")
            return rid, {}
        return rid, r

    for w, t in tasks(e):
        if t.get("id") in exclude_tasks:
            continue
        where = f"task {t.get('id')} '{t.get('name','')}'"
        d = expected_days(t, rounding)
        if d is not None:
            d *= effort_multiplier
        rid, r = role(t.get("role"), where)
        rate = num(r.get("sell_rate"))
        if d is None:
            missing.append(f"{where}: no effort (days)")
        if rate is None and r:
            missing.append(f"role '{rid}': no sell rate")
        c = d * rate if None not in (d, rate) else None
        cr = num(r.get("cost_rate"))
        if d is not None:
            lab_days += d
            sd2 += (pert_sd(t) * effort_multiplier) ** 2
            if cr is None:
                cost_known = False
            else:
                cost_total += d * cr
        if c is not None:
            lab_cost += c
        rows.append(dict(ws=w, task=t, role_id=rid, role=r, days=d, rate=rate, cost=c, sd=pert_sd(t)))

    over = []
    for o in e.get("overheads", []):
        pct = num(o.get("percent"))
        rid, r = role(o.get("role"), f"overhead '{o.get('name')}'")
        rate = num(r.get("sell_rate"))
        d = lab_days * pct / 100.0 if pct is not None else None
        c = d * rate if None not in (d, rate) else None
        if pct is None:
            missing.append(f"overhead '{o.get('name')}': no percent")
        cr = num(r.get("cost_rate"))
        if d is not None:
            if cr is None:
                cost_known = False
            else:
                cost_total += d * cr
        over.append(dict(item=o, role_id=rid, days=d, rate=rate, cost=c))
    over_days = sum(x["days"] or 0 for x in over)
    over_cost = sum(x["cost"] or 0 for x in over)

    cont = dict(e.get("contingency", {}))
    method = cont.get("method", "none")
    if contingency_override is not None:
        method, cont["percent"] = "percent", contingency_override
    base_days, base_cost = lab_days + over_days, lab_cost + over_cost
    blended = base_cost / base_days if base_days else 0.0
    if method not in ("percent", "pert_sd", "none"):
        missing.append(f"contingency: unknown method '{method}' (use percent, pert_sd or none)")
    if method == "percent":
        pct = num(cont.get("percent"))
        if pct is None:
            missing.append("contingency: percent method without a percent")
            c_days = c_cost = 0.0
        else:
            c_days, c_cost = base_days * pct / 100.0, base_cost * pct / 100.0
    elif method == "pert_sd":
        z = num(cont.get("z"))
        if z is None:
            missing.append("contingency: pert_sd method without z (the confidence factor)")
        c_days = (z or 0.0) * math.sqrt(sd2)
        c_cost = c_days * blended
    else:
        c_days = c_cost = 0.0

    nl = []
    for item in e.get("non_labour", []):
        amt = num(item.get("amount"))
        freq = item.get("frequency", "one_off")
        mk = num(item.get("markup_percent")) or 0.0
        if freq not in ("one_off", "monthly", "annual"):
            missing.append(f"cost '{item.get('name')}': unknown frequency '{freq}' (use one_off, monthly or annual)")
        yrs = item.get("years")
        if not yrs:
            yrs = [0] if freq == "one_off" else list(range(1, N + 1))
        if not yrs:
            missing.append(f"cost '{item.get('name')}': recurring cost but no run years (set meta.years or the cost's years)")
        frac = {str(k): v for k, v in (item.get("year_fraction") or {}).items()}
        per = {y: 0.0 for y in range(N + 1)}
        if amt is None:
            missing.append(f"cost '{item.get('name')}': no amount")
        for y in yrs:
            y = int(y)
            if y > N:
                missing.append(f"cost '{item.get('name')}': year {y} is beyond the term of {N} years")
                continue
            f = num(frac.get(str(y)))
            f = 1.0 if f is None else f
            per[y] = (amt or 0.0) * (12 if freq == "monthly" else 1) * f * (1 + mk / 100.0)
        nl.append(dict(item=item, amount=amt, per=per, total=sum(per.values()), factor=(12 if freq == "monthly" else 1), markup=mk))
        if not item.get("source"):
            missing.append(f"cost '{item.get('name')}': no source")

    sup = []
    for s in e.get("support", []):
        where = f"support '{s.get('name')}'"
        h, dpy = num(s.get("hours_per_day")), num(s.get("days_per_year"))
        sh, pps = num(s.get("shift_hours")), num(s.get("people_per_shift"))
        rid, r = role(s.get("role"), where)
        rate = num(r.get("sell_rate"))
        mult = num(s.get("day_multiplier")) or 1.0
        full = None
        if None in (h, dpy, sh, pps) or not sh:
            missing.append(f"{where}: needs hours_per_day, days_per_year, shift_hours and people_per_shift")
        else:
            full = dpy * math.ceil(h / sh - 1e-9) * pps
        yrs = [int(y) for y in (s.get("years") or range(1, N + 1))]
        frac = {str(k): v for k, v in (s.get("year_fraction") or {}).items()}
        per_days, per = {y: 0.0 for y in range(N + 1)}, {y: 0.0 for y in range(N + 1)}
        extras = []
        if not yrs:
            missing.append(f"{where}: no years it runs in (set meta.years or the block's years)")
        for y in yrs:
            if y > N:
                missing.append(f"{where}: year {y} is beyond the term")
                continue
            f = num(frac.get(str(y)))
            f = 1.0 if f is None else f
            days = half_up(full * f) if full is not None else 0
            per_days[y] += days
            per[y] += days * (rate or 0) * mult
        for x in s.get("extra", []):
            xr_id, xr = role(x.get("role"), where)
            xrate = num(xr.get("sell_rate"))
            xd = num(x.get("days_per_year"))
            xper, xpd = {y: 0.0 for y in range(N + 1)}, {y: 0 for y in range(N + 1)}
            for y in yrs:
                if y > N:
                    continue
                f = num(frac.get(str(y)))
                f = 1.0 if f is None else f
                xpd[y] = half_up((xd or 0) * f)
                xper[y] = xpd[y] * (xrate or 0)
                per[y] += xper[y]
            if xd is None or xrate is None:
                missing.append(f"{where} extra '{x.get('name')}': needs days_per_year and a role with a sell rate")
            extras.append(dict(item=x, role_id=xr_id, rate=xrate, days=xd, per=xper, per_days=xpd))
        if rate is None and r:
            missing.append(f"role '{rid}': no sell rate")
        cr = num(r.get("cost_rate"))
        total_days = sum(per_days.values())
        if cr is None and total_days:
            cost_known = False
        else:
            cost_total += total_days * (cr or 0)
        for x in extras:
            xr = roles.get(x["role_id"], {})
            xcr = num(xr.get("cost_rate"))
            xdays = sum(x["per_days"].values())
            if xcr is None and xdays:
                cost_known = False
            else:
                cost_total += xdays * (xcr or 0)
        sup.append(dict(item=s, role_id=rid, rate=rate, mult=mult, full=full, per_days=per_days, per=per, extras=extras, total=sum(per.values())))

    build_labour = lab_cost + over_cost + c_cost
    annual = []
    for y in range(N + 1):
        one = sum(x["per"][y] for x in nl)
        s = sum(x["per"][y] for x in sup)
        annual.append(dict(year=y, labour=lab_cost if y == 0 else 0.0, overhead=over_cost if y == 0 else 0.0,
                           contingency=c_cost if y == 0 else 0.0, other=one, support=s,
                           total=(build_labour if y == 0 else 0.0) + one + s))
    total = sum(a["total"] for a in annual)
    options = [dict(item=o, amount=num(o.get("amount"))) for o in e.get("price_options", [])]
    for o in options:
        if o["amount"] is None:
            missing.append(f"option '{o['item'].get('name')}': no amount")
    if not rows and not sup and not nl:
        missing.append("nothing is priced: no tasks, support blocks or other costs")
    tax_rate = num(meta.get("tax_rate"))
    pass_cost = sum(x["total"] for x in nl)
    return dict(rows=rows, overheads=over, lab_days=lab_days, lab_cost=lab_cost, over_days=over_days, over_cost=over_cost,
                cont_method=method, cont_days=c_days, cont_cost=c_cost, build_labour=build_labour, blended=blended,
                non_labour=nl, support=sup, annual=annual, total=total, options=options,
                options_total=sum(o["amount"] or 0 for o in options), tax=(total * tax_rate / 100.0 if tax_rate is not None else None),
                tax_rate=tax_rate, missing=sorted(set(missing)), N=N,
                cost_known=cost_known, internal_labour_cost=cost_total, other_total=pass_cost,
                support_total=sum(x["total"] for x in sup))


def scenarios(e):
    out = []
    for s in e.get("scenarios", []):
        c = compute(e, role_map=s.get("role_map"), effort_multiplier=num(s.get("effort_multiplier")) or 1.0,
                    exclude_tasks=tuple(s.get("exclude_tasks") or ()), contingency_override=num(s.get("contingency_percent")))
        out.append((s, c))
    return out


def strip_internal(e):
    """A copy with internal-only fields removed, for client-facing outputs."""
    c = copy.deepcopy(e)
    for r in c.get("roles", []):
        r.pop("cost_rate", None)
    c.pop("internal_notes", None)
    return c
