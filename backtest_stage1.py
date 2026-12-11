#!/usr/bin/env python3
"""
backtest_stage1.py
==================

Minimal, fully transparent Stage-1 back-test demonstration for the
recurrence screener ("Learning From the Record", Section: back-test).

Case: South Texas Project Unit 1 RWST, new leak indications found on
20 September 2011. Cutoff t = 2011-08-31. The public corpus F_t is
reconstructed from nrc_leaks.json by document date: ONLY records whose
source document is dated <= t are admitted. The database holds one record
per event, each cited to the primary document its facts came from
(rule 11e), so a record enters F_t when that document does.

Revised 2026-12-11: the STP sequence was previously one merged record
compiled from IN 2013-18 (2013), which the date filter excluded. It is now
four records (1997, 1999, 2011, 2012), each from its own docketed source.
The script prints computed results only; it draws no conclusions.

Screener: a deliberately simple structured precondition match (no LLM, no
embeddings). The query is the component's attribute set; each mechanism
family in nrc_mechanisms.json is scored by precondition-token overlap;
families are then ranked by (overlap, number of pre-cutoff precedent
records). Baseline: the status-quo component-keyword search ("RWST").

Nothing is invented: every retrieved precedent carries its own document
reference, and the as-of-time rule is enforced mechanically.

Usage:  python3 backtest_stage1.py
"""

from __future__ import annotations
import json
import os
import re
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
CUTOFF = date(2011, 8, 31)

# ----- the query: STP Unit 1 RWST attributes as known at t ---------------
# (ASME III Class 2 welded austenitic stainless tank, borated water,
#  floor-to-shell weld, weld-residual/sustained tensile stress, indoor.)
QUERY_TOKENS = {
    "austenitic", "stainless", "304", "316",
    "borated", "chloride",
    "weld", "weld-residual", "tensile",
    "tank",
}
KEYWORD_BASELINE = "rwst"
CASE_PLANT = "South Texas"


def doc_date(rec: dict) -> date | None:
    """Best-effort document date: doc_date field, else decode the accession.

    Modern ADAMS accessions encode year + Julian day (MLyyDDD...);
    legacy microfiche accessions begin yymmdd. Year-only strings resolve
    to Dec 31 (conservative: keeps a record OUT of F_t unless its year
    clearly precedes the cutoff year... actually Dec 31 of that year)."""
    s = str(rec.get("doc_date") or "").strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.match(r"^(\d{4})-(\d{2})$", s)
    if m:
        return date(int(m.group(1)), int(m.group(2)), 28)
    a = str(rec.get("adams") or "")
    m = re.match(r"^ML(\d{2})(\d{3})", a)
    if m:  # MLyyDDD: Julian day DDD of year yy (ML99... is 1999; ML00... onward is 20yy)
        import datetime as _dt
        yy = int(m.group(1))
        return (_dt.date((1900 if yy >= 90 else 2000) + yy, 1, 1)
                + _dt.timedelta(days=int(m.group(2)) - 1))
    m = re.match(r"^(\d{2})(\d{2})(\d{2})\d{4}$", a)
    if m:  # legacy yymmdd...
        return date(1900 + int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.match(r"^(\d{4})$", s)
    if m:
        return date(int(m.group(1)), 12, 31)
    return None


def tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9][a-z0-9\-/]*", text.lower()))


def main() -> None:
    recs = json.load(open(os.path.join(HERE, "nrc_leaks.json"), encoding="utf-8"))
    mechs = json.load(open(os.path.join(HERE, "nrc_mechanisms.json"),
                           encoding="utf-8"))["mechanisms"]

    # ---- as-of-time corpus reconstruction -------------------------------
    corpus, excluded = [], []
    for r in recs:
        d = doc_date(r)
        (corpus if d is not None and d <= CUTOFF else excluded).append((d, r))

    print(f"cutoff t = {CUTOFF}   |F_t| = {len(corpus)} records "
          f"(of {len(recs)}; {len(excluded)} post-cutoff, excluded)")
    # Same-plant records on either side of the cutoff (computed, no interpretation).
    for label, group in (("in F_t", corpus), ("post-cutoff", excluded)):
        same = [(d, r) for d, r in group if CASE_PLANT in r.get("plant", "")]
        for d, r in same:
            print(f"   {CASE_PLANT} record {label}: event {r.get('event_date','?')}, "
                  f"{r.get('adams','')} [doc {d}], family {r.get('mechanism_family','?')}")
    print()

    # ---- mechanism-aware screening over F_t ------------------------------
    rows = []
    for m in mechs:
        pre = " ".join(m.get("preconditions", []))
        overlap = QUERY_TOKENS & tokens(pre)
        hits = [(d, r) for d, r in corpus
                if r.get("mechanism_family") == m["family"]]
        if overlap:
            rows.append((len(overlap), len(hits), m["family"],
                         sorted(overlap), hits))
    rows.sort(key=lambda x: (-x[0], -x[1]))

    print("=== mechanism-aware brief (ranked) ===")
    for rank, (ov, nh, fam, toks, hits) in enumerate(rows, 1):
        print(f"{rank}. {fam}  [precondition overlap {ov}: {', '.join(toks)}; "
              f"{nh} pre-cutoff precedent(s)]")
        for d, r in hits:
            print(f"     - {r['plant']} ({r.get('event_date','?')}) "
                  f"{r.get('doc_type','')} {r.get('doc_number','') or r.get('adams','')} "
                  f"[doc {d}]")

    # ---- keyword baseline ------------------------------------------------
    print("\n=== keyword baseline ('RWST') over the same F_t ===")
    kw = [(d, r) for d, r in corpus
          if KEYWORD_BASELINE in json.dumps(r).lower()]
    if not kw:
        print("   (no records matched)")
    for d, r in kw:
        print(f"   - {r['plant']} ({r.get('event_date','?')}) "
              f"{r.get('mechanism_family','?')} {r.get('adams','')} [doc {d}]")


if __name__ == "__main__":
    main()
