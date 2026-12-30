# Brightleaf Foods: Marketing Mix Model & Budget Optimizer

Marketing mix model (MMM) for **Brightleaf Foods**, a fictional Indian FMCG brand selling snacks and beverages through kirana stores, supermarkets and quick-commerce apps, with about **₹120 crore a year** of marketing across TV, YouTube, Meta, retail media, influencers and in-store promotions.

**Goal:** measure how much each channel adds to weekly sales after accounting for price, promotions, distribution, seasonality, festivals and competitors, including carry-over and saturation; then recommend next year's budget split with uncertainty ranges.

## Status

| Brief objective | Status | Where |
|---|---|---|
| 1. Schema and data design | ✅ Done | [`docs/data_dictionary.md`](docs/data_dictionary.md), [`docs/er_diagram.md`](docs/er_diagram.md) |
| 2. Data sourcing | ✅ Done | [`docs/data_sourcing.md`](docs/data_sourcing.md), `src/stage1_gather.py`, `src/stage3_simulate.py` |
| 3. Data validation and quality | ✅ Done | [`reports/data_quality/`](reports/data_quality/) |
| 4. EDA and feature engineering | ✅ Done | [`docs/feature_engineering.md`](docs/feature_engineering.md), `notebooks/01_eda.ipynb`, `notebooks/02_model_diagnostics.ipynb` |
| 5. Modelling (baseline, Bayesian) | ✅ Done | `notebooks/03_baseline_model.ipynb`, `notebooks/04_bayesian_mmm.ipynb`, `models/` |
| 6. Optimization, MLOps, hosting | ⏳ Next | — |
| 7. Business readout | ⏳ Planned | — |

## Success criteria (from the brief)

| Criterion | Result |
|---|---|
| Out-of-sample MAPE ≤ 10% on the last 13 weeks | ✅ 2.4% (Bayesian MMM) |
| Convergence diagnostics passed | ✅ R-hat ≤ 1.01, ESS > 1,000, 0 divergences |
| Channel ROI agrees with lift tests | ✅ 3 of 3 lift tests matched |
| Optimiser: recommended vs current split, with uncertainty | ⏳ Objective 6 |

## Data pipeline

![Architecture](docs/architecture.png)

| Stage | Script | What it does | Output |
|---|---|---|---|
| 1. Gather | `src/stage1_gather.py` | Real public data as received: festival dates, IPL seasons, sale events, CPI, benchmark dataset | `data/raw_data/` |
| 2. Process real data | `src/stage2_process_real.py` | One weekly grain; event flags; 12 quality checks | `data/processed_data/real/` |
| 3. Synthetic brand data | `src/stage3_simulate.py` | Confidential brand data (sales, media, price, distribution, competitor) simulated on the real calendar from known true parameters | `data/synthetic_data/` |
| 4. Join + validate | `src/stage4_join_validate.py` | Joins real + synthetic; 12 ER tables + SQLite; 10 data-quality checks and a 9-error stress test | `data/processed_data/`, `reports/data_quality/` |
| 5. Features | `src/stage5_features.py` | Trend, seasonality, adstock, saturation, promotions derived from price (past data only), log transforms | `data/processed_data/features/` |

## Notebooks

| Notebook | Purpose | Key result |
|---|---|---|
| `01_eda.ipynb` | Trends, media, promotions, events, other drivers, multicollinearity | TV–YouTube overlap moderate (VIF < 5); retail media tied to e-com sale weeks (r = 0.93) |
| `02_model_diagnostics.ipynb` | Time-trend check, VIF after transformations, 9 specifications | Selected **S9**: all signs correct, max VIF 4.8, holdout MAPE 2.2% |
| `03_baseline_model.ipynb` | Ridge regression with fixed adstock (benchmark) | MAPE 2.2%, not overfitting (noise test), but 0 of 3 lift tests matched |
| `04_bayesian_mmm.ipynb` | PyMC-Marketing MMM calibrated with lift tests | MAPE 2.4%, 3 of 3 lift tests matched, ROI with 90% ranges |

## Setup in VS Code

