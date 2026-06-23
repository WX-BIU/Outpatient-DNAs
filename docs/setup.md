# Setup

## Requirements

- Python 3.11
- ODBC Driver 17 for SQL Server
- Access to the Trust's SQL Server instance (Windows/AD integrated auth)

```bash
pip install -r requirements.txt
```

## Configuration

Copy `.env.example` to `.env` and fill in real values for your environment.
`.env` is gitignored and must never be committed.

| Variable | Description |
|---|---|
| `OP_SQL_SERVER` | SQL Server hostname/instance, e.g. `myserver,1433` |
| `OP_SQL_DATABASE` | Primary database (default `BH_INFORMATION`) |
| `OP_SQL_REPORTING_DATABASE` | Reporting database (default `BH_REPORTING`) |
| `OP_SQL_VIEW_SCHEMA` | Schema the combined forecast view is published under |
| `OP_DATA_DIR` | Local/network folder for data and model artifacts |
| `OP_UTILITIES_PATH` | Optional path to shared internal utility modules |
| `OP_NOTIFY_EMAIL_SENDER` / `_TO` / `_CC` | Outlook failure-notification addresses |

## Running

```bash
# Train a single site's model
python src/training/Train_XGBoost_Site.py "Royal London"

# Run the full extract -> clean -> forecast -> store pipeline
python src/forecast/Outpatient_Forecast.py

# Launch the dashboard
streamlit run src/forecast/OP_Forecast_App.py
```

## Repo layout

```
src/forecast/   extract, clean, forecast, and Streamlit app
src/training/   model + encoder training
src/analysis/   ad hoc performance/feature analysis (not production)
src/utils/      diagnostic/debugging scripts
sql/            SQL Server extract scripts and views
schema/         header-only stubs describing every input/output file shape
config.py       centralised environment configuration
```

`Data/`, `Results/`, `Research/`, `Old_Scripts/`, and `Documentation/` are
gitignored and contain private Trust data — never commit into them.
