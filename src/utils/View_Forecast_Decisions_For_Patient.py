#!/usr/bin/env python
# coding: utf-8

# In[ ]:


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

from pathlib import Path as _Path
sys.path.insert(0, str(_Path(__file__).resolve().parent.parent / "forecast"))

from config import DATA_DIR, sql_connection_string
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

#Set up field handling

  # Extract latest extract from SQL Server and save to parquet files
def extract_data_from_sql(site_name):

   #site_name = 'St Barts'

    engine = create_engine(sql_connection_string())

    query = f"""
        SELECT *
        FROM [BH_INFORMATION].[dbo].[OP_Future_Dataset]
        WHERE Encounter_Id = '237431175'
    """

    print(query)

    df = pd.read_sql(query, engine)
    table = pa.Table.from_pandas(df)


    #df.head()
    #df.count()
    #print(df['Activity_Date'].min())

    #print(save_path)



  #df.count()

    df['drug_flag'] = (df[drugs].ne(0) & df[drugs].notna()).any(axis=1).astype(int)
    df['img_flag'] = df[imaging].notna().any(axis=1).astype(int)
    df['last_admission_flag'] = (df[last_admission].ne(0) & df[last_admission].notna()).any(axis=1).astype(int)
    df['last_ae_flag'] = (df[last_ae].ne(0) & df[last_ae].notna()).any(axis=1).astype(int)
    df['service_factors_flag'] = (df[service_factors].ne(0) & df[service_factors].notna()).any(axis=1).astype(int)
    df['service_usage_flag'] = (df[service_usage].ne(0) & df[service_usage].notna()).any(axis=1).astype(int)
    df['bloods_flag'] = ((df[bloods] != 0) & df[bloods].notna()).any(axis=1).astype(int)
    df['UBRN_flag'] = df['UBRN'].notnull().astype(int)
    df['NOK_Mob_flag'] = df['NOK Mobile Telephone'].notnull().astype(int)
    df['NOK_Address_flag'] = df['NOK PostCode'].notnull().astype(int)
    df['Pathway_flag'] = df['Patient Pathway Id'].notnull().astype(int)
    df['Has_Slot_Template_flag'] = df['Slot Template'].notnull().astype(int)
    df['Slot Start DateTime'] = pd.to_datetime(df['Slot Start DateTime'], errors='coerce')
    df['Slot_Time'] = df['Slot Start DateTime'].dt.time
    df['Activity_Date'] = pd.to_datetime(df['Activity_Date'], errors='coerce')
    df['Day_of_Week'] = df['Activity_Date'].dt.day_name() 
    df['Month'] = df['Activity_Date'].dt.month_name()
    df['Has_Mobile_Number'] = df['Mobile Telephone'].notnull().astype(int)

    #one hot encode (one_hot_encode imported from feature_lists at module level;
    #filtered to a local name here, not reassigned, to avoid shadowing the
    #module-level import within this function's scope)

    active_one_hot_cols = [col for col in one_hot_encode if col in df.columns]
    one_hot = pd.get_dummies(df[active_one_hot_cols])
    df = df.drop(active_one_hot_cols, axis=1)
    # Combine the one-hot encoded columns with the original DataFrame
    df = df.join(one_hot)
    
    del one_hot

    for col in label_encode:
        if col in df.columns:
            df[col] = df[col].fillna('missing').astype(str).str.strip().str.lower()

    
    encoderFile = f"{DATA_DIR}/ordinal_encoder_all_sites.pkl"
    with open(encoderFile, 'rb') as f:
        loaded_encoder = pickle.load(f)

    df[label_encode] = loaded_encoder.transform(df[label_encode].astype(str))

    df['site'] = 'Newham'

    site = 'Newham'  # Example site name

  # Replace spaces with underscores for file naming

    csvFile = f"{DATA_DIR}/xgboost_DNA_{site}_features.csv"
    required_features_df = pd.read_csv(csvFile)
    required_columns = required_features_df['feature'].tolist()
    
    
    p_df = df['Problem_List']
    df['Problem_List_Flag'] = df['Problem_List'].notnull().astype(int)
    p_df = df['Problem_List']

    problem_series = p_df.dropna().str.split(', ').explode()

    required_problems = required_features_df[required_features_df['feature'].str.contains('Problem_')]['feature']
    required_problems = required_problems.str.replace('Problem_', '').tolist()

    for problem in required_problems:
        df[f'Problem_{problem}'] = p_df.apply(lambda x: int(problem in x.split(', ')) \
                                            if pd.notna(x) else 0)

    #drop the problem list column
    df.drop(columns=['Problem_List'], inplace=True, errors='ignore')

    #handle special characters in column names
    df.columns = df.columns.str.replace(r'[\[\]<>]', '_', regex=True)
    special_characters = df.columns[df.columns.str.contains(r'[\[\]<>]')].tolist()

    missing_columns = [col for col in required_columns if col not in df.columns]
    extra_columns = [col for col in df.columns if col not in required_columns]

    df.drop(columns=extra_columns, inplace=True, errors='ignore')

    correct_types = pd.read_csv(f'{DATA_DIR}/Corrected_Column_Types.csv', header=None)

    numeric_cols = correct_types[correct_types[1].isin(['int64', 'int32'])][0].tolist()
    boolean_cols = correct_types[correct_types[1] == 'bool'][0].tolist()
    date_cols = correct_types[correct_types[1] == 'date'][0].tolist()
    float_cols = correct_types[correct_types[1].isin(['float64', 'float32'])][0].tolist()

    for col in boolean_cols:
        if col in df.columns:
            try: 
                df[col] = df[col].replace({'Y': 1, 'N': 0})
            except Exception as e:
                print(f'Error converting column {col}: {e}')
        else :
            print(f'Column {col} not found in DataFrame.')


    # Convert columns to appropriate data types
    for col in df.columns:
        if col in numeric_cols:
            try:
                df[col] = pd.to_numeric(df[col], errors='coerce')  # Convert to numeric, coercing errors to NaN
                df[col] = df[col].fillna(0).astype('int',errors='ignore')  # Fill NaN with 0 before converting to int
                #print(f"Column {col} converted to numeric.")
            except Exception as e:
                print(f"Error converting column {col}: {e}")
        elif col in date_cols:
            df[col] = pd.to_datetime(df[col], errors='coerce')
        elif col in boolean_cols:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0).astype(bool)  # default to false
        elif col in float_cols:
            try:
                df[col] = df[col].astype('float')
            except Exception as e:
                #print(f"Error in float. Now stripping text from {col}: {e}")
                
                try:
                    df[col] = (
                        df[col]
                        .astype(str)
                        .str.replace(r'[^\d.-]', '', regex=True)  # Remove non-numeric characters
                        .replace('', np.nan)  # Replace empty strings with NaN
                        .astype(float)  # Convert to float
                    )
                except Exception as e:
                    print(f"Error remains in {col} even after string processing: {e}")
        elif 'Booking Staff' in col:
                df[col] = df[col].astype(bool)
                print(f"Column {col} converted to boolean.")
        
        elif df[col].nunique() == 2 and (col not in numeric_cols + boolean_cols + date_cols + float_cols):
            df[col] = df[col].astype(bool)
            #print(f"Column {col} converted to boolean.")       
        else:
            pass
            #print(f"Column {col} not found in the specified types.")
    
    for col in required_columns:
        if col not in df.columns:
            df[col] = 0  # Add the missing column with default value 0


    df = df[df.columns.intersection(required_columns)]

       # Check if all required columns are present in the DataFrame
    missing_columns = [col for col in required_columns if col not in df.columns]
    extra_columns = [col for col in df.columns if col not in required_columns]

    # Print the results
    if not missing_columns and not extra_columns:
        print("All headers in the table match the values in the list.")
    else:
        if missing_columns:
            print("Missing columns in the DataFrame:", missing_columns)
        if extra_columns:
            print("Extra columns in the DataFrame:", extra_columns)





