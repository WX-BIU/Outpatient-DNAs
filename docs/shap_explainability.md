# SHAP explainability pipeline

Added 2026-08-11. Context: a feature-importance chart (XGBoost gain, from
`src/analysis/Feature_Importance_Analysis.py`) was shown in a meeting and misread as showing
per-patient risk direction, which gain does not carry. Investigating that led to finding `Slot
Status` was a leakage feature dominating the ranking, and from there to building a proper
SHAP-based explainability layer plus a consolidation of duplicated feature-engineering code. This
doc records what changed and why, so the reasoning survives past this session.

## 1. Slot Status leakage (fixed)

`Slot Status = "Removed"` carries a ~90% DNA rate vs a ~9-10% baseline for `Active`/`NULL` —
almost certainly a status the slot is moved to *as part of* the DNA-recording workflow, not
something knowable ahead of a genuinely future appointment. It was dominating every site's gain
ranking. Fixed the same way `RTT Status_Did not attend` was previously excluded (see the
13/05/2026 comment in `Train_XGBoost_Site.py`): added to `DROP_COLS` in `Train_XGBoost_Site.py`,
applied post-encoding at both train and evaluate time — not by editing the encode lists in
`Clean_Train_Data.py`/`Outpatient_Forecast.py`, which would have broken the pickled
`OrdinalEncoder`'s fixed input-column count. All 4 site models retrained; confirmed `Slot Status`
no longer appears in any site's top-20 gain or SHAP ranking.

## 2. `feature_lists.py` — single source of truth for feature-engineering lists

`one_hot_encode`/`label_encode`/etc. were previously copy-pasted independently in
`Clean_Train_Data.py`, `Outpatient_Forecast.py`, and `View_Forecast_Decisions_For_Patient.py` —
already a known drift risk (see the `drugs`/`last_admission` fix from 2026-06-26). Extracted all
14 shared lists into `src/forecast/feature_lists.py`; the three consumer scripts now import from
it instead of redefining it.

Diffing the three files' versions while doing this turned up 5 lists that had *already* drifted
beyond the pair fixed in June. Tracing actual downstream usage (not just the definitions) showed
reconciling them to `Clean_Train_Data.py`'s (training-side) version was safe:

