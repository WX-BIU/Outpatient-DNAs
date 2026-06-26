# Pipeline Data Flow — Reference for Data Scientists

This is the single reference for "what reads what, and what does it produce" across the whole
Outpatient DNA forecast pipeline — SQL layer and Python layer together. For the narrative
version (why each stage exists) see [architecture.md](architecture.md); this doc is the detailed
ins/outs map plus a diagram.

There is **no orchestrator/scheduler in this repo** — each stage below is triggered manually or
by an externally-configured scheduled task. The order below is the order they must run in.

## Diagram

```mermaid
flowchart TD
    subgraph SRC["Upstream source systems (read-only)"]
        OPA[BH_REPORTING.main.OPA_Daily]
        APC[BH_REPORTING.main.APC_Daily]
        AE[BH_REPORTING.main.AE_Daily]
        MED[BH_REPORTING.EPMA.Medication_Orders]
        DW[BH_DATAWAREHOUSE.* CDS/PI_CDE/PC_PROBLEMS]
        REF[BH_REFERENCE.* postcode/grid lookups]
        IMG[BH_IMAGING.dbo.Vw_BartsActivity]
        IPF[BH_INFORMATION.dbo blood/urea culture\n owned by Inpatient Forecast pipeline]
    end

    subgraph SQLTRAIN["SQL — Training data build (Step_1 + Step_2)"]
        S1[Step_1_OP_Training_Data.sql\nCharlson/NEWS/frailty + appointment set]
        S2[Step_2_Outpatient_Training_Data.sql\nadds AE/LoS/imaging/problems/bloods/drugs]
        TRAINDS[(OP_Training_Dataset /\nWX_Outpatient_Training_Dataset)]
        S1 --> S2 --> TRAINDS
    end

    subgraph SQLFUTURE["SQL — Future data build (Step_3 / live stored proc)"]
        S3[Step_3_Future_OP_Data_All_Optimised.sql\nor Usp_ML_OP_DNA_Forecast_Data]
        FUTUREDS[(OP_Future_Dataset /\nTrust_Outpatient_Future_Dataset)]
        S3 --> FUTUREDS
    end

    SRC --> S1
    SRC --> S3

    subgraph PYTRAIN["Python — Training (one-off / as-needed)"]
        TLE[Train_Label_Encoder_All_Trust.py]
        ENC[(Data/ordinal_encoder_all_sites.pkl)]
        CTD[Clean_Train_Data.py\nper site]
        PROC[(Data/OP_Training_Data__Processed_&lt;site&gt;.parquet)]
        TXG[Train_XGBoost_Site.py &lt;site&gt;]
        MODEL[(Data/xgboost_DNA_&lt;site&gt;.json\n+ _features.csv)]
        TLE --> ENC
        TRAINDS -. per-site parquet .-> CTD
        ENC --> CTD --> PROC --> TXG --> MODEL
    end

    subgraph PYFORECAST["Python — Forecast (scheduled run)"]
        OF[Outpatient_Forecast.py\norchestrates Data_Extract.py per site]
        DE[Data_Extract.py functions:\nextract_data_from_sql -> process_data -> predict_dna -> store_to_sql]
        SITEOUT[(BH_INFORMATION.dbo.&lt;Site&gt;_Future_OP_Forecast)]
        COMBVIEW[(vw_Combined_Future_OP_Forecast)]
        OF --> DE
        FUTUREDS --> DE
        ENC --> DE
        MODEL --> DE
        DE --> SITEOUT --> COMBVIEW
    end

    subgraph SERVE["Serve"]
        APP[OP_Forecast_App.py\nStreamlit dashboard]
    end
    COMBVIEW --> APP

    subgraph MON["Monitoring"]
        DBG[sql/Debug_Scripts\nOP_Forecast_Table_Table_Registry\n+ Monitoring_Log]
    end
    TRAINDS -. row count / freshness .-> DBG
    FUTUREDS -. row count / freshness .-> DBG
    SITEOUT -. row count / freshness .-> DBG
    SRC -. row count / freshness .-> DBG

    subgraph ANALYSIS["Python — Analysis (ad hoc, not production)"]
        OH[Outpatient_Historical.py]
        RPA[Risk_Performance_Analysis.py]
        RSA[Risk_Scores_vs_Actuals.py]
        FIA[Feature_Importance_Analysis.py]
    end
    MODEL --> FIA
    MODEL --> OH
    OH --> RSA --> RPA

    subgraph UTIL["Python — Utilities (debugging)"]
        TMD[Test_Model_Dependancies.py]
        VFD[View_Forecast_Decisions_For_Patient.py\nSHAP explainability]
    end
    MODEL --> TMD
    MODEL --> VFD
    FUTUREDS --> VFD
```

## Stage-by-stage detail

### 1. SQL — Training data build

| Script | Reads | Writes |
|---|---|---|
| `sql/Step_1_OP_Training_Data.sql` | `OPA_Daily`, `APC_Daily`, `CDS_APC_ICD_DIAG`, `CDS_APC_TAIL`, `PI_CDE_CLINICAL_EVENT` (frailty/NEWS), `Vw_SBH_IP_ED_Vital_Signs_TBL` | `WX_OP_Training_Set_Stage`, `OP_Training_Historic_IP`, `OP_Training_Historic_Charlston_Score`, `OP_Training_Max_NEWS`, plus the attendance/ambulance score logic embedded from `Embedded_Function_Outpatient_Scores.sql` |
| `sql/Step_2_Outpatient_Training_Data.sql` | Step_1 output, `AE_Daily`, `APC_Daily`, `PC_PROBLEMS`, `Vw_BartsActivity`, `Medication_Orders`, `PI_CDE_CLINICAL_EVENT` (bloods) | `OP_Training_Dataset` / `WX_Outpatient_Training_Dataset` — the full training feature table |

