#!/usr/bin/env python3
"""Check an engagement file, and optionally a SOW or workbook, before anything leaves the team.

  python3 check.py engagement.json
  python3 check.py --doc out/SOW.docx engagement.json     # wording, placeholders, leaked internal terms, totals
  python3 check.py --doc any.docx                          # review a document with no engagement file
  add --strict to exit 1 if any HIGH finding remains

Severity: HIGH could cause a wrong price, a broken promise or a leak. MEDIUM a reviewer will challenge. LOW polish."""
import argparse, datetime, html, os, re, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _model as M

VAGUE = [r"best (endeavou?rs|efforts)", r"as (and when )?required", r"as needed", r"\betc\b\.?", r"and/or", r"\bunlimited\b", r"all necessary", r"\bguarantee[sd]?\b",
         r"\bany and all\b", r"world.class", r"seamless(ly)?", r"where possible", r"\bshould be able\b", r"\bappropriate\b"]
INTERNAL = [r"\bINTERNAL\b", r"\bmargin\b", r"cost rate", r"internal (note|only)", r"do not (share|send)", r"\bTBC\b", r"\bTBD\b", r"\bXX+\b", r"lorem ipsum", r"\[insert"]
DATE = re.compile(r"\b\d{1,2} (January|February|March|April|May|June|July|August|September|October|November|December) \d{4}\b")


def text_of(path):
    p = path.lower()
    if p.endswith(".docx"):
        z = zipfile.ZipFile(path)
        xml = z.read("word/document.xml").decode("utf8", "ignore")
        paras = re.findall(r"<w:p[ >].*?</w:p>", xml, re.S)
        t = [html.unescape("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", q))) for q in paras]
        flags = dict(comments=any(n == "word/comments.xml" for n in z.namelist()), tracked=bool(re.search(r"<w:(ins|del) ", xml)),
                     orange=xml.upper().count('W:VAL="E26B0A"') + xml.upper().count('W:COLOR W:VAL="E26B0A"'))
        return t, flags
    if p.endswith(".xlsx"):
        z = zipfile.ZipFile(path)
        t = []
        for n in z.namelist():
            if re.match(r"xl/(sharedStrings|worksheets/sheet\d+)\.xml$", n):
                t += [html.unescape(x) for x in re.findall(r"<t[^>]*>([^<]*)</t>", z.read(n).decode("utf8", "ignore"))]
        nums = []
        for n in z.namelist():
            if re.match(r"xl/worksheets/sheet\d+\.xml$", n):
                nums += re.findall(r"<v>([0-9.]+)</v>", z.read(n).decode("utf8", "ignore"))
        return t, dict(comments=any("comments" in n for n in z.namelist()), tracked=False, orange=0, numbers=nums)
    return open(path, encoding="utf8", errors="ignore").read().splitlines(), dict(comments=False, tracked=False, orange=0)


