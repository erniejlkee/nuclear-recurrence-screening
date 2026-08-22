#!/usr/bin/env python3
"""
build_nrc_leaks.py
==================

Reconstructed build pipeline for the NRC ADAMS tank-leak / crack database.

Canonical data lives in two JSON files (the single source of truth):

    nrc_leaks.json   -- list of leak/crack "event case" records (the SEED data)
    nrc_codes.json   -- {"tank_families": [...], "codes": [...]} for the
                        Codes & Standards reference panel

From those, this script regenerates:

    nrc_leaks.sqlite        -- a standalone SQLite build of the `leaks` table
    nrc_leaks.html          -- the self-contained, searchable sql.js viewer
                               (template + injected data)

The HTML is produced from `nrc_leaks_template.html`, which is the viewer with
the four embedded data arrays replaced by placeholder tokens
(/*__SEED__*/, /*__CODES__*/, /*__TANK_FAMILIES__*/, /*__COLS__*/).

Editing workflow: edit nrc_leaks.json (and nrc_codes.json), then re-run this
script.  Nothing is invented here -- the records carry their own ADAMS
accession numbers and remain traceable to the public record.

Usage:
    python3 build_nrc_leaks.py            # rebuild sqlite + html
    python3 build_nrc_leaks.py --check    # rebuild, then report row counts
"""

from __future__ import annotations
import argparse
import json
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

LEAKS_JSON = os.path.join(HERE, "nrc_leaks.json")
CODES_JSON = os.path.join(HERE, "nrc_codes.json")
MECH_JSON = os.path.join(HERE, "nrc_mechanisms.json")
LIT_JSON = os.path.join(HERE, "nrc_literature.json")
DESIGN_JSON = os.path.join(HERE, "ufsar_design.json")
TEMPLATE_HTML = os.path.join(HERE, "nrc_leaks_template.html")
OUT_SQLITE = os.path.join(HERE, "nrc_leaks.sqlite")
OUT_HTML = os.path.join(HERE, "nrc_leaks.html")

# Column order for the `leaks` table (id is auto-assigned and excluded here).
COLS = [
    "plant", "unit", "docket", "event_date", "year", "tank_type",
    "leak_type", "mechanism", "mechanism_family", "preconditions",
    "doc_type", "doc_number", "adams", "adams_url",
    "doc_date", "description", "root_cause",
]

# Column SQL types; everything is TEXT except the integer year.
# mechanism / mechanism_family / preconditions are the normalized
# "mechanism layer": controlled-vocabulary classification of the free-text
# leak_type, so the database can be queried by failure mechanism and by the
# physical preconditions that bring it forward, not only by component.
SCHEMA = (
    "CREATE TABLE leaks (\n"
    "  id INTEGER PRIMARY KEY AUTOINCREMENT,\n"
    "  plant TEXT, unit TEXT, docket TEXT, event_date TEXT, year INTEGER,\n"
    "  tank_type TEXT, leak_type TEXT,\n"
    "  mechanism TEXT, mechanism_family TEXT, preconditions TEXT,\n"
    "  doc_type TEXT, doc_number TEXT,\n"
    "  adams TEXT, adams_url TEXT, doc_date TEXT, description TEXT, root_cause TEXT\n"
    ")"
)


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _coerce_year(value):
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


# Flat column order for the `literature` table (nested citation/appraisal
# fields are hoisted to top-level columns so the table is SQL-queryable).
LIT_COLS = [
    "id", "families", "type", "authors", "title", "venue", "year",
    "doi_or_url", "establishes", "venue_tier", "author_standing",
    "institution", "content_basis", "citations", "relevance",
    "applicability", "confidence", "note",
]


def _join(value):
    """Flatten a JSON list to a delimited string for a single TEXT cell."""
    if isinstance(value, list):
        return " | ".join(str(v) for v in value)
    return value if value is not None else ""


