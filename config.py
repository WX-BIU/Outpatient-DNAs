"""Centralised environment configuration for the Outpatient DNA pipeline.

All Trust-specific values (server, database, file shares, notification
addresses) are loaded from environment variables so no Trust identifying
information is hardcoded in source. Copy .env.example to .env and fill in
real values for your environment; .env is gitignored.
"""

import os

from dotenv import load_dotenv

load_dotenv()

SQL_SERVER = os.environ["OP_SQL_SERVER"]
SQL_DATABASE = os.environ.get("OP_SQL_DATABASE", "BH_INFORMATION")
SQL_REPORTING_DATABASE = os.environ.get("OP_SQL_REPORTING_DATABASE", "BH_REPORTING")
SQL_VIEW_SCHEMA = os.environ.get("OP_SQL_VIEW_SCHEMA", "dbo")

DATA_DIR = os.environ.get("OP_DATA_DIR", "Data")
UTILITIES_PATH = os.environ.get("OP_UTILITIES_PATH", "")

NOTIFY_EMAIL_SENDER = os.environ.get("OP_NOTIFY_EMAIL_SENDER", "")
NOTIFY_EMAIL_TO = os.environ.get("OP_NOTIFY_EMAIL_TO", "")
NOTIFY_EMAIL_CC = os.environ.get("OP_NOTIFY_EMAIL_CC", "")


def sql_connection_string() -> str:
    """SQLAlchemy connection string using Windows/AD integrated auth."""
    return (
        f"mssql+pyodbc://@{SQL_SERVER}/{SQL_DATABASE}"
        "?driver=ODBC+Driver+17+for+SQL+Server&Trusted_Connection=yes"
    )
