#!/usr/bin/env python3
"""
screen_plant.py
===============

Per-plant mechanism applicability screener (see ufsar_gating_design.md).

Joins the UFSAR design-data layer (plant_design) to the mechanism gates
(mechanism_gates) in nrc_leaks.sqlite and resolves every mechanism family to
one of:

    ELEVATED              design attributes match the mechanism's preconditions
    REDUCED (control)     a credited control addresses it - verify its reach
    EXCLUDED (structural) a required precondition is physically absent by design
    UNKNOWN               no relevant design data extracted yet (the default -
                          absence of data is never absence of hazard)

plus a CONFLICT flag whenever a reduced/excluded result contradicts an actual
event record in the corpus at that plant (or, with --fleet, at any plant for
the same component class). A conflict is a finding, not noise: the design data
is stale, the control under-performed, or the record teaches a local condition
the UFSAR does not capture.

Provisional design attributes (verified=0) are honored but every line they
influence is marked PROVISIONAL.

Usage:
    python3 screen_plant.py --list
    python3 screen_plant.py "South Texas Project" RWST
    python3 screen_plant.py "South Texas Project" RWST --fleet
"""

from __future__ import annotations
import argparse
import os
import sqlite3
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "nrc_leaks.sqlite")

# status precedence when several gates fire (a structural exclusion is
# reported even if other gates also fired, but conflicts override silence)
W = 78


def _wrap(s, indent="      "):
    return "\n".join(
        textwrap.wrap(s, W, initial_indent=indent, subsequent_indent=indent)
    )


def gate_fires(test, values, attr_value):
    """Evaluate a gate test against an attribute value (case-insensitive).

    Boolean attributes are stored as text; truthy = yes/true/1.
    'lacks_all' fires only when the attribute EXISTS and matches none of the
    values - a missing attribute never fires any gate (stays UNKNOWN).
    """
    v = (attr_value or "").strip().lower()
    vals = [x.strip().lower() for x in (values or "").split("|") if x.strip()]
    truthy = v in ("yes", "true", "1")
    if test == "exists":
        return True
    if test == "is_true":
        return truthy
    if test == "is_false":
        return v in ("no", "false", "0")
    if test == "contains_any":
        return any(x in v for x in vals)
    if test == "lacks_all":
        return bool(v) and not any(x in v for x in vals)
    raise SystemExit(f"unknown gate test: {test!r}")