def build_sqlite(records, mechanisms, literature, design=None, out_path=OUT_SQLITE):
    """(Re)build the standalone SQLite database: leaks + mechanisms + literature
    + the UFSAR design-data layer (plant_design, mechanism_gates).

    The database is built in a temporary location and then copied byte-wise
    over the target, because some mounted filesystems disallow unlinking and
    mishandle SQLite journal files (DROP/CREATE in place can fail with
    'disk I/O error').
    """
    import shutil, tempfile
    tmpdir = tempfile.mkdtemp()
    tmp_path = os.path.join(tmpdir, "build.sqlite")
    con = sqlite3.connect(tmp_path)
    try:
        # --- leaks (event cases) -----------------------------------------
        con.execute("DROP TABLE IF EXISTS leaks")
        con.execute(SCHEMA)
        placeholders = ",".join("?" for _ in COLS)
        insert = f"INSERT INTO leaks ({','.join(COLS)}) VALUES ({placeholders})"
        for rec in records:
            row = []
            for col in COLS:
                val = rec.get(col, "")
                row.append(_coerce_year(val) if col == "year" else val)
            con.execute(insert, row)

        # --- mechanisms (physics layer) ----------------------------------
        con.execute("DROP TABLE IF EXISTS mechanisms")
        con.execute(
            "CREATE TABLE mechanisms (\n"
            "  family TEXT PRIMARY KEY, in_corpus INTEGER,\n"
            "  summary TEXT, preconditions TEXT, controls TEXT, literature TEXT\n"
            ")"
        )
        for m in mechanisms:
            con.execute(
                "INSERT INTO mechanisms VALUES (?,?,?,?,?,?)",
                (
                    m.get("family", ""),
                    1 if m.get("in_corpus") else 0,
                    m.get("summary", ""),
                    _join(m.get("preconditions", [])),
                    m.get("controls", ""),
                    _join(m.get("literature", [])),
                ),
            )

        # --- literature (curated, appraised references) ------------------
        con.execute("DROP TABLE IF EXISTS literature")
        lit_decls = ", ".join(
            c + (" INTEGER" if c == "year" else " TEXT") for c in LIT_COLS
        )
        con.execute(f"CREATE TABLE literature ({lit_decls})")
        lit_ph = ",".join("?" for _ in LIT_COLS)
        lit_insert = f"INSERT INTO literature ({','.join(LIT_COLS)}) VALUES ({lit_ph})"
        for lit in literature:
            cit = lit.get("citation", {})
            app = lit.get("appraisal", {})
            src = {
                "id": lit.get("id", ""),
                "families": _join(lit.get("families", [])),
                "type": lit.get("type", ""),
                "authors": cit.get("authors", ""),
                "title": cit.get("title", ""),
                "venue": cit.get("venue", ""),
                "year": _coerce_year(cit.get("year", "")),
                "doi_or_url": cit.get("doi_or_url", ""),
                "establishes": lit.get("establishes", ""),
                "venue_tier": app.get("venue_tier", ""),
                "author_standing": app.get("author_standing", ""),
                "institution": app.get("institution", ""),
                "content_basis": app.get("content_basis", ""),
                "citations": app.get("citations", ""),
                "relevance": app.get("relevance", ""),
                "applicability": app.get("applicability", ""),
                "confidence": app.get("confidence", ""),
                "note": app.get("note", ""),
            }
            con.execute(lit_insert, [src[c] for c in LIT_COLS])

        # --- UFSAR design-data layer (see ufsar_gating_design.md) ---------
        # plant_design: per plant/component design attributes, traceable to a
        # UFSAR section or other public document; verified=0 marks
        # provisional entries the screener must report as such.
        con.execute("DROP TABLE IF EXISTS plant_design")
        con.execute(
            "CREATE TABLE plant_design (\n"
            "  plant TEXT, docket TEXT, component TEXT,\n"
            "  attr_key TEXT, attr_value TEXT,\n"
            "  ufsar_section TEXT, ufsar_rev TEXT, source TEXT,\n"
            "  verified INTEGER, basis TEXT, superseded INTEGER, note TEXT\n"
            ")"
        )
        # mechanism_gates: how a design attribute moves a mechanism's
        # screening status. Invariant (enforced): gate_type 'control' may
        # only ever 'reduce' -- credited programs never exclude a mechanism.
        con.execute("DROP TABLE IF EXISTS mechanism_gates")
        con.execute(
            "CREATE TABLE mechanism_gates (\n"
            "  family TEXT, attr_key TEXT, test TEXT, test_values TEXT,\n"
            "  gate_type TEXT, effect TEXT, rationale TEXT\n"
            ")"
        )
        for m in mechanisms:
            for g in m.get("gates", []):
                if g["gate_type"] == "control" and g["effect"] != "reduces":
                    raise SystemExit(
                        f"invariant violated in {m['family']}: control gates "
                        f"may only 'reduce', got {g['effect']!r} -- a credited "
                        "control must never exclude a mechanism"
                    )
                con.execute(
                    "INSERT INTO mechanism_gates VALUES (?,?,?,?,?,?,?)",
                    (
                        m.get("family", ""),
                        g.get("attribute", ""),
                        g.get("test", ""),
                        _join(g.get("values", [])),
                        g.get("gate_type", ""),
                        g.get("effect", ""),
                        g.get("rationale", ""),
                    ),
                )
        # FMEA context layer: credited function / connections / analysis anchors
        con.execute("DROP TABLE IF EXISTS plant_functions")
        con.execute(
            "CREATE TABLE plant_functions (plant TEXT, component TEXT,\n"
            "  function TEXT, ts_lco TEXT, ufsar_section TEXT, source TEXT,\n"
            "  verified INTEGER, note TEXT)")
        con.execute("DROP TABLE IF EXISTS plant_connections")
        con.execute(
            "CREATE TABLE plant_connections (plant TEXT, component TEXT,\n"
            "  connected_system TEXT, interface TEXT, role TEXT, source TEXT,\n"
            "  verified INTEGER, note TEXT)")
        con.execute("DROP TABLE IF EXISTS plant_states")
        con.execute(
            "CREATE TABLE plant_states (plant TEXT, component TEXT,\n"
            "  state TEXT, conditions TEXT, frequency TEXT,\n"
            "  mechanism_relevance TEXT, source TEXT, verified INTEGER,\n"
            "  note TEXT)")
        con.execute("DROP TABLE IF EXISTS plant_anchors")
        con.execute(
            "CREATE TABLE plant_anchors (plant TEXT, component TEXT,\n"
            "  analysis TEXT, parameter TEXT, value TEXT, threatened_by TEXT,\n"
            "  source TEXT, verified INTEGER, note TEXT)")
        for plant in (design or {}).get("plants", []):
            for comp in plant.get("components", []):
                pn, cn = plant.get("plant", ""), comp.get("component", "")
                for f in comp.get("protection_functions", []):
                    con.execute(
                        "INSERT INTO plant_functions VALUES (?,?,?,?,?,?,?,?)",
                        (pn, cn, f.get("function", ""), f.get("ts_lco") or "",
                         f.get("ufsar_section") or "", f.get("source") or "",
                         1 if f.get("verified") else 0, f.get("note") or ""))
                for x in comp.get("connections", []):
                    con.execute(
                        "INSERT INTO plant_connections VALUES"
                        " (?,?,?,?,?,?,?,?)",
                        (pn, cn, x.get("system", ""), x.get("interface", ""),
                         x.get("role") or "", x.get("source") or "",
                         1 if x.get("verified") else 0, x.get("note") or ""))
                for x in comp.get("operating_states", []):
                    con.execute(
                        "INSERT INTO plant_states VALUES (?,?,?,?,?,?,?,?,?)",
                        (pn, cn, x.get("state", ""), x.get("conditions", ""),
                         x.get("frequency", ""),
                         x.get("mechanism_relevance", ""),
                         x.get("source") or "", 1 if x.get("verified") else 0,
                         x.get("note") or ""))
                for x in comp.get("analysis_anchors", []):
                    con.execute(
                        "INSERT INTO plant_anchors VALUES (?,?,?,?,?,?,?,?,?)",
                        (pn, cn, x.get("analysis", ""), x.get("parameter", ""),
                         x.get("value", ""), x.get("threatened_by", ""),
                         x.get("source") or "", 1 if x.get("verified") else 0,
                         x.get("note") or ""))
        for plant in (design or {}).get("plants", []):
            for comp in plant.get("components", []):
                for a in comp.get("attributes", []):
                    con.execute(
                        "INSERT INTO plant_design VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                        (
                            plant.get("plant", ""),
                            plant.get("docket", ""),
                            comp.get("component", ""),
                            a.get("key", ""),
                            a.get("value", ""),
                            a.get("ufsar_section") or "",
                            a.get("ufsar_rev") or "",
                            a.get("source") or "",
                            1 if a.get("verified") else 0,
                            a.get("basis") or "",
                            1 if a.get("superseded") else 0,
                            a.get("note") or "",
                        ),
                    )

        con.commit()
        counts = {
            t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in ("leaks", "mechanisms", "literature",
                      "plant_design", "mechanism_gates")
        }
    finally:
        con.close()
    # byte-wise copy over the target (no unlink); drop any stale journal
    with open(tmp_path, "rb") as src, open(out_path, "wb") as dst:
        shutil.copyfileobj(src, dst)
    for stale in (out_path + "-journal", out_path + "-wal", out_path + "-shm"):
        if os.path.exists(stale):
            try:
                os.remove(stale)
            except OSError:
                with open(stale, "wb"):  # cannot unlink: truncate instead
                    pass
    shutil.rmtree(tmpdir, ignore_errors=True)
    return counts


