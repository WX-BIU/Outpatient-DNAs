import logging
import pandas as pd
import numpy as np
import pyodbc
from sklearn.preprocessing import LabelEncoder
from collections import Counter
from xgboost import XGBClassifier
from joblib import load
import win32com.client
import inspect
import sys
from sqlalchemy import create_engine
import urllib
import pickle
import pyarrow as pa
import pyarrow.parquet as pq

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from config import (
    DATA_DIR,
    NOTIFY_EMAIL_CC,
    NOTIFY_EMAIL_SENDER,
    NOTIFY_EMAIL_TO,
    UTILITIES_PATH,
    sql_connection_string,
)
from feature_lists import (
    system_fields as system,
    demographics,
    oupatient_base,
    outpatient_scores,
    last_ae,
    service_factors,
    service_usage,
    last_admission,
    bloods,
    drugs,
    imaging,
    label_encode,
    one_hot_encode,
    encode_differently,
)

if UTILITIES_PATH:
    sys.path.insert(1, UTILITIES_PATH)

# import startEndLogDateTime as log #type: ignore

p = logging.basicConfig(level=logging.INFO)
logging.info("Active log file: %s", p)

# Set up field handling
# (one_hot_encode gets re-filtered against df.columns further down, matching the
# pattern in Clean_Train_Data.py / View_Forecast_Decisions_For_Patient.py)

# Extract latest extract from SQL Server and save to parquet files
def extract_data_from_sql(site_name):

    localFunction = inspect.stack()[0][3]
    callerFunction = inspect.stack()[1][3]
    # endFunction = logging.startText(localFunction, callerFunction)

    # site_name = 'Whipps Cross'

    engine = create_engine(sql_connection_string())

    if site_name == "St Barts":
        safe_site = "St Bart's"
    else:
        safe_site = site_name

    # print(safe_site)

    safe_site = safe_site.replace("'", "''")  # Escape single quotes for SQL

    query = f"""
        SELECT op.*
        FROM [BH_INFORMATION].[dbo].[Trust_Outpatient_Future_Dataset] op
        Left Join BH_REPORTING.[main].[OPA_Daily] opa on opa.[CDS OPA ID] = CDS_OPA_ID
        WHERE Reporting_Site = '{safe_site}'
         and opa.[Cancellation Date] IS NULL
    """

    print(query)

    df = pd.read_sql(query, engine)
    table = pa.Table.from_pandas(df)

    # df.head()
    # df.count()
    # print(df['Activity_Date'].min())

    save_path = f"{DATA_DIR}/OP_Future_Dataset_{site_name}.parquet"
    # print(save_path)

    pq.write_table(table, save_path)
    engine.dispose()

    # log.endText(endFunction)

    return f"Copied {len(df)} rows to {save_path}"