def screen(con, plant, component, fleet=False):
    attrs = con.execute(
        "SELECT attr_key, attr_value, ufsar_section, ufsar_rev, source,"
        " verified, basis, superseded, note"
        " FROM plant_design WHERE plant=? AND component=?",
        (plant, component),
    ).fetchall()
    # superseded rows (earlier UFSAR revisions, kept for change history)
    # never fire gates -- only the current value screens
    by_key = {a[0]: a for a in attrs if not a[7]}

    funcs = con.execute(
        "SELECT function, ts_lco, ufsar_section, source, verified, note"
        " FROM plant_functions WHERE plant=? AND component=?",
        (plant, component)).fetchall()
    conns = con.execute(
        "SELECT connected_system, interface, role, source, verified, note"
        " FROM plant_connections WHERE plant=? AND component=?",
        (plant, component)).fetchall()
    states = con.execute(
        "SELECT state, conditions, frequency, mechanism_relevance, source,"
        " verified, note FROM plant_states WHERE plant=? AND component=?",
        (plant, component)).fetchall()
    anchors = con.execute(
        "SELECT analysis, parameter, value, threatened_by, source, verified,"
        " note FROM plant_anchors WHERE plant=? AND component=?",
        (plant, component)).fetchall()

    mechs = con.execute(
        "SELECT family, in_corpus, summary, preconditions FROM mechanisms"
    ).fetchall()

    results = []
    for family, in_corpus, summary, precond in mechs:
        gates = con.execute(
            "SELECT attr_key, test, test_values, gate_type, effect, rationale"
            " FROM mechanism_gates WHERE family=?",
            (family,),
        ).fetchall()

        fired = []  # (effect, gate_type, attr_key, attr_row, rationale)
        for attr_key, test, test_values, gate_type, effect, rationale in gates:
            row = by_key.get(attr_key)
            if row is None:
                continue
            if gate_fires(test, test_values, row[1]):
                fired.append((effect, gate_type, attr_key, row, rationale))

        excludes = [f for f in fired if f[0] == "excludes"]
        reduces = [f for f in fired if f[0] == "reduces"]
        elevates = [f for f in fired if f[0] == "elevates"]

        if excludes:
            status = "EXCLUDED (structural)"
        elif elevates and reduces:
            status = "ELEVATED, control credited"
        elif elevates:
            status = "ELEVATED"
        elif reduces:
            status = "REDUCED (control-dependent)"
        elif gates and any(g[0] in by_key for g in gates):
            status = "no gate fired - UNKNOWN"
        else:
            status = "UNKNOWN (no design data)"

        # conflict check: a record of this mechanism in the corpus while the
        # screen says reduced/excluded
        if fleet:
            recs = con.execute(
                "SELECT plant, doc_number, adams, event_date FROM leaks"
                " WHERE mechanism_family=? AND tank_type=?",
                (family, component),
            ).fetchall()
        else:
            recs = con.execute(
                "SELECT plant, doc_number, adams, event_date FROM leaks"
                " WHERE mechanism_family=? AND plant LIKE ?",
                (family, f"%{plant}%"),
            ).fetchall()
        conflict = recs if (excludes or reduces) else []
        confirms = recs if elevates and not (excludes or reduces) else []

        provisional = any(f[3][5] == 0 for f in fired)
        # safety-analysis anchors this mechanism attacks (FMEA effect column):
        # named-family match always attaches; 'any leakage/flaw' anchors
        # attach only when the mechanism screens elevated (noise control)
        threatened = []
        for an in anchors:
            tb = (an[3] or "").lower()
            if family.lower() in tb:
                threatened.append(an)
            elif "any" in tb and elevates and not excludes:
                threatened.append(an)
        results.append(
            dict(family=family, status=status, fired=fired, records=recs,
                 conflict=conflict, confirms=confirms,
                 provisional=provisional, threatened=threatened)
        )
    return attrs, funcs, conns, anchors, states, results


ORDER = {"ELEVATED": 0, "ELEVATED, control credited": 0,
         "REDUCED (control-dependent)": 1,
         "UNKNOWN (no design data)": 2, "no gate fired - UNKNOWN": 2,
         "EXCLUDED (structural)": 3}


