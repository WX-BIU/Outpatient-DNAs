
import pandas as pd
import pyodbc
from sqlalchemy import create_engine
import urllib
import pickle
import pyarrow as pa
import pyarrow.parquet as pq

from config import DATA_DIR, sql_connection_string

engine = create_engine(sql_connection_string())


sites = ["Royal London"]
    #"Whipps Cross", "Newham", "St Bart's", "Royal London"]

for site in sites:
    safe_site = site.replace("'", "''")  # Escape single quotes for SQL
    query = f"""
        SELECT *
        FROM [BH_INFORMATION].[dbo].[OP_Training_Dataset]
        WHERE Reporting_Site = '{safe_site}'
    """
    df = pd.read_sql(query, engine)
    table = pa.Table.from_pandas(df)
    pq.write_table(table, f'{DATA_DIR}/OP_Training_Data_{safe_site}.parquet')

engine.dispose()
