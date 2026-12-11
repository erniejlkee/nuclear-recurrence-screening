#!/usr/bin/env python3
"""
backtest_stage1_sensitivity.py  (added 2026-10-16, r7_rc6; responds to rc6 review)
=================================================================================

Sensitivity checks on the Stage-1 demonstration in backtest_stage1.py, which it
imports unchanged. Three questions raised in review (M. Albati, rc6):

  1. Query leakage. The published query contains 'chloride' (and 'weld-residual',
     'tensile'), which were the SCC preconditions identified by STP's own 1999
     failure analysis. Variant B drops them and keeps only attributes available
     from pre-cutoff design data (material, fluid, weld, component type).
  2. Corpus date. backtest_stage1.py admits a record by its document date.
     Variant C admits it only if BOTH the document date and the date encoded in
     its ADAMS accession number (MLyyDDD...) are on or before the cutoff.
     (The accession-encoded date is when the accession number was assigned; the
     ADAMS public-release date is not in the database and is not tested here.)
  3. Rank context. Reports the number of mechanism families scored, the rank of
     the recurred family, and any tie at its score.

Also reports several multi-term keyword baselines over the same corpus, as a
less naive stand-in for an informed engineer's search. They run over the
database only (34 records from 2026-12-11), NOT over ADAMS, so they do not estimate ADAMS recall.

Usage:  python3 backtest_stage1_sensitivity.py
"""
from __future__ import annotations
import datetime as dt
import importlib.util
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("b1", os.path.join(HERE, "backtest_stage1.py"))
b1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b1)

TARGET = "Stress-corrosion cracking"
QUERY_A = set(b1.QUERY_TOKENS)
QUERY_B = QUERY_A - {"chloride", "weld-residual", "tensile"}


def acc_date(r):
    m = re.match(r"^ML(\d{2})(\d{3})", str(r.get("adams") or ""))
    if not m:
        return None
    yy = int(m.group(1))  # ML99... was assigned in 1999; ML00... onward is 20yy
    return dt.date((1900 if yy >= 90 else 2000) + yy, 1, 1) + dt.timedelta(days=int(m.group(2)) - 1)


def corpus(recs, use_accession):
    out = []
    for r in recs:
        d = b1.doc_date(r)
        if d is None or d > b1.CUTOFF:
            continue
        if use_accession:
            a = acc_date(r)
            if a is not None and a > b1.CUTOFF:
                continue
        out.append((d, r))
    return out


def rank(mechs, corp, query):
    rows = []
    for m in mechs:
        ov = query & b1.tokens(" ".join(m.get("preconditions", [])))
        hits = [r for _, r in corp if r.get("mechanism_family") == m["family"]]
        rows.append((len(ov), len(hits), m["family"], sorted(ov)))
    rows.sort(key=lambda x: (-x[0], -x[1]))
    return rows


def report(name, mechs, corp, query):
    rows = rank(mechs, corp, query)
    scored = [r for r in rows if r[0] > 0]
    pos = [i for i, r in enumerate(rows) if r[2] == TARGET][0]
    tgt = rows[pos]
    ties = [r[2] for r in rows if r[0] == tgt[0] and r[2] != TARGET]
    print(f"--- {name}: |F_t| = {len(corp)}; query = {sorted(query)}")
    print(f"    {len(mechs)} families, {len(scored)} with nonzero overlap; "
          f"'{TARGET}' rank {pos + 1}, overlap {tgt[0]} {tgt[3]}, "
          f"{tgt[1]} pre-cutoff precedent(s); ties at that overlap: {ties or 'none'}")
    for i, r in enumerate(scored[:4], 1):
        print(f"      {i}. {r[2]}  overlap {r[0]}, precedents {r[1]}")


def keyword(corp, terms):
    return [r for _, r in corp if all(t in json.dumps(r).lower() for t in terms)]


def main():
    recs = json.load(open(os.path.join(HERE, "nrc_leaks.json"), encoding="utf-8"))
    mechs = json.load(open(os.path.join(HERE, "nrc_mechanisms.json"), encoding="utf-8"))["mechanisms"]
    cA, cC = corpus(recs, False), corpus(recs, True)
    report("A  published (document date, full query)", mechs, cA, QUERY_A)
    report("B  design-only query (no chloride / weld-residual / tensile)", mechs, cA, QUERY_B)
    report("C  accession-date filter, full query", mechs, cC, QUERY_A)
    report("B+C design-only query, accession-date filter", mechs, cC, QUERY_B)
    print("\n--- keyword baselines over the same corpus (variant A corpus)")
    for terms in (["rwst"], ["stainless", "tank"], ["stainless", "crack"],
                  ["borated", "crack"], ["stainless", "weld", "crack"]):
        hits = keyword(cA, terms)
        rel = [r for r in hits if r.get("mechanism_family") == TARGET]
        print(f"    {' AND '.join(terms):28s} -> {len(hits):2d} records, {len(rel)} SCC")


if __name__ == "__main__":
    main()