# Loop through all of the sites and save the data into parquet files
def process_data(site):

    localFunction = inspect.stack()[0][3]
    callerFunction = inspect.stack()[1][3]
    # endFunction = log.startText(localFunction, callerFunction)

    site = site
    # site = safe_site
    # site = 'Whipps Cross'
    print(f"Processing data for {site}...")

    df = pq.read_table(
        f"{DATA_DIR}/OP_Future_Dataset_{site}.parquet"
    ).to_pandas()

    # df.count()

    df["drug_flag"] = (
        (df[drugs].ne(0) & df[drugs].notna()).any(axis=1).astype(int)
    )
    df["img_flag"] = df[imaging].notna().any(axis=1).astype(int)
    df["last_admission_flag"] = (
        (df[last_admission].ne(0) & df[last_admission].notna())
        .any(axis=1)
        .astype(int)
    )
    df["last_ae_flag"] = (
        (df[last_ae].ne(0) & df[last_ae].notna()).any(axis=1).astype(int)
    )
    df["service_factors_flag"] = (
        (df[service_factors].ne(0) & df[service_factors].notna())
        .any(axis=1)
        .astype(int)
    )
    df["service_usage_flag"] = (
        (df[service_usage].ne(0) & df[service_usage].notna())
        .any(axis=1)
        .astype(int)
    )
    df["bloods_flag"] = (
        ((df[bloods] != 0) & df[bloods].notna()).any(axis=1).astype(int)
    )
    df["UBRN_flag"] = df["UBRN"].notnull().astype(int)
    df["NOK_Mob_flag"] = df["NOK Mobile Telephone"].notnull().astype(int)
    df["NOK_Address_flag"] = df["NOK PostCode"].notnull().astype(int)
    df["Pathway_flag"] = df["Patient Pathway Id"].notnull().astype(int)
    df["Has_Slot_Template_flag"] = df["Slot Template"].notnull().astype(int)
    df["Slot Start DateTime"] = pd.to_datetime(
        df["Slot Start DateTime"], errors="coerce"
    )
    df["Slot_Time"] = df["Slot Start DateTime"].dt.time
    df["Activity_Date"] = pd.to_datetime(df["Activity_Date"], errors="coerce")
    df["Day_of_Week"] = df["Activity_Date"].dt.day_name()
    df["Month"] = df["Activity_Date"].dt.month_name()
    df["Has_Mobile_Number"] = df["Mobile Telephone"].notnull().astype(int)

    # one hot encode (one_hot_encode imported from feature_lists at module level;
    # filtered to a local name here, not reassigned, to avoid shadowing the
    # module-level import within this function's scope)

    active_one_hot_cols = [col for col in one_hot_encode if col in df.columns]
    one_hot = pd.get_dummies(df[active_one_hot_cols])
    df = df.drop(active_one_hot_cols, axis=1)
    # Combine the one-hot encoded columns with the original DataFrame
    df = df.join(one_hot)
    del one_hot

    for col in label_encode:
        if col in df.columns:
            df[col] = (
                df[col].fillna("missing").astype(str).str.strip().str.lower()
            )

    df = df.drop(columns="RTT Status_Did not attend", errors="ignore")

    encoderFile = f"{DATA_DIR}/ordinal_encoder_all_sites.pkl"
    with open(encoderFile, "rb") as f:
        loaded_encoder = pickle.load(f)

    df[label_encode] = loaded_encoder.transform(df[label_encode].astype(str))

    site = site.replace(
        "'", ""
    )  # Replace spaces with underscores for file naming

    csvFile = f"{DATA_DIR}/xgboost_DNA_{site}_features.csv"
    required_features_df = pd.read_csv(csvFile)
    required_columns = required_features_df["feature"].tolist()

    p_df = df["Problem_List"]
    df["Problem_List_Flag"] = df["Problem_List"].notnull().astype(int)
    p_df = df["Problem_List"]

    problem_series = p_df.dropna().str.split(", ").explode()

    required_problems = required_features_df[
        required_features_df["feature"].str.contains("Problem_")
    ]["feature"]
    required_problems = required_problems.str.replace("Problem_", "").tolist()

    # Build all Problem_* columns in one pass and concat once, rather than assigning
    # each column individually (avoids fragmenting the DataFrame - see pandas
    # PerformanceWarning - and is much faster for the ~50 required_problems).
    problem_sets = p_df.apply(
        lambda x: set(x.split(", ")) if pd.notna(x) else set()
    )
    problem_cols = pd.DataFrame(
        {
            f"Problem_{problem}": problem_sets.apply(
                lambda s, problem=problem: int(problem in s)
            )
            for problem in required_problems
        },
        index=df.index,
    )
    # Drop any same-named columns first so concat can't create duplicate column
    # labels (pd.concat does not overwrite like df[col] = ... would).
    df = df.drop(columns=problem_cols.columns, errors="ignore")
    df = pd.concat([df, problem_cols], axis=1)

    # drop the problem list column
    df.drop(columns=["Problem_List"], inplace=True, errors="ignore")

    # handle special characters in column names
    df.columns = df.columns.str.replace(r"[\[\]<>]", "_", regex=True)
    special_characters = df.columns[
        df.columns.str.contains(r"[\[\]<>]")
    ].tolist()

    missing_columns = [
        col for col in required_columns if col not in df.columns
    ]
    extra_columns = [col for col in df.columns if col not in required_columns]

    df.drop(columns=extra_columns, inplace=True, errors="ignore")

    correct_types = pd.read_csv(
        f"{DATA_DIR}/Corrected_Column_Types.csv", header=None
    )

    numeric_cols = correct_types[correct_types[1].isin(["int64", "int32"])][
        0
    ].tolist()
    boolean_cols = correct_types[correct_types[1] == "bool"][0].tolist()
    date_cols = correct_types[correct_types[1] == "date"][0].tolist()
    float_cols = correct_types[correct_types[1].isin(["float64", "float32"])][
        0
    ].tolist()

    for col in boolean_cols:
        if col in df.columns:
            try:
                df[col] = df[col].replace({"Y": 1, "N": 0})
            except Exception as e:
                print(f"Error converting column {col}: {e}")
        else:
            print(f"Column {col} not found in DataFrame.")

    # Convert columns to appropriate data types
    for col in df.columns:
        if col in numeric_cols:
            try:
                df[col] = pd.to_numeric(
                    df[col], errors="coerce"
                )  # Convert to numeric, coercing errors to NaN
                df[col] = (
                    df[col].fillna(0).astype("int", errors="ignore")
                )  # Fill NaN with 0 before converting to int
                # print(f"Column {col} converted to numeric.")
            except Exception as e:
                print(f"Error converting column {col}: {e}")
        elif col in date_cols:
            df[col] = pd.to_datetime(df[col], errors="coerce")
        elif col in boolean_cols:
            df[col] = (
                pd.to_numeric(df[col], errors="coerce").fillna(0).astype(bool)
            )  # default to false
        elif col in float_cols:
            try:
                df[col] = df[col].astype("float")
            except Exception as e:
                # print(f"Error in float. Now stripping text from {col}: {e}")

                try:
                    df[col] = (
                        df[col]
                        .astype(str)
                        .str.replace(
                            r"[^\d.-]", "", regex=True
                        )  # Remove non-numeric characters
                        .replace("", np.nan)  # Replace empty strings with NaN
                        .astype(float)  # Convert to float
                    )
                except Exception as e:
                    print(
                        f"Error remains in {col} even after string processing: {e}"
                    )
        elif "Booking Staff" in col:
            df[col] = df[col].astype(bool)
            print(f"Column {col} converted to boolean.")

        elif df[col].nunique() == 2 and (
            col not in numeric_cols + boolean_cols + date_cols + float_cols
        ):
            df[col] = df[col].astype(bool)
            # print(f"Column {col} converted to boolean.")
        else:
            pass
            # print(f"Column {col} not found in the specified types.")

    # Build all missing-required-column fill-ins in one pass and concat once,
    # rather than assigning each column individually (avoids fragmenting the
    # DataFrame - see pandas PerformanceWarning).
    cols_to_add = [col for col in required_columns if col not in df.columns]
    if cols_to_add:
        fill_df = pd.DataFrame(0, index=df.index, columns=cols_to_add)
        df = pd.concat([df, fill_df], axis=1)

    df = df[df.columns.intersection(required_columns)]

    # Check if all required columns are present in the DataFrame
    missing_columns = [
        col for col in required_columns if col not in df.columns
    ]
    extra_columns = [col for col in df.columns if col not in required_columns]

    # Print the results
    if not missing_columns and not extra_columns:
        print("All headers in the table match the values in the list.")
    else:
        if missing_columns:
            print("Missing columns in the DataFrame:", missing_columns)
        if extra_columns:
            print("Extra columns in the DataFrame:", extra_columns)

    # log.endText(endFunction)
    return df

    # table = pa.Table.from_pandas(df)
    # pq.write_table(table, f'/Data/OP_Future_{site}.parquet')
    # print(f"Processed data for {site} and saved to parquet file.")


