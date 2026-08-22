# nuclear-recurrence-screening

Data and reproduction package for **"Learning From the Record: A
Filtered–Probability–Space Framework for AI Screening Against Recurrence
in Nuclear Operating Experience"** (Kee, Mohaghegh, Bui, Reihani;
manuscript in review).

The U.S. nuclear fleet documents its failures thoroughly, yet resolved
degradation mechanisms recur — studied and dispositioned at one plant or
time, reappearing years later. The paper formalizes this as a gap
between nested information sets and back-tests a mechanism-aware
screener on a real recurrence (South Texas Project RWST chloride
stress-corrosion cracking: 1999 finding, 2011 recurrence). This
repository holds the evidence base and the executable Stage-1
demonstration. Everything here is built from public records; every
event record carries its NRC ADAMS accession number.

## Quick start

    python3 backtest_stage1.py

No dependencies beyond the Python 3 standard library. The script
reconstructs the public corpus as of 2011-08-31 (records are admitted by
*document* date, so the database's own record of STP's 1999 finding —
public only via a 2013 Information Notice — is correctly excluded),
ranks mechanism families by precondition match, and prints the ranked
brief next to a component-keyword baseline. Expected result: chloride
SCC ranked first, ahead of the recurrence.

## Contents

| File | What it is |
|---|---|
| `nrc_leaks.json` | 31 accession-traceable tank-degradation events (plant, docket, dates, mechanism, preconditions, ADAMS accession + URL) |
| `nrc_leaks.sqlite` | The same data plus mechanism/literature/plant-design tables, built by `build_nrc_leaks.py` |
| `nrc_mechanisms.json` | Curated mechanism taxonomy: families and their preconditions (material, environment, stressor) |
| `nrc_codes.json` | Controlled vocabulary / normalization codes |
| `nrc_literature.json` | Supporting generic communications and literature anchors |
| `build_nrc_leaks.py` | Rebuilds the SQLite database (and HTML browser) from the JSON sources |
| `backtest_stage1.py` | The Stage-1 as-of-time back-test demonstration (see paper, back-test section) |
| `screen_plant.py` | Prototype precondition screen of a plant/component description against the mechanism layer |
| `LER_Search_Instructions.md` | Component-anchored ADAMS/LER harvest protocol |
| `mechanism_queries.md` | Mechanism- and precondition-anchored query protocol (the inverse search) |
| `DOWNLOADS.md` | Source-document download notes |

## Provenance and honesty rules

Records were harvested from public ADAMS
(`adamswebsearch2.nrc.gov`) and the INL LER search (`lersearch.inl.gov`)
using the two query protocols above, then normalized into the controlled
mechanism vocabulary. Nothing is invented: a record enters the database
only with a real accession number, and the back-test enforces the
as-of-time rule mechanically. Plant-proprietary (Stage-2)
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
