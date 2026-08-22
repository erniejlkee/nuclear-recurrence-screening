# LER Search Export — Instructions (Section 10, item 4)

Goal: pull Licensee Event Reports for tank leak/crack events from the NRC LER Search
tool so Claude can reconcile them against the existing database (`nrc_leaks.json`,
currently 25 records) and add any new ones.

## Where
Open: https://lersearch.inl.gov/LERSearchCriteria.aspx
(This is the NRC LER Search application, hosted by Idaho National Laboratory.)

## What to search
Use the **Abstract / Document Keyword Search** box. Run these SIX searches, one at a
time. For each, pair the tank phrase with the leak/degradation terms.

Put the tank phrase in quotes. If the box supports AND/OR (it does), use:

1. "refueling water storage tank"  AND  (leak OR crack OR corrosion OR through-wall OR pinhole)
2. "condensate storage tank"        AND  (leak OR crack OR corrosion OR through-wall OR pinhole)
3. "fuel oil storage tank"          AND  (leak OR crack OR corrosion OR microbiologically OR sludge)
4. "borated water storage tank"     AND  (leak OR crack OR corrosion)
5. "standby liquid control"         AND  (leak OR crack OR corrosion)
6. "demineralized water"            AND  (tank) AND (leak OR corrosion)

(If the AND/OR syntax misbehaves, just search the quoted tank phrase alone and
eyeball the results — the tank phrase is the important part.)

Optional: set a date range if you only want recent events; otherwise leave it open
to catch historical ones.

## What I need back
After each search, export or copy the RESULTS LIST. The single most important column
is the **ADAMS accession number** (looks like `ML` + digits/letters), because that's
how I de-duplicate and verify. Also useful, if shown: Plant/Docket, LER number,
Event Date, Title/Abstract.

Any of these formats works for me:
- The tool's built-in export (CSV / Excel) — best.
- A copy-paste of the results table into a text or .csv file.
- Even a screenshot list of LER numbers — I can work from that, just slower.

Save whatever you get into THIS folder (the NRC ADAMS project folder), e.g.
`ler_export_rwst.csv`, `ler_export_cst.csv`, etc. — or one combined file is fine.

## Then
Tell me the file name(s). I will:
1. Read them, verify each ADAMS accession resolves,
2. Drop anything already in `nrc_leaks.json` (de-dupe by accession),
3. For genuinely new tank events, fetch the LER, write a 1–3 sentence description and a
   root-cause / corrective-actions summary,
4. Add the records and rebuild the database, HTML interface, and PDF report.

I will not invent accession numbers or root causes — everything stays traceable to a
verified ADAMS document.