def prediction_certainty(model, X):
    probabilities = model.predict_proba(X)
    certainty = (
        np.max(probabilities, axis=1)
        - np.partition(probabilities, -2, axis=1)[:, -2]
    )
    return certainty


def predict_dna(df, site):

    localFunction = inspect.stack()[0][3]
    callerFunction = inspect.stack()[1][3]
    # endFunction = log.startText(localFunction, callerFunction)

    # df_processed = pq.read_table(f'/Data/OP_Future_{site}.parquet').to_pandas()

    safe_site = site.replace(
        "'", ""
    )  # Replace spaces with underscores for file naming

    df_processed = df.copy()

    jsonFile = f"{DATA_DIR}/xgboost_DNA_{safe_site}.json"
    model = XGBClassifier()
    model.load_model(jsonFile)

    model_features = model.get_booster().feature_names
    df_columns = df_processed.columns.tolist()
    df_processed = df_processed[
        model_features
    ]  # Keep only the columns required by the model
    missing_columns = [col for col in model_features if col not in df_columns]
    extra_columns = [col for col in df_columns if col not in model_features]

    print("Missing columns:", missing_columns)
    print("Extra columns:", extra_columns)

    dna_forecast = model.predict(df_processed)

    y_predict_prob_raw = model.predict_proba(df_processed)
    y_pred_prob = y_predict_prob_raw[:, 1]
    y_pred_certainty = (
        np.max(y_predict_prob_raw, axis=1)
        - np.partition(y_predict_prob_raw, -2, axis=1)[:, -2]
    )

    forecast_df = pd.DataFrame(dna_forecast, columns=["DNA_Forecast"])
    forecast_prob_df = pd.DataFrame(y_pred_prob, columns=["DNA_Prob_Forecast"])
    forecast_certainty_df = pd.DataFrame(
        y_pred_certainty, columns=["Confidence_Score"]
    )

    df_with_forecast = df_processed.copy()
    df_with_forecast = pd.concat(
        [
            df_with_forecast,
            forecast_df,
            forecast_prob_df,
            forecast_certainty_df,
        ],
        axis=1,
    )

    base_data = pq.read_table(
        f"{DATA_DIR}/OP_Future_Dataset_{site}.parquet"
    ).to_pandas()
    base_data = base_data[
        [
            "CDS_OPA_ID",
            "Reporting_Site",
            "MRN",
            "Activity_Date",
            "Specialty",
            "Fin Number",
            "Appointment Type",
            "Appointment Location Text",
            "Mobile Telephone",
            "Resource",
            "Attended or Did Not Attend",
        ]
    ]

    base_data_with_forecast = pd.concat(
        [
            base_data,
            forecast_df["DNA_Forecast"],
            forecast_prob_df["DNA_Prob_Forecast"],
            forecast_certainty_df[["Confidence_Score"]],
        ],
        axis=1,
    )

    table = pa.Table.from_pandas(base_data_with_forecast)

    forecast_file = f"{DATA_DIR}/OP_Forecast_{site}.parquet"
    pq.write_table(table, forecast_file)

    # log.endText(endFunction)
    return base_data_with_forecast