### 2. SQL — Future data build

| Script | Reads | Writes |
|---|---|---|
| `sql/Step_3_Future_OP_Data_All_Optimised.sql` (dev) or `Usp_ML_OP_DNA_Forecast_Data` stored proc (live, body in `debug_current_stored_proc.sql`) | Same source tables as Step_1/2 but windowed to the next 6 weeks, plus `Update_Function_Distance_to_Appointment.sql` logic and the blood/urea culture tables owned by the **Inpatient Forecast pipeline** | `OP_Future_Dataset` / `Trust_Outpatient_Future_Dataset` — mirrors the training table's shape for the appointments still to come |

### 3. Python — Training (run once, then only when retraining)

| Order | Script | Reads | Writes |
|---|---|---|---|
| 1 | `src/training/Train_Label_Encoder_All_Trust.py` | `Data/OP_Training_Data_<site>.parquet` for all 4 sites | `Data/ordinal_encoder_all_sites.pkl` — shared ordinal encoder, must exist before step 2 |
| 2 | `src/forecast/Clean_Train_Data.py` (per site — currently hardcoded to Royal London, needs editing per site) | `Data/OP_Training_Data_<site>.parquet`, the encoder pkl, `Data/Corrected_Column_Types.csv` | `Data/OP_Training_Data__Processed_<site>.parquet`, `Data/Input_Headers.csv` |
| 3 | `src/training/Train_XGBoost_Site.py "<site>" [--evaluate\|--features]` | `Data/OP_Training_Data__Processed_<site>.parquet` | `Data/xgboost_DNA_<site>.json`, `Data/xgboost_DNA_<site>_features.csv`, and (with `--evaluate`) confusion matrix / ROC / feature-importance plots + `metrics_summary.csv` |

### 4. Python — Forecast (the scheduled production run)

| Script | Reads | Writes |
|---|---|---|
| `src/forecast/Outpatient_Forecast.py` (entry point — loops all 4 sites, emails on failure via `emailFailure()`) calling into `src/forecast/Data_Extract.py` | `Trust_Outpatient_Future_Dataset`/`OP_Future_Dataset` (SQL), `Data/ordinal_encoder_all_sites.pkl`, `Data/xgboost_DNA_<site>.json`, `Data/xgboost_DNA_<site>_features.csv`, `Data/Corrected_Column_Types.csv` | Per site: `Data/OP_Future_Dataset_<site>.parquet` → `Data/OP_Forecast_<site>.parquet` → SQL table `<Site>_Future_OP_Forecast`; combined into `Data/Combined_OP_Future_Dataset.parquet` and the `vw_Combined_Future_OP_Forecast` view |

### 5. Serve

| Script | Reads | Writes |
|---|---|---|
| `src/forecast/OP_Forecast_App.py` (Streamlit) | `vw_Combined_Future_OP_Forecast` (or `Trust_Future_OP_Forecast`) | Nothing — read-only dashboard with site/specialty/risk/date filters |

### 6. Monitoring

| Script | Reads | Writes |
|---|---|---|
| `sql/Debug_Scripts` | `OBJECT_ID`/`COUNT`/`MIN`/`MAX` against every table in the registry (source + pipeline output + forecast output) | `OP_Forecast_Table_Table_Registry`, `OP_Forecast_Table_Monitoring_Log` — single place to see if any upstream feed or pipeline output has gone stale or come up short |

### 7. Analysis & utilities (not part of the production run)

| Script | Reads | Writes |
|---|---|---|
| `src/analysis/Outpatient_Historical.py` | `WX_Historical_OP_Dataset`, `OPA_Daily`, encoder, Whipps Cross model | `Data/OP_Historical_OP_Risk_Whipps Cross.parquet`, `Whipps_Cross_Historical_OP_Forecast` (SQL) |
| `src/analysis/Risk_Scores_vs_Actuals.py` | The above parquet + `WX_Historical_OP_Dataset`/`OPA_Daily` for actual outcomes | `Data/OP_Historical_OP_Whipps_Cross_Outcomes.parquet` |
| `src/analysis/Risk_Performance_Analysis.py` | The risk + outcomes parquets above | `Performance_by_<dimension>.csv/png`, confusion matrices |
| `src/analysis/Feature_Importance_Analysis.py` | `Data/xgboost_DNA_<site>.json` for all 4 sites | `feature_importance_universal/unique_to_site/top20_<site>.csv` + charts |
| `src/utils/Test_Model_Dependancies.py` | `Data/xgboost_DNA_<site>.json` for all 4 sites | Console output only — flags feature-set drift between site models |
| `src/utils/View_Forecast_Decisions_For_Patient.py` | Future dataset, model, encoder, features for one site | SHAP decision/waterfall plots for a single patient (Encounter_Id hardcoded — change before use) |

## Known gaps worth knowing about

- **No orchestrator.** Nothing in the repo runs Step_1 → Step_2 → Step_3 → training → forecast automatically; each arrow above is a manual or externally-scheduled step.
- **`Clean_Train_Data.py` is hardcoded to one site** (Royal London) — re-run with edits for the other three before retraining all models.
- **Two source tables are owned elsewhere**: `WX_IP_Training_Latest_Blood_Culture`/`Latest_Urea_Culture` are populated by the separate Inpatient Forecast pipeline, not anything in this repo — if blood/urea-culture features look stale, check that pipeline, not this one.
- **`docs/architecture.md`** has the narrative/why version of this same flow; this file is the detailed ins/outs + diagram version — keep both in sync if a stage changes.
