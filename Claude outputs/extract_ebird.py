"""
Extract myna / parakeet presence-absence (1/0) per checklist from the eBird Basic Dataset.
Source: eBird Basic Dataset. Version: EBD_relNov-2026. Cornell Lab of Ornithology, Ithaca, New York. Nov 2026.
Requires: pandas
"""
from pathlib import Path
import pandas as pd

# ---- Settings ----
EBD_DIR = Path("/Users/shirnehoray/Downloads/ebd_IL_201901_202601_smp_relNov-2026")
OUT = EBD_DIR / "ebird_checklists.csv"   # outside the git repository on purpose

TARGETS = {"Common Myna": "myna", "Rose-ringed Parakeet": "parakeet"}
START, END = "2020-01-01", "2025-12-31"
MAX_KM = 1          # longest walk allowed, so the point represents the place
MAX_MINUTES = 300

NAME = "ebd_IL_201901_202601_smp_relNov-2026"
opts = dict(sep="\t", quoting=3, dtype=str)   # quoting=3: quotes in comments are plain text

# 1. Observations: keep only the target species, reading in chunks to save memory
cols = ["COMMON NAME", "SAMPLING EVENT IDENTIFIER"]
parts = []
for chunk in pd.read_csv(EBD_DIR / f"{NAME}.txt", usecols=cols, chunksize=500_000, **opts):
    parts.append(chunk[chunk["COMMON NAME"].isin(TARGETS)])
birds = pd.concat(parts)

# 2. All checklists, including those where the target species were not seen
cols = ["SAMPLING EVENT IDENTIFIER", "GROUP IDENTIFIER", "STATE", "LOCALITY ID", "LOCALITY TYPE",
        "LATITUDE", "LONGITUDE", "OBSERVATION DATE", "PROTOCOL NAME", "DURATION MINUTES",
        "EFFORT DISTANCE KM", "NUMBER OBSERVERS", "ALL SPECIES REPORTED", "OBSERVER ID"]
lists = pd.read_csv(EBD_DIR / f"{NAME}_sampling.txt", usecols=cols, **opts)
for c in ["LATITUDE", "LONGITUDE", "DURATION MINUTES", "EFFORT DISTANCE KM", "NUMBER OBSERVERS"]:
    lists[c] = pd.to_numeric(lists[c])

# 3. Mark 1/0 for each species
for name, col in TARGETS.items():
    ids = birds.loc[birds["COMMON NAME"] == name, "SAMPLING EVENT IDENTIFIER"]
    lists[col] = lists["SAMPLING EVENT IDENTIFIER"].isin(ids).astype(int)

# 4. Filter: complete checklists only (otherwise 0 does not mean "not seen")
stationary = lists["PROTOCOL NAME"] == "Stationary"
short_walk = (lists["PROTOCOL NAME"] == "Traveling") & (lists["EFFORT DISTANCE KM"] <= MAX_KM)
lists = lists[
    (lists["ALL SPECIES REPORTED"] == "1")
    & lists["OBSERVATION DATE"].between(START, END)
    & (stationary | short_walk)
    & (lists["DURATION MINUTES"] <= MAX_MINUTES)
]

# 5. A checklist shared by several observers counts once
key = lists["GROUP IDENTIFIER"].fillna(lists["SAMPLING EVENT IDENTIFIER"])
targets = list(TARGETS.values())
lists[targets] = lists.groupby(key)[targets].transform("max")
lists = lists[~key.duplicated()].copy()
lists["invasive"] = lists[targets].max(axis=1)

lists.to_csv(OUT, index=False, encoding="utf-8-sig")
print(f"{len(lists):,} checklists saved to {OUT}")
print(lists[targets + ["invasive"]].sum())