def _embed(obj):
    """JSON for safe embedding inside a <script> block."""
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def build_html(records, codes_blob, mechanisms, literature, design=None,
               out_path=OUT_HTML, template=TEMPLATE_HTML):
    """Render the self-contained HTML viewer from the template + data."""
    with open(template, encoding="utf-8") as fh:
        html = fh.read()
    subs = {
        "/*__SEED__*/": _embed(records),
        "/*__CODES__*/": _embed(codes_blob.get("codes", [])),
        "/*__TANK_FAMILIES__*/": _embed(codes_blob.get("tank_families", [])),
        "/*__COLS__*/": _embed(COLS),
        "/*__MECHANISMS__*/": _embed(mechanisms),
        "/*__LITERATURE__*/": _embed(literature),
        "/*__DESIGN__*/": _embed(design or {"plants": []}),
    }
    missing = [k for k in subs if k not in html]
    if missing:
        raise SystemExit(f"template is missing placeholders: {missing}")
    for token, value in subs.items():
        html = html.replace(token, value)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(html)
    return len(html)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Rebuild NRC ADAMS leak DB + HTML.")
    ap.add_argument("--check", action="store_true",
                    help="report record counts after rebuilding")
    args = ap.parse_args(argv)

    for path in (LEAKS_JSON, CODES_JSON, MECH_JSON, LIT_JSON, TEMPLATE_HTML):
        if not os.path.exists(path):
            raise SystemExit(f"required input not found: {path}")

    records = load_json(LEAKS_JSON)
    codes_blob = load_json(CODES_JSON)
    mechanisms = load_json(MECH_JSON).get("mechanisms", [])
    literature = load_json(LIT_JSON).get("references", [])
    design = load_json(DESIGN_JSON) if os.path.exists(DESIGN_JSON) else {}

    counts = build_sqlite(records, mechanisms, literature, design)
    n_html = build_html(records, codes_blob, mechanisms, literature, design)

    print(f"wrote {OUT_SQLITE}  (leaks={counts['leaks']}, "
          f"mechanisms={counts['mechanisms']}, literature={counts['literature']}, "
          f"plant_design={counts['plant_design']}, "
          f"mechanism_gates={counts['mechanism_gates']})")
    print(f"wrote {OUT_HTML}   ({n_html} bytes)")
    if args.check:
        print(f"codes entries: {len(codes_blob.get('codes', []))}")
        print(f"tank families: {len(codes_blob.get('tank_families', []))}")
        print(f"mechanism families: {len(mechanisms)}")
        print(f"literature refs: {len(literature)}")


if __name__ == "__main__":
    sys.exit(main())