def report(plant, component, attrs, funcs, conns, anchors, states, results,
           fleet):
    print("=" * W)
    print(f"Mechanism screening: {plant} - {component}")
    print("=" * W)
    if funcs:
        print("\nProtection function(s) - what failure would take away:")
        for fn, lco, sec, src, ver, note in funcs:
            flag = "" if ver else "  [PROVISIONAL]"
            lcos = f" ({lco})" if lco else ""
            print(f"  {fn}{lcos}   [{src or sec or 'no source'}]{flag}")
            if note:
                print(_wrap(note, "      "))
    if conns:
        print("\nConnected systems (FMEA boundary - the record says failures"
              " concentrate here):")
        for sys_, iface, role, src, ver, note in conns:
            flag = "" if ver else "  [PROVISIONAL]"
            r = f" {{{role}}}" if role else ""
            print(f"  {sys_}  <{iface}>{r}   [{src or 'no source'}]{flag}")
            if note:
                print(_wrap(note, "      "))
    if states:
        print("\nOperating states (duty cycle - what static attributes"
              " miss):")
        for st, cond, freq, mrel, src, ver, note in states:
            flag = "" if ver else "  [PROVISIONAL]"
            print(f"  {st}   [{src or 'no source'}]{flag}")
            print(_wrap(f"conditions: {cond}" + (f"; frequency: {freq}"
                                                 if freq else ""), "      "))
            if mrel:
                print(_wrap(f"mechanism relevance: {mrel}", "      "))
            if note:
                print(_wrap(note, "      "))
    if anchors:
        print("\nSafety-analysis anchors (design inputs degradation can"
              " invalidate):")
        for an, par, val, tb, src, ver, note in anchors:
            flag = "" if ver else "  [PROVISIONAL]"
            print(f"  {an}: {par} = {val}   [{src or 'no source'}]{flag}")
            print(f"      threatened by: {tb}")
            if note:
                print(_wrap(note, "      "))
    print("\nDesign data (plant_design):")
    if not attrs:
        print("  none extracted - every mechanism remains UNKNOWN.")
    history = []
    for k, v, sec, rev, src, ver, basis, sup, note in attrs:
        if sup:
            history.append((k, v, sec, rev, src))
            continue
        flag = "" if ver else "  [PROVISIONAL - verify before relying on this]"
        cite = "; ".join(x for x in (
            f"UFSAR {sec}" + (f" Rev {rev}" if rev else "") if sec else "",
            src) if x)
        b = f" [{basis}]" if basis else ""
        print(f"  {k} = {v}{b}   ({cite or 'no source'}){flag}")
    if history:
        print("\n  Revision history (superseded values - do not screen,"
              " do compare):")
        for k, v, sec, rev, src in history:
            cite = "; ".join(x for x in (
                f"UFSAR {sec}" + (f" Rev {rev}" if rev else "") if sec else "",
                src) if x)
            print(f"    {k} was: {v}   ({cite or 'no source'})")

    print("\nMechanism resolution:")
    for r in sorted(results, key=lambda r: ORDER.get(r["status"], 2)):
        tag = " [PROVISIONAL]" if r["provisional"] else ""
        head = f"\n  {r['family']}: {r['status']}{tag}"
        if r["conflict"]:
            head += "   ** CONFLICT WITH RECORD **"
        print(head)
        for effect, gtype, key, row, rationale in r["fired"]:
            ver = "" if row[5] else " (provisional attribute)"
            print(f"    - {effect} via {gtype} gate on '{key}'{ver}")
            print(_wrap(rationale))
        for an, par, val, tb, src, ver, note in r.get("threatened", []):
            print(_wrap(f"-> attacks analysis anchor: {an} ({par} = {val})",
                        "    "))
        for p, doc, adams, date in r["confirms"]:
            print(f"    corpus confirms: {p} {date} ({doc}, {adams})")
        for p, doc, adams, date in r["conflict"]:
            print(_wrap(
                f"!! record contradicts the screen: {p} {date} ({doc}, "
                f"{adams}). Do not suppress - the control under-performed, "
                f"the design data is stale, or a local condition defeats "
                f"the documented design basis.", "    "))

    print("\n" + "-" * W)
    print(_wrap(
        "Reading the output: EXCLUDED applies only to structurally absent "
        "preconditions, per the cited design data and revision - re-open on "
        "modification. REDUCED never means retired: verify the control's "
        "actual reach. UNKNOWN means the design data has not been extracted, "
        "not that the mechanism is inapplicable.", ""))
    if not fleet:
        print(_wrap(
            "Tip: --fleet widens the conflict/confirmation check to the same "
            "component class across all plants in the corpus.", ""))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[4])
    ap.add_argument("plant", nargs="?")
    ap.add_argument("component", nargs="?")
    ap.add_argument("--fleet", action="store_true",
                    help="check conflicts against the whole fleet for this "
                         "component class, not just this plant")
    ap.add_argument("--list", action="store_true",
                    help="list plants/components with design data")
    args = ap.parse_args(argv)

    con = sqlite3.connect(DB)
    try:
        if args.list or not (args.plant and args.component):
            rows = con.execute(
                "SELECT DISTINCT plant, component, COUNT(*),"
                " SUM(verified=0) FROM plant_design"
                " GROUP BY plant, component").fetchall()
            print("Plants/components with extracted design data:")
            for p, c, n, prov in rows:
                print(f"  {p} - {c}: {n} attributes"
                      + (f" ({prov} provisional)" if prov else ""))
            if not rows:
                print("  none - populate ufsar_design.json and rebuild.")
            return 0
        attrs, funcs, conns, anchors, states, results = screen(
            con, args.plant, args.component, args.fleet)
        report(args.plant, args.component, attrs, funcs, conns, anchors,
               states, results, args.fleet)
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