def prediction_certainty(model, X):
    probabilities = model.predict_proba(X)
    certainty = np.max(probabilities, axis=1) - np.partition(probabilities, -2, axis=1)[:, -2]
    return certainty


def predict_dna(df, site):
    
    
    #df_processed = pq.read_table(f'/Data/OP_Future_{site}.parquet').to_pandas()

    safe_site = site.replace("'", "")  # Replace spaces with underscores for file naming

    df_processed = df.copy()

    jsonFile = f"{DATA_DIR}/xgboost_DNA_{safe_site}.json"
    model = XGBClassifier()
    model.load_model(jsonFile)

    model_features = model.get_booster().feature_names
    df_columns = df_processed.columns.tolist()
    df_processed = df_processed[model_features]  # Keep only the columns required by the model
    missing_columns = [col for col in model_features if col not in df_columns]
    extra_columns = [col for col in df_columns if col not in model_features]

    print("Missing columns:", missing_columns)
    print("Extra columns:", extra_columns)

    dna_forecast = model.predict(df_processed)
    
    y_predict_prob_raw = model.predict_proba(df_processed)
    y_pred_prob = y_predict_prob_raw[:, 1]
    y_pred_certainty = np.max(y_predict_prob_raw, axis=1) - np.partition(y_predict_prob_raw, -2, axis=1)[:, -2]


    forecast_df = pd.DataFrame(dna_forecast, columns=['DNA_Forecast'])
    forecast_prob_df = pd.DataFrame(y_pred_prob, columns=['DNA_Prob_Forecast'])
    forecast_certainty_df = pd.DataFrame(y_pred_certainty, columns=['Confidence_Score'])

    df_with_forecast = df_processed.copy()
    df_with_forecast = pd.concat([df_with_forecast, forecast_df, forecast_prob_df, forecast_certainty_df], axis=1)

    df_with_forecast.head()


import shap

# Load your trained model (already done in your code)
# model = XGBClassifier()
# model.load_model(jsonFile)

# Create a SHAP TreeExplainer
explainer = shap.TreeExplainer(model)

# Calculate SHAP values for your processed data
shap_values = explainer.shap_values(df_processed)

# Show the SHAP decision plot for the first prediction
shap.decision_plot(
    explainer.expected_value,
    shap_values[0],  # First row
    df_processed.iloc[0],  # Feature values for first row
    feature_names=list(df_processed.columns)  # <-- Convert to list
)


shap.waterfall_plot(shap.Explanation(values=shap_values[0], 
                                     base_values=explainer.expected_value, 
                                     data=df_processed.iloc[0]))




    
