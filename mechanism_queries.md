# Mechanism-anchored ADAMS / LER queries

Companion to `LER_Search_Instructions.md`. That file harvests events on a
**named component** (e.g., "refueling water storage tank"). This file does the
inverse: it searches for a **failure mechanism and its preconditions across all
components**, which is what the screener needs — the same mechanism (chloride
SCC, MIC, FAC, …) bites nozzles, liners, piping, and fasteners, not just tanks.

**Workflow**

1. Run the mechanism-anchored (A) and precondition-anchored (B) queries below in
   ADAMS full-text search (`adamswebsearch2.nrc.gov`) and the LER Search
   (`lersearch.inl.gov`). Cast a wide net (high recall).
2. For each hit, capture the **ADAMS accession number** (de-dup key) plus plant,
   docket, date, and a 1–3 sentence description + root cause — traceable only,
   never invented.
3. **Normalize** each kept hit into the controlled vocabulary already used in
   `nrc_leaks.json`: set `mechanism`, `mechanism_family`, and `preconditions`
   (material; environment; stressor). Then `python3 build_nrc_leaks.py` rebuilds
   the SQLite + HTML so the record is mechanism-queryable.

The point of (B) is that the *preconditions* — material + environment + stressor —
are the physical signature; matching on them surfaces susceptibility even when the
narrative wording differs.

---

## Stress-corrosion cracking (SCC)

**A — mechanism:** `("stress corrosion" OR SCC OR IGSCC OR "transgranular" OR
"intergranular") AND (crack OR cracking OR through-wall OR leak)`

**B — preconditions:** `(304 OR 316 OR "austenitic stainless" OR "stainless steel")
AND (chloride OR halide OR "borated water" OR "oxygenated" OR stagnant OR grout)
AND (weld OR "heat affected" OR sensitized OR "sustained tensile" OR residual stress)`

Physics gate (from the literature): austenitic SS chloride SCC needs roughly
temperature > ~60 °C, tensile stress > ~30 % yield, and chloride present
(failures from ~10–50 ppm where a wet/dry concentrating mechanism exists).

## Microbiologically influenced corrosion (MIC)

**A:** `(microbiologically OR microbial OR MIC OR "biological corrosion" OR
"sulfate-reducing" OR Gallionella OR fungal OR biofilm) AND (pitting OR crevice OR
through-wall OR leak OR tubercle)`

**B:** `(stagnant OR "low flow" OR "dead leg" OR "raw water" OR "service water" OR
"river water" OR untreated OR "no biocide") AND (weld OR crevice OR "carbon steel"
OR "stainless")`

## Flow-accelerated corrosion (FAC)  *(not yet in the dataset — expansion target)*

**A:** `("flow accelerated corrosion" OR FAC OR "flow assisted corrosion" OR
"wall thinning" OR erosion-corrosion) AND (pipe OR elbow OR tee OR feedwater OR
condensate)`

**B:** `("carbon steel" OR "low alloy") AND (single-phase OR two-phase OR
"wet steam") AND (temperature OR pH OR "flow velocity")`

## External / soil-side (buried) corrosion

**A:** `("external corrosion" OR "soil side" OR "under-deposit" OR "buried pipe"
OR underground OR "coating defect" OR holiday) AND (through-wall OR leak OR tritium
OR groundwater)`

**B:** `(buried OR underground OR "in soil") AND ("carbon steel") AND (coating OR
wrap OR "cathodic protection")`

## Galvanic corrosion

**A:** `("galvanic corrosion" OR "dissimilar metal") AND (aluminum OR "tank bottom"
OR coating OR "coating defect") AND (leak OR through-wall OR perforation)`

## Fatigue (mechanical and thermal)

**A:** `(fatigue OR "high cycle" OR "thermal fatigue" OR "thermal striping" OR
"thermal stratification" OR vibration) AND (crack OR cracking OR through-wall)`

**B:** `(tubing OR fitting OR nozzle OR "mixing tee" OR "unisolable") AND (vibration
OR "cyclic" OR "temperature cycling" OR thermal)`

## Fuel-oil quality degradation (EDG)

**A:** `("fuel oil" OR "diesel fuel" OR FOST) AND (fungal OR microbial OR sludge OR
"biological growth" OR "fuel-water interface" OR coating OR biocide OR particulate
OR "insoluble matter")`

## Fabrication / weld and manufacturing / casting defects

**A:** `("lack of fusion" OR "weld defect" OR "lack of penetration" OR "casting
defect" OR "oxide inclusion" OR "mold sand" OR "manufacturing defect") AND
(through-wall OR pinhole OR crack OR leak)`

## Structural overstress

**A:** `("construction deficiency" OR "high stress" OR overstress OR rupture OR
"design deficiency") AND (tank OR vessel)`

---

### Generic communications worth pulling per mechanism
Information Notices, Generic Letters, and Bulletins that package fleet-wide
mechanism experience (e.g., IE Bulletin 79-17 for borated-water IGSCC; IN 2013-18
for RWST degradation; IN 91-46 for EDG fuel-oil biological growth; the GSI-191 /
GL 2004-02 sump/debris line for strainer-related preconditions). These are the
pre-decomposed, mechanism-level sources the screener values most.