def check_model(e, add):
    meta = e.get("meta", {})
    c = M.compute(e)
    t = meta.get("type")
    if t not in M.TYPES:
        add("HIGH", f"meta.type '{t}' is not one of {', '.join(M.TYPES)}")
    for k in ("engagement_name", "client", "supplier", "currency"):
        if not meta.get(k):
            add("HIGH", f"meta.{k} is empty")
    if M.num(meta.get("tax_rate")) is None:
        add("LOW", "tax rate not given: state clearly that prices exclude tax")
    for m in c["missing"]:
        add("HIGH", m)
    dels = {d.get("id") for d in e.get("deliverables", [])}
    used = set()
    capacity = t in M.CAPACITY_TYPES
    for x in c["rows"]:
        task = x["task"]
        d = task.get("deliverable")
        if not d and capacity:
            pass
        elif not d:
            add("MEDIUM", f"task {task.get('id')} has no deliverable: priced work nobody was promised")
        elif d not in dels:
            add("HIGH", f"task {task.get('id')} points to unknown deliverable {d}")
        used.add(d)
        if not task.get("basis"):
            add("MEDIUM", f"task {task.get('id')} has no basis of estimate")
        o, m, p = (M.num(task.get(k)) for k in ("optimistic", "likely", "pessimistic"))
        if None not in (o, m, p) and not (o <= m <= p):
            add("HIGH", f"task {task.get('id')}: optimistic <= likely <= pessimistic is not true")
    for d in e.get("deliverables", []):
        if d.get("id") not in used:
            add("HIGH", f"deliverable {d.get('id')} '{d.get('name')}' has no effort: promised but not priced")
        if not d.get("acceptance_criteria"):
            add("HIGH" if t == "fixed_price" else "MEDIUM", f"deliverable {d.get('id')} has no acceptance criteria")
    ids = [x["task"].get("id") for x in c["rows"]]
    if len(ids) != len(set(ids)):
        add("HIGH", "duplicate task ids")
    ms = e.get("milestones", [])
    if t in ("fixed_price", "discovery", "outcome_based"):
        pcs = [M.num(m.get("percent")) for m in ms]
        if not ms:
            add("HIGH", "fixed price without payment milestones")
        elif any(p is None for p in pcs):
            add("HIGH", "a milestone has no percentage")
        elif abs(sum(pcs) - 100) > 0.01:
            add("HIGH", f"milestone percentages add to {sum(pcs):g}, not 100")
    if t == "capped_tm":
        cap = M.num(meta.get("cap"))
        if cap is None:
            add("HIGH", "capped T&M without a cap")
        elif c["total"] > cap:
            add("HIGH", f"forecast {c['total']:,.0f} is above the cap {cap:,.0f}")
    if c["cont_method"] == "none" and t in ("fixed_price", "discovery") and not e.get("contingency", {}).get("reason"):
        add("MEDIUM", "fixed price with no contingency and no stated reason")
    if c["cont_method"] != "none" and not e.get("contingency", {}).get("reason"):
        add("LOW", "contingency has no reason recorded")
    if c["rows"] and t != "staff_augmentation" and not e.get("overheads") and not re.search(r"project manag|delivery manag|scrum master", " ".join(x["task"].get("name", "") for x in c["rows"]), re.I):
        add("MEDIUM", "no project management effort found (task or overhead)")
    allnames = " ".join(x["task"].get("name", "") for x in c["rows"]).lower()
    work = (("test", "testing"), ("train|handover|knowledge", "training or handover"), ("secur", "security"))
    for word, label in (work if c["rows"] and t not in M.CAPACITY_TYPES + ("discovery",) else ()):
        if not re.search(word, allnames):
            add("LOW", f"no {label} activity in the work breakdown: confirm it is not needed")
    for key, label in (("assumptions", "assumptions"), ("exclusions", "exclusions"), ("dependencies", "dependencies")):
        if not e.get(key):
            add("MEDIUM", f"no {label} recorded")
    for a in e.get("assumptions", []):
        if not a.get("owner") or not a.get("impact_if_wrong"):
            add("LOW", f"assumption {a.get('id')} needs an owner and an effect if wrong")
    today = datetime.date.today()
    for x in c["non_labour"]:
        it = x["item"]
        co = it.get("checked_on")
        if not co:
            add("MEDIUM", f"cost '{it.get('name')}': no date the price was checked")
        else:
            try:
                age = (today - datetime.date.fromisoformat(co)).days
                if age > 90:
                    add("MEDIUM", f"cost '{it.get('name')}': price read {age} days ago, re-check")
            except ValueError:
                add("LOW", f"cost '{it.get('name')}': checked_on is not YYYY-MM-DD")
    for r in e.get("roles", []):
        if M.num(r.get("sell_rate")) is not None and not r.get("rate_source"):
            add("MEDIUM", f"role {r.get('id')}: rate has no source")
    for s in c["support"]:
        h, sh, pps, dpy = (M.num(s["item"].get(k)) for k in ("hours_per_day", "shift_hours", "people_per_shift", "days_per_year"))
        if s["full"] and h and h >= 24 and dpy and dpy >= 364:
            add("MEDIUM", f"support '{s['item'].get('name')}': round-the-clock cover is {s['full']:.0f} shifts a year; confirm enough people for the rota (commonly 5 or more for one per shift) and who covers leave")
        if s["item"].get("shift_hours") and sh and h and sh > h:
            add("MEDIUM", f"support '{s['item'].get('name')}': shift is longer than the hours covered, so a full shift is priced for part cover")
    for key, label in M.TYPE_TERMS.get(t, []):
        if not (e.get("type_terms") or {}).get(key):
            add("MEDIUM", f"type_terms.{key} is empty: {label.lower()}")
    if c["support"] and not capacity and not e.get("service_levels"):
        add("MEDIUM", "support is priced but there are no severity levels or response targets")
    if e.get("service_levels") and not c["support"]:
        add("HIGH", "service levels are promised but no support is priced")
    if e.get("exit") is None or not e.get("exit"):
        add("LOW", "no exit or handover section")
    budget = M.num(e.get("client_context", {}).get("budget_stated"))
    if budget is not None:
        if c["total"] > budget * 1.15:
            add("MEDIUM", f"price {c['total']:,.0f} is more than 15 % above the client's stated budget {budget:,.0f}: explain or offer a leaner scenario")
        if not e.get("client_context", {}).get("budget_source"):
            add("LOW", "client budget has no source")
    if (meta.get("status") or "").lower() == "final":
        if c["missing"]:
            add("HIGH", "status is final but inputs are missing")
        pend = [a.get("name") or a.get("role") for a in e.get("approvals", []) if (a.get("status") or "").lower() != "approved"]
        if not e.get("approvals"):
            add("HIGH", "status is final with no recorded approvals")
        elif pend:
            add("HIGH", f"status is final but approval pending from: {', '.join(str(p) for p in pend)}")
        if e.get("open_items"):
            add("HIGH", "status is final with open items")
    txt = " | ".join(str(v) for v in walk_strings(e))
    for pat in VAGUE:
        m = re.search(pat, txt, re.I)
        if m:
            add("MEDIUM", f"vague or absolute wording in the engagement file: '{m.group(0)}'")
    if meta.get("start_basis", "relative") == "relative":
        d = DATE.search(" ".join(str(m.get("timing", "")) for m in ms))
        if d:
            add("MEDIUM", f"calendar date in a milestone ('{d.group(0)}') while timing is relative to the start")
    return c


