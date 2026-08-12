"""Centralised environment configuration for the Outpatient DNA pipeline.

All Trust-specific values (server, database, file shares, notification
addresses) are loaded from environment variables so no Trust identifying
information is hardcoded in source. Copy .env.example to .env and fill in
real values for your environment; .env is gitignored.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

SQL_SERVER = os.environ["OP_SQL_SERVER"]
SQL_DATABASE = os.environ.get("OP_SQL_DATABASE", "BH_INFORMATION")
SQL_REPORTING_DATABASE = os.environ.get(
    "OP_SQL_REPORTING_DATABASE", "BH_REPORTING"
)
SQL_VIEW_SCHEMA = os.environ.get("OP_SQL_VIEW_SCHEMA", "dbo")

# Resolved relative to this file's own location (the repo root), not the
# process's current working directory. A bare relative "Data" only ever
# worked when something happened to launch from the repo root - e.g. `streamlit
# run` invoked from a different working directory (a shortcut, a scheduled
# task, a different cwd generally) would silently look for Data/ in the wrong
# place. Only SHAP explainability (patient_shap.py, which reads local
# Data/*.parquet + model artifacts) is affected by this - the rest of the app
# reads from SQL Server and doesn't depend on DATA_DIR at all, which is why
# this could break invisibly while everything else kept working.
_REPO_ROOT = Path(__file__).resolve().parent


def _resolve_dir(raw: str) -> str:
    p = Path(raw)
    resolved = p if p.is_absolute() else (_REPO_ROOT / p)
    return str(resolved).replace("\\", "/")


DATA_DIR = _resolve_dir(os.environ.get("OP_DATA_DIR", "Data"))
UTILITIES_PATH = os.environ.get("OP_UTILITIES_PATH", "")

# Shared-instance DuckDB file for the Patient Call List's contact log / model
# feedback tables - see .env.example for why this should be a network path.
CONTACT_LOG_DB = os.environ.get(
    "OP_CONTACT_LOG_DB", f"{DATA_DIR}/patient_contact_log.duckdb"
)

NOTIFY_EMAIL_SENDER = os.environ.get("OP_NOTIFY_EMAIL_SENDER", "")
NOTIFY_EMAIL_TO = os.environ.get("OP_NOTIFY_EMAIL_TO", "")
NOTIFY_EMAIL_CC = os.environ.get("OP_NOTIFY_EMAIL_CC", "")


def sql_connection_string() -> str:
    """SQLAlchemy connection string using Windows/AD integrated auth."""
    return (
        f"mssql+pyodbc://@{SQL_SERVER}/{SQL_DATABASE}"
        "?driver=ODBC+Driver+17+for+SQL+Server&Trusted_Connection=yes"
    )