1. Open the `brightleaf-mmm` folder in VS Code (**File → Open Folder**) and install the recommended extensions (Python, Jupyter, SQLite Viewer).
2. In a terminal (**Terminal → New Terminal**):

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows   (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

3. Optional: rebuild the data and run the tests (the data is already included):

```bash
python src/stage1_gather.py
python src/stage2_process_real.py
python src/stage3_simulate.py
python src/stage4_join_validate.py
python src/stage5_features.py
pytest -q tests
```

(Or `make all` and `make test` if `make` is installed.)

4. Open the notebooks in order (`01` → `04`), choose the `.venv` kernel (top right) and **Run All**.

The seed is fixed (42), so the pipeline reproduces exactly. Bayesian (MCMC) results can differ slightly in the second decimal between runs.

## The data

**156 weeks** (3 Jan 2022 – 23 Dec 2024), national level, ₹ crore. The last **13 weeks** are held out for testing.

No public source has Indian FMCG brand-level sales or media spend, so the dataset is **semi-synthetic**:

| Part | Columns | Source |
|---|---|---|
| **Real** | Festival flags (10), IPL season, e-commerce sale weeks, seasons, CPI inflation | `holidays` package, festival calendars, IPL schedules, sale announcements, OECD/FRED and MOSPI |
| **Synthetic** | Sales (total and by route), media spend and exposure (5 channels), selling price, distribution, competitor activity | `src/stage3_simulate.py`, from known true ROI, carry-over and saturation |

Because the true values are known (`data/synthetic_data/answer_keys/`), the models can be checked for whether they **recover the right ROI**, not just whether they predict well.

| Dataset | Shape | Use |
|---|---|---|
| `data/processed_data/brightleaf_mmm_weekly.csv` | 156 × 36 | Clean joined data |
| `data/processed_data/features/brightleaf_mmm_full_dataset.csv` | 156 × 70 | All raw + engineered columns (EDA, models) |
| `data/processed_data/features/brightleaf_mmm_training.csv` | 156 × 37 | Model input |
| `data/processed_data/canonical/` · `brightleaf_mmm.db` | 12 tables | ER model as tables (CSV and SQLite) |

## Key results

**Data quality**
- 0 issues in the final dataset across 10 check types; stress test: **9 of 9 injected errors caught**, 0 false alarms.
- Promotions derived from price alone: **33 of 33** promotion weeks found, 0 false flags. The base price uses past weeks only (no look-ahead).

**EDA and diagnostics**
- Sales +4.8% (2023) and +8.5% (2024); Diwali lift rising from +29% to +43%; media spend +59% in festival weeks.
- Trend, distribution and base price move together over time (detrended correlation ≈ 0): one growth control is used.
- Retail media is confounded with e-commerce sale weeks (r = 0.93). It is handled in the Bayesian model with the retail media lift test.
- Of 9 specifications, only **S9** has all signs correct and VIF < 5.

**Models**

| | Baseline (ridge, fixed adstock) | Bayesian MMM (lift-test calibrated) |
|---|---|---|
| Holdout MAPE | 2.2% | 2.4% |
| Lift tests matched | 0 of 3 | **3 of 3** |
| Uncertainty ranges | No | Yes (90%) |
| Use | Benchmark | **Final model for budget decisions** |

The noise stress test shows holdout MAPE rising with added noise (2.2% → 7.2% at 8.4% noise) and tracking the theoretical floor, so the low error reflects clean simulated data, not overfitting.

**Channel ROI (Bayesian, 90% range)**

| Channel | ROI | Marginal ROI |
|---|---|---|
| Retail media | 3.60 (2.76–4.43) | 2.78 |
| Meta | 2.18 (1.54–2.78) | 1.51 |
| YouTube | 2.04 (1.53–2.55) | 1.67 |
| TV | 1.12 (0.75–1.52) | 0.88 |
| Influencer | 1.14 (0.41–2.02) | 0.97 |

TV has no lift test and is likely under-estimated; a TV geo lift test is recommended.

## Repository structure

```
brightleaf-mmm/
├── src/                          pipeline (stages 1–5) and config
├── data/
│   ├── raw_data/                 Stage 1: real sources as gathered
│   ├── synthetic_data/           Stage 3: brand data, lift tests, answer_keys/
│   └── processed_data/           Stages 2, 4, 5: weekly data, canonical tables, SQLite, features
├── notebooks/                    01 EDA · 02 diagnostics · 03 baseline · 04 Bayesian MMM
├── models/                       saved Bayesian posterior and ROI table (for the optimiser)
├── reports/
│   ├── data_quality/             Stage 2 processing report, DQ report, checks, stress test
│   ├── spec_comparison.csv       9-specification comparison
│   └── figures/                  figure_eda · figure_diagnostics · figure_baseline · figure_bayesian
├── docs/                         data dictionary, ER diagram, architecture, data sourcing, feature engineering
├── tests/                        pipeline tests (pytest)
├── Makefile, requirements.txt
```

## Sources

- [Python `holidays` package](https://pypi.org/project/holidays/): Indian holiday dates (MIT)
- [FRED: India CPI, OECD series INDCPALTT02GYM](https://fred.stlouisfed.org/series/INDCPALTT02GYM) and [MOSPI](https://www.mospi.gov.in): inflation
- IPL season pages on Wikipedia: [2022](https://en.wikipedia.org/wiki/2022_Indian_Premier_League), [2023](https://en.wikipedia.org/wiki/2023_Indian_Premier_League), [2024](https://en.wikipedia.org/wiki/2024_Indian_Premier_League)
- [Meta Robyn](https://github.com/facebookexperimental/Robyn): benchmark MMM dataset (MIT)

Full list, licences, gaps and rejected datasets: [`docs/data_sourcing.md`](docs/data_sourcing.md).

## Next steps

1. Budget optimiser: best split for any total budget, recommended vs current, with uncertainty
2. FastAPI service and Streamlit dashboard, Docker, hosting
3. Model card and business readout deck