| List | Where it was actually *used* | Effect of reconciling |
|---|---|---|
| `system_fields` / `system` | Only dropped in `Clean_Train_Data.py`; defined but never referenced again in the other two files | None — was dead code there already |
| `demographics` | Never used downstream in any of the 3 files | None — purely deduplicating dead code |
| `encode_differently` | Only dropped in `Clean_Train_Data.py`; `Outpatient_Forecast.py` defined it but never acted on it (those columns fall through to the `required_columns` reindex instead, which strips anything the trained model doesn't recognise) | None on live forecast behaviour — but now honestly matches what training does |
| `last_admission` (differed only in `View_Forecast_Decisions_For_Patient.py`) | Live — feeds `last_admission_flag` | Real fix: this diagnostic tool's flag now matches what the model was trained on |
| `drugs` (differed only in `View_Forecast_Decisions_For_Patient.py`) | Live — feeds `drug_flag` | Same — correctness fix |

Net effect: **zero change to the scheduled production forecast pipeline's output.** The only real
behaviour change is in `View_Forecast_Decisions_For_Patient.py`, a manual single-patient
diagnostic script, which is now more correct.

*Noted but out of scope:* `Clean_Train_Data.py` has a pre-existing bug where `high_nulls` and
`high_correlation` each have a missing comma between two string literals, silently concatenating
two intended column names into one that matches nothing. Not fixed as part of this change.

## 3. SHAP visualisations, per site (`src/analysis/shap_utils.py`)

**Why this exists:** gain tells you a feature was structurally useful when the model was built; it
carries no information about direction (does a high value push toward DNA or away from it?) and no
connection to any individual appointment. SHAP values are computed per-row and are additive and
signed, which is what a "what's actually driving this" conversation needs.

**Design decisions:**
- **Persist, don't recompute.** `Train_XGBoost_Site.py "<site>" --evaluate` computes a 20,000-row
  SHAP sample once per site and writes it to `Data/<site>/shap_X_sample.parquet`,
  `shap_values.npy`, `shap_y_proba_sample.npy`, `shap_meta.json`. `Feature_Importance_Analysis.py`
  and `Specialty_SHAP_Analysis.py` only ever read these artifacts, never recompute — avoids a
  second expensive `TreeExplainer` pass and avoids re-deriving the train/test split logic a second
  time (the exact class of duplication that caused the feature-list drift above).
- **Decoding label-encoded columns.** The shared `Data/ordinal_encoder_all_sites.pkl` has
  `.categories_` in the same order as `.feature_names_in_`, so `categories_[i][code]` reliably
  decodes column `feature_names_in_[i]`'s integer code back to its real label (`load_label_decode_map`).
  A literal float `nan` and the string `'missing'` both collapse to `"Missing/Unknown"`.
- **One-hot grouping.** A field like `RTT Status` explodes into ~11 dummy columns via
  `pd.get_dummies`, which fragments its importance across many small rows in any naive ranking.
  `grouped_mean_abs_shap` sums `mean(|SHAP|)` across sibling dummy columns back into one row per
  parent field.
- **Categorical breakdown chart.** The default SHAP beeswarm colours points by a continuous scale,
  which is meaningless for an ordinal-encoded integer code. `plot_categorical_shap_breakdown`
  instead plots the SHAP spread against the *decoded* category label directly, for the top
  label-encoded features.
- **High-risk-cohort chart.** "What's driving the highest-risk predictions" is a different
  question from "what matters overall" — `plot_high_risk_drivers` compares mean *signed* SHAP in
  the top-decile predicted-probability cohort against the population mean.
- **Observed DNA-rate-by-category chart.** No SHAP involved — a plain historical crosstab, the
  chart most likely to be legible to non-technical stakeholders and directly cross-checkable
  against their own experience.

**Per-site outputs, all under `Data/<site>/`:** `shap_summary_plot.png` (beeswarm),
`shap_grouped_importance.png`/`.csv`, `shap_categorical_breakdown.png`,
`shap_high_risk_drivers.png`, `observed_dna_rate_by_category.png`/`.csv`, plus the 4 persisted
artifact files.

**Cross-site comparison:** `Feature_Importance_Analysis.py` now also reads all 4 sites' persisted
artifacts and produces `Data/shap_importance_universal.png`/`.csv`, mirroring the existing
gain-based universal/unique-feature comparison — lets the two methods be checked against each
other rather than presenting SHAP as a black-box replacement.

## 4. Per-specialty breakdown (`src/analysis/Specialty_SHAP_Analysis.py`)

Answers "should this be split by service" properly: rather than retraining a model per specialty
(small samples, unstable, a different exercise from the per-site models), this reuses each site's
already-persisted SHAP sample and aggregates by which `Specialty_*` one-hot dummy is set —
respecting interactions with Specialty since the model was trained jointly, at no extra training
or SHAP-compute cost. Deliberately a standalone script, not wired into training, so it can be
re-run on demand any time after a site has been evaluated at least once:

```
python src/analysis/Specialty_SHAP_Analysis.py
```

Per site, under `Data/<site>/specialty_shap/`: for every specialty with ≥50 sampled rows (smaller
ones are skipped and reported, not silently dropped) — `shap_importance_<specialty>.png`/`.csv`
(magnitude-only ranking) and `shap_beeswarm_<specialty>.png` (directional). Across all specialties
in a site: `shap_importance_universal_across_specialties.png`/`.csv` and
`shap_importance_unique_to_specialty.csv`.

**St Barts example finding:** only 4 low-magnitude specialty-unique drivers vs 9 universal ones —
the global per-site view is already largely representative there. Worth checking the other 3
sites' output before generalising that conclusion trust-wide.

## 5. Two unrelated latent bugs found and fixed

Both pre-existing, surfaced only because this work required actually running
`Feature_Importance_Analysis.py` as a standalone script for the first time:

1. `from config import DATA_DIR` was silently resolving to an unrelated PyPI `config` package
   installed in the `op_dna` conda env, instead of the repo's own `config.py` — because a plain
   `python script.py` invocation puts the script's own directory on `sys.path`, not the repo root.
   Fixed with the same explicit `sys.path` bootstrap `Outpatient_Forecast.py` already used.
   `Clean_Train_Data.py` and `View_Forecast_Decisions_For_Patient.py` were not checked for the
   same risk.
2. The script's trailing `plt.show()` calls hang indefinitely with no display attached. Fixed by
   forcing `matplotlib.use("Agg")` before importing pyplot, matching `Train_XGBoost_Site.py`'s
   existing convention.

## Not done / recommended follow-ups

- Extend the categorical-breakdown and high-risk-driver charts to run per specialty too (currently
  only the site-level versions and the specialty beeswarm exist).
- SHAP dependence plots for top numeric features, per-patient example waterfall plots, and a
  calibration/reliability plot were discussed and deliberately not built — see the reasoning in
  this session's plan file / conversation history if revisiting.
- The `high_nulls`/`high_correlation` comma bug in `Clean_Train_Data.py` (section 2 above).
