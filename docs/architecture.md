# Architecture

The pipeline predicts the probability that a patient will not attend
("DNA") a future outpatient appointment, per Trust site (Whipps Cross,
Newham, Royal London, St Bart's).

## Stages

1. **Extract** (`src/forecast/Data_Extract.py`, `src/training/...`) — pulls
   appointment, demographic, and clinical history data from SQL Server into
   per-site parquet files under `Data/` (gitignored, private).
2. **Clean & feature-engineer** (`src/forecast/Clean_Train_Data.py`) — one-hot
   and ordinal encoding, flag derivation (drug/imaging/admission flags), and
   dtype correction using `Data/Corrected_Column_Types.csv`.
3. **Train** (`src/training/Train_XGBoost_Site.py`,
   `Train_Label_Encoder_All_Trust.py`) — fits one `XGBClassifier` per site and
   a shared `OrdinalEncoder` across all sites; saves model/encoder artifacts
   to `Data/` (gitignored — see `schema/encoder_artifact_readme.md` for their
   structure). `--evaluate` also computes and persists a SHAP explanation
   sample per site — see [shap_explainability.md](shap_explainability.md).
4. **Forecast** (`src/forecast/Outpatient_Forecast.py`) — for each site:
   extracts future appointments, applies the same feature pipeline, scores
   them with the trained model, and writes results back to SQL Server and to
   `Data/OP_Forecast_<site>.parquet`.
5. **Serve** (`src/forecast/OP_Forecast_App.py`) — a Streamlit app built
   around a Prioritised Calling List (not a filter-and-browse dashboard):
   sidebar filters (site, specialty, clinic, resource, appointment type,
   risk, confidence, date) narrow a paginated, risk-sorted list read from
   the combined SQL Server forecast view, plus a daily impact banner and
   KPI cards (`src/forecast/ui_theme.py`). Each patient row has two
   actions: **Contact** (a logging-only dialog — a quick outcome
   radio+submit, or the full NHS call-script form, both writing to a local
   DuckDB `patient_contact_log` via `src/forecast/contact_log.py`) and
   **Explain** (a separate dialog showing the SHAP top factors and
   waterfall for that one appointment via `src/analysis/patient_shap.py`,
   plus a "Disagree with this forecast" input writing to DuckDB
   `model_feedback_log`). Headlines/Weekly Summary/Raw Data-Export are
   secondary tabs below the list. See `src/forecast/constants.py` for the
   shared risk threshold and outcome/barrier option lists, and
   `src/forecast/call_scripts.py` for the suggested-script content.
6. **Analyse** (`src/analysis/`) — ad hoc scripts comparing model performance
   against a baseline, feature importance (gain- and SHAP-based, including a
   per-specialty breakdown via `Specialty_SHAP_Analysis.py`), and risk scores
   vs. actual attendance outcomes. Not part of the production pipeline — see
   [shap_explainability.md](shap_explainability.md) for the SHAP layer.

## Data flow

```
SQL Server (BH_INFORMATION / BH_REPORTING)
   │  extract
   ▼
Data/*.parquet  (private, gitignored)
   │  clean + encode
   ▼
Data/OP_Training_Data__Processed_*.parquet
   │  train
   ▼
Data/xgboost_DNA_<site>.json + ordinal_encoder_all_sites.pkl
   │  score future appointments
   ▼
Data/OP_Forecast_<site>.parquet  →  SQL Server (<site>_Future_OP_Forecast)
   │
   ▼
Streamlit app (OP_Forecast_App.py) - Prioritised Calling List
   │  Contact / Explain actions
   ▼
DuckDB (patient_contact_log, model_feedback_log)
   - Data/patient_contact_log.duckdb by default, OP_CONTACT_LOG_DB in
     production - a shared network path, since this is one Streamlit
     instance the whole team opens, not a per-user local file.
```

`schema/` contains header-only stubs of every file in this flow so the shape
of inputs/outputs is documented without publishing real patient data.

For the detailed table-by-table / script-by-script ins-and-outs (including the SQL layer and a
full pipeline diagram), see [pipeline_data_flow.md](pipeline_data_flow.md).

## Configuration

All Trust-specific values (SQL Server hostname, schema names, data
directory, notification email addresses) are read from environment
variables via `config.py` — see [setup.md](setup.md).