def walk_strings(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("cost_rate", "internal_notes"):
                continue
            yield from walk_strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk_strings(v)
    elif isinstance(o, str):
        yield o


def check_doc(path, e, add):
    t, flags = text_of(path)
    blob = "\n".join(t)
    name = os.path.basename(path)
    final = bool(e) and (e.get("meta", {}).get("status") or "").lower() == "final"
    sev_final = "HIGH" if final else "MEDIUM"
    if flags["comments"]:
        add("HIGH", f"{name}: contains comments")
    if flags["tracked"]:
        add("HIGH", f"{name}: contains tracked changes")
    n = len(re.findall(r"\[To confirm", blob))
    if n:
        add(sev_final, f"{name}: {n} '[To confirm]' placeholders")
    if final and re.search(r"\bDRAFT\b", blob):
        add("HIGH", f"{name}: says DRAFT although status is final")
    for pat in INTERNAL:
        hits = re.findall(pat, blob, re.I if pat != r"\bINTERNAL\b" else 0)
        if hits and "INTERNAL" not in name:
            add("HIGH", f"{name}: internal or unfinished wording '{re.search(pat, blob, re.I).group(0)}' ({len(hits)}x)")
    for pat in VAGUE:
        found = [x for x in t if re.search(pat, x, re.I)]
        if found:
            add("MEDIUM", f"{name}: vague or absolute wording '{re.search(pat, found[0], re.I).group(0)}' in: {found[0][:90]}")
    if e:
        c = M.compute(e)
        sym = e.get("meta", {}).get("currency_symbol", "")
        if name.lower().endswith(".docx") and c["total"]:
            if M.money(c["total"], sym) not in blob:
                add("HIGH", f"{name}: the total {M.money(c['total'], sym)} from the engagement file does not appear (document out of date?)")
        sells = {M.num(r.get("sell_rate")) for r in e.get("roles", [])}
        for r in e.get("roles", []):
            cr = M.num(r.get("cost_rate"))
            if cr is not None and cr not in sells and "INTERNAL" not in name:
                forms = {f"{cr:,.0f}", f"{cr:.0f}"}
                if cr >= 100 and any(re.search(rf"(?<![\d,]){re.escape(f)}(?![\d,])", blob) for f in forms):
                    add("HIGH", f"{name}: a number equal to the cost rate of role {r.get('id')} appears: check for a leak")
        if name.lower().endswith(".xlsx") and "INTERNAL" not in name:
            values = {float(x) for x in flags.get("numbers", [])}
            for r in e.get("roles", []):
                cr = M.num(r.get("cost_rate"))
                if cr is not None and cr not in sells and cr >= 100 and cr in values:
                    add("MEDIUM", f"{name}: a cell holds the same number as the cost rate of role {r.get('id')}: check it is not a leak")
        dels = [d for d in e.get("deliverables", []) if d.get("name") and d.get("name") not in blob]
        if name.lower().endswith(".docx"):
            for d in dels:
                add("HIGH", f"{name}: deliverable '{d.get('name')}' is missing")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("engagement", nargs="?"); ap.add_argument("--doc", action="append", default=[]); ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    if not a.engagement and not a.doc:
        ap.error("give an engagement file or --doc")
    findings = []
    add = lambda s, m: findings.append((s, m))
    e = M.load(a.engagement) if a.engagement else None
    if e and not a.doc:
        check_model(e, add)
    for d in a.doc:
        check_doc(d, e, add)
    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    findings = sorted(set(findings), key=lambda f: (order[f[0]], f[1]))
    for s, m in findings:
        print(f"{s:6} {m}")
    cnt = {k: sum(1 for f in findings if f[0] == k) for k in order}
    print(f"\nHIGH {cnt['HIGH']}  MEDIUM {cnt['MEDIUM']}  LOW {cnt['LOW']}")
    if a.strict and cnt["HIGH"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
