"""Shared paths and settings for the Brightleaf MMM data pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw_data"                      # Stage 1: real sources as gathered
SYNTH = DATA / "synthetic_data"              # Stage 3: simulated brand data + answer keys
PROC = DATA / "processed_data"
REAL = PROC / "real"                         # Stage 2: real data converted to weekly
CANON = PROC / "canonical"                   # Stage 4: clean ER tables (one per entity)
FEAT = PROC / "features"                     # Stage 5: model-ready datasets
REPORTS = ROOT / "reports"
DQ_REPORTS = REPORTS / "data_quality"         # Stage 2 + Stage 4 data-quality reports

START = "2022-01-03"                         # first Monday of the modelling window
N_WEEKS = 156                                # Jan 2022 - Dec 2024
HOLDOUT_WEEKS = 13                           # last quarter kept for out-of-sample testing
SEED = 42

for p in (RAW, SYNTH, REAL, CANON, FEAT, REPORTS, DQ_REPORTS):
    p.mkdir(parents=True, exist_ok=True)
