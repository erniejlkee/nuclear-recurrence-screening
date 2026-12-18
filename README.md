# nuclear-recurrence-screening

Data and reproduction package for **"Learning From the Record: A
Filtered–Probability–Space Framework for AI Screening Against Recurrence
in Nuclear Operating Experience"** (Kee, Albati, Bui, Reihani,
Mohaghegh; manuscript in preparation).

The U.S. nuclear fleet documents its failures thoroughly, yet resolved
degradation mechanisms recur — studied and dispositioned at one plant or
time, reappearing years later. The paper formalizes this as a gap
between the record and the information a decision actually used, and
illustrates a mechanism-aware screener on a documented case (South Texas Project Unit 1 RWST:
chloride stress-corrosion cracking found in 1999 and accepted by analysis, new leak locations in
2011, repair in 2012). This
repository holds the evidence base and the executable Stage-1
illustration. Everything here is built from public records; every
event record cites its NRC source document, and 30 of the 34 carry an ADAMS accession number.

## Quick start

    python3 backtest_stage1.py

No dependencies beyond the Python 3 standard library. The script
reconstructs the public corpus as of 2011-08-31 (records are admitted by
*document* date), ranks mechanism families by precondition match, and
prints the ranked brief next to a component-keyword baseline. Expected
result: the stress-corrosion cracking family ranked first of 12 mechanism families,
with four pre-cutoff precedents, one of them the plant's own 1999 finding.

**Correction, 2026-12-11.** Earlier versions of this repository held the
STP sequence as one record compiled from Information Notice 2013-18, and
this README and `backtest_stage1.py` said the 1999 finding was "public
only via" that notice. That was wrong. The 1999 relief request, the
January 2000 failure analysis and the NRC's June 2000 authorization have
been in ADAMS since 1999-2000 (ML993410128, ML003686982, ML003725735).
The database now holds one record per event (1997, 1999, 2011, 2012),
each cited to its own docketed source, and the script prints computed
results only.

    python3 backtest_stage1_sensitivity.py

Sensitivity checks on the same run (added 2026-10-16; figures updated 2026-12-11 for the 34-record build):
a design-only query without the hindsight terms *chloride*,
*weld-residual* and *tensile* (SCC still first, overlap 4 vs 2); an
admission rule that also requires the ADAMS accession-encoded date to
precede the cutoff (same 23 records); rank and tie reporting; and
multi-term keyword baselines. Note that on this small corpus the
informed search `stainless AND crack` also returns the four SCC
precedents, so the run illustrates the protocol's mechanics and does not
estimate recall or show an advantage over an informed search.

## Contents

| File | What it is |
|---|---|
| `nrc_leaks.json` | 34 tank-degradation event records, 30 with an ADAMS accession number (plant, docket, dates, mechanism, preconditions, ADAMS accession + URL) |
| `PROVENANCE.md` | Where each field comes from (recorded, derived or assumed by the authors), the 2026-12-18 source check of all 34 records, and the corrections it led to. No data here are synthetic. |
| `nrc_leaks.sqlite` | The same data plus mechanism/literature/plant-design tables, built by `build_nrc_leaks.py` |
| `nrc_mechanisms.json` | Curated mechanism taxonomy: families and their preconditions (material, environment, stressor) |
| `nrc_codes.json` | Controlled vocabulary / normalization codes |
| `nrc_literature.json` | Supporting generic communications and literature anchors |
| `build_nrc_leaks.py` | Rebuilds the SQLite database (and HTML browser) from the JSON sources |
| `backtest_stage1.py` | The Stage-1 as-of-time back-test illustration (see paper, back-test section) |
| `backtest_stage1_sensitivity.py` | Sensitivity checks on the Stage-1 run: design-only query, accession-date filter, rank/ties, keyword baselines (imports `backtest_stage1.py` unchanged) |
| `screen_plant.py` | Prototype precondition screen of a plant/component description against the mechanism layer |
| `LER_Search_Instructions.md` | Component-anchored ADAMS/LER harvest protocol |
| `mechanism_queries.md` | Mechanism- and precondition-anchored query protocol (the inverse search) |
| `DOWNLOADS.md` | Source-document download notes |

## Provenance and honesty rules

Records were harvested from public ADAMS
(`adamswebsearch2.nrc.gov`) and the INL LER search (`lersearch.inl.gov`)
using the two query protocols above, then normalized into the controlled
mechanism vocabulary. Nothing is invented: a record enters the database
only with a cited public NRC source document (30 of the 34 by ADAMS
accession number, the rest by NRC document number or web page), and the
back-test enforces the as-of-time rule mechanically. Plant-proprietary (Stage-2)
corrective-action records are deliberately **not** in this repository;
the paper's back-test protocol explains the staging and confidentiality
boundary.

## License

Code (`*.py`): MIT (see `LICENSE`). Compiled database and documentation
(`*.json`, `*.sqlite`, `*.md`): CC BY 4.0. The underlying source
documents are U.S. government public records.

## Citation

If you use this data or method, please cite the paper (citation file:
`CITATION.cff`); a preprint/DOI reference will be added on acceptance.