def store_to_sql(site, base_data_with_forecast):

    localFunction = inspect.stack()[0][3]
    callerFunction = inspect.stack()[1][3]
    # endFunction = log.startText(localFunction, callerFunction)

    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    site_name = site.replace("'", "")

    table_name = f"{site_name}_Future_OP_Forecast"

    # Create the SQLAlchemy engine
    engine = create_engine(sql_connection_string())

    # Store the DataFrame into the SQL table
    try:
        with engine.begin() as connection:
            base_data_with_forecast.to_sql(
                table_name,
                connection,
                schema="dbo",
                if_exists="replace",
                index=False,
                chunksize=10000,
            )
        print(
            f"DataFrame successfully stored in the table '{table_name}' in batches of 5000 rows."
        )
        # emailSuccess()
    except Exception as e:
        print(f"An error occurred: {e}")
        engine.dispose()
        emailFailure()
    finally:
        # Dispose of the engine
        engine.dispose()

    # log.endText(endFunction)


def combine_parquet_files():
    localFunction = inspect.stack()[0][3]
    callerFunction = inspect.stack()[1][3]
    # endFunction = log.startText(localFunction, callerFunction)

    # Combine all parquet files into one
    import glob

    file_pattern = f"{DATA_DIR}/OP_Future_Dataset_*.parquet"
    all_files = glob.glob(file_pattern)

    if not all_files:
        print("No parquet files found.")
        return

    combined_df = pd.concat(
        [pq.read_table(file).to_pandas() for file in all_files],
        ignore_index=True,
    )

    combined_file_path = f"{DATA_DIR}/Combined_OP_Future_Dataset.parquet"
    pq.write_table(pa.Table.from_pandas(combined_df), combined_file_path)

    # log.endText(endFunction)


def main():  # site = "Newham"

    # ["St Barts"]: #
    for site in ["Whipps Cross", "Newham", "St Bart's", "Royal London"]:
        print(f"Extracting data for {site}...")
        print(extract_data_from_sql(site))
        # site = "Royal London"

        print(f"Processing data for {site}...")
        df = process_data(site)

        print(f"Predicting DNA for {site}...")
        df = predict_dna(df, site)

        print(f"Storing data for {site}...")
        store_to_sql(site, df)

    print("All sites processed successfully.")


def emailFailure():
    localFunction = inspect.stack()[0][3]
    callerFunction = inspect.stack()[1][3]
    # endFunction = log.startText(localFunction, callerFunction)

    outlook = win32com.client.Dispatch("outlook.application")
    mail = outlook.CreateItem(0)
    mail.SentOnBehalfOfName = NOTIFY_EMAIL_SENDER
    # now = log.getTimeStampUK()
    # nowData = log.getTimeStampSQL()
    mail.To = NOTIFY_EMAIL_TO
    mail.Cc = NOTIFY_EMAIL_CC
    mail.Subject = f"""Outpatient DNA Forecast: Failure. {now}"""

    mail.Body = f"""Outpatient DNA Forecast failed.
    Failed at {nowData}.
    This is an automatically generated email.
        """
    mail.Send()
    del mail
    del outlook
    # logging.info("Email sent successfully.")
    # logging.endText(endFunction)


if __name__ == "__main__":
    main()

# file_location = f"R:/01 Whipps Cross BI/4 Projects/Outpatient DNAs/Data/OP_Future_Dataset_St Bart's.parquet"

# df = pq.read_table(file_location).to_pandas()


# print(df['Activity_Date'].min())

# print(df.head())
# %%
