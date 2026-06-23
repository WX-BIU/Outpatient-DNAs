import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from sqlalchemy import create_engine
import urllib

from config import DATA_DIR, sql_connection_string

engine = create_engine(sql_connection_string())


query = f"""
        SELECT 
            opa.[CDS OPA ID], 
            opa.[Attended or Did Not Attend Code],
            opa.[Attended or Did Not Attend],
            opa.[Attendance Outcome]
        FROM [BH_INFORMATION].[dbo].[WX_Historical_OP_Dataset] op
        Left Join BH_REPORTING.[main].[OPA_Daily] opa 
            on opa.[CDS OPA ID] = CDS_OPA_ID
        WHERE Reporting_Site = 'Whipps Cross'
            and opa.[Cancellation Date] IS NULL
    """

print(query)

outcomes = pd.read_sql(query, engine)

outcomes = pa.Table.from_pandas(outcomes)


save_path = f"{DATA_DIR}/OP_Historical_OP_Whipps_Cross_Outcomes.parquet"
# print(save_path)

pq.write_table(outcomes, save_path)


# This is the output of the one year forecast model,
# which will be used to compare against the actuals
forecast_path = f"{DATA_DIR}/OP_Historical_OP_Risk_Whipps Cross.parquet"

df = pd.read_parquet(forecast_path)

actuals = pq.read_table(
    save_path,
    columns=[
        "CDS OPA ID",
        "Attended or Did Not Attend Code",
        "Attended or Did Not Attend",
    ],
).to_pandas()


df.head()


result_df = df.merge(
    actuals, left_on="CDS_OPA_ID", right_on="CDS OPA ID", how="left"
)

result_df.head()

result_df["Attended or Did Not Attend"].unique()

result_df["DNA_Flag"] = result_df["Attended or Did Not Attend"].apply(
    lambda x: 1 if x == "Did Not Attend" else 0
)


def DNA_Risk(prob):
    if prob < 0.15:
        return "Low"
    elif prob < 0.50:
        return "Medium"
    elif prob < 0.80:
        return "High"
    else:
        return "Very High"


def Confidence_Score_Txt(confidence):
    if confidence < 0.5:
        return "Low"
    elif confidence < 0.8:
        return "Medium"
    elif confidence < 0.9:
        return "High"
    else:
        return "Very High"


def High_Risk_DNA(prob, conf):
    if prob > 0.8 and conf > 0.8:
        return 1
    return 0


data = result_df.copy()

data["Risk"] = data["DNA_Prob_Forecast"].apply(DNA_Risk)
data["Confidence"] = data["Confidence_Score"].apply(Confidence_Score_Txt)

condition = (data["DNA_Prob_Forecast"] > 0.7) & (
    data["Confidence_Score"] > 0.7
)
data["High_Risk_DNA"] = condition.astype(int)

# data['High_Risk_DNA'] = data['DNA_Prob_Forecast','Confidence_Score'].apply(High_Risk_DNA)
data["Probabilty"] = data["DNA_Prob_Forecast"] * 100


data.head()
