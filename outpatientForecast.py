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
from sklearn.preprocessing import LabelEncoder
import win32com.client
import inspect
import sys
sys.path.insert(1, '//Lnasv5/cafe$/P&I/Central BIU New/Team Admin and Misc/Automation/HardsD/pythonProjects/Utilities/Snippets/')
import startEndLogDateTime as log

# In[ ]:

def main():
    # Database connection details
    server = 'BH2VMDWRL1,5002'  # Replace with your server name
    database = 'BH_INFORMATION'  # Replace with your database name

    # Establish connection using Trusted Connection
    connection_string = f"DRIVER={{SQL Server}};SERVER={server};DATABASE={database};Trusted_Connection=yes"
    conn = pyodbc.connect(connection_string)

    # SQL query to extract data
    query = """
    SELECT opf.*,
        pmi.[Mobile Telephone] as Mobile_Number,
        pmi.[Mobile Telephone – Discovery] as GP_Record_Mobile_Number
    FROM [BH_INFORMATION].[dbo].[Trust_Outpatient_Future_Dataset] opf
        Left Join [BH_REPORTING].[main].[PMI] pmi on pmi.MRN = opf.MRN
    WHERE [Activity Date] >= GETDATE()-3
        and [Attended or Did Not Attend] <> 'Cancelled'
    """

    # Execute the query and load data into a DataFrame
    df = pd.read_sql(query, conn)

    # Close the connection
    conn.close()


    # In[24]:


    base_df = df.copy()


    # In[ ]:


    # Optionally, save the data to a CSV file
    #df.to_csv('Data/Future_Appointments.csv', index=False)


    # In[25]:


    base_data = base_df[[
                        'Reporting_Site',
                        'MRN', 
                        'Activity_Date', 
                        'Specialty', 
                        'Fin Number', 
                        'Appointment Type', 
                        'Appointment Location Text', 
                        'Mobile_Number',
                        'GP_Record_Mobile_Number',
                        'Resource', 
                        'Attended or Did Not Attend']]


    # Pre processing steps

    # Create flags for if the patient has data in a particular group

    # In[26]:


    system = ['OPA_ID', 'Person ID', 'Encounter_Id', 
            'MRN','Attendance Id', 'Episode Id','Fin Number', 
            'Visit Id', 'CDS Record Type', 'UBRN','Patient Pathway Id',
            'SUS Is Valid', 
            'Record Update Date',
            'Patient Pathway Id',
            'Latest_IP_Enc_id',
            'Admission_Encounter_Id']

    demographics =  ['Age on Appointment', 
                    'Gender', 'Ethnicity', 'Language_Spoken',
    'Religion', 'Safeguarding Alert', 'In Care Home', 'Is Homeless', 'Local Authority Code', 
    'Resident CCG Code', 'Date of Death - Traced', 'Date of Death – Discovery', 'NOK Relation',
        'NOK PostCode', 'NOK Mobile Telephone', 'IMD Decile', 'Latest_Measured_Weight_This_Spell', 
        'Latest_Measured_Height_This_Spell','Latest_Discharge_Pathway',
    'Latest_Discharge_Delay_Days', 'Avg_Delay']

    oupatient_base = ['Activity_Date', 'Appointment_Date', 'Reporting_Site', 
    'Physical_Site', 'Physical_Site_not_Reporting_Site', 'Specialty', 
    'Activity Date', 'Site for Reporting', 
    'Site Physical', 'Site Responsible', 'Site Original', 'Division', 'Sub-Division 1', 
    'Spec', 'Administrative Category', 'Appointment Type', 'Appointment Location Text', 
    'Appointment Location', 'First Attendance', 'Attendance Mode', 'Communication Method', 
    'Slot Type', 'Slot Template', 'Slot Template Calculated', 'Slot Start DateTime', 
    'Slot Duration Mins', 'Slot Status', 'Resource', 'Resource Type', 'Attended or Did Not Attend Code', 
    'Attended or Did Not Attend', 'Attendance Outcome', 'Consultant Code', 'Consultant', 
    'Lead Clinician Type', 'Main Specialty', 'Treatment Function', 'Local Sub Specialty Code', 
    'Local Sub Specialty', 'Booking Date', 'Booking Staff', 'Days from Booking to Appointment', 
    'Weeks from Booking to Appointment', 'Last DNA Cancel DateTime', 'Resident CCG', 'GP Code', 
    'GP Practice Code', 'Responsible CCG', 'Overseas Visitor Status Code', 'Referral Received Datetime', 
    'Referral Source', 'Referral Priority Code', 'Referral Priority', 'UBRN', 
    'Referral Service Type Request', 'Days Wait from Referral', 'Referring Consultant Code', 
    'Provider Org Code', 'Provider Org', 'RTT Status Code', 'RTT Status', 'RTT Status Group', 
    'Patient Pathway Org Code', 'Commissioner Org', 'Commissioner Serial No', 
    'NHS Service Agreement No', 'Created By', 'Last Updated By', 'SUS Is Valid', 'Record Update Date' ]

    outpatient_scores = ['Ambulance_Score', 'Patient_Canx_Score', 
    'Hosp_Canx_Score', 'DNA_Score', 'Attend_Score', 'Attend_Last_Five_Years', 'DNA_Last_Five_Years',
    'Hosp_Canx_Last_Five_Years', 'Patient_Canx_Last_Five_Years', 'Total_Appointments_Last_Five_Years']


    last_ae = ['Arrival Mode CDS', 'Time To Initial Assessment (Mins)',
    'Time To Treatment (Mins)', 'Time In Department (Mins)', 'Last Location', 'Presenting Complaint',
    'Chief Complaint', 'Mental Health Status', 'Alcohol Drug Involvement 1']


    service_factors = ['Number_of_Red_Blood_Cell_Counts', 'Deceased Date', 
    'AE_Attended_All_Types_12mths', 'AE_Decisions_to_Admit_12mths', 'AE_Total_Time_12Mths',
    'Avg_AE_Time_12Mths', 'Std_AE_Time_12Mths', 'Total_Admissions', 'Total_Bed_Days_12mths', 
    'Avg_LoS_Last_12mths', 'StDev_LoS_12mths','Problem_List']

    service_usage = ['AE_Attended_All_Types_12mths',
                    'AE_Decisions_to_Admit_12mths',
                    'AE_Total_Time_12Mths',
                    'Avg_AE_Time_12Mths',
                    'Std_AE_Time_12Mths',
                    'Total_Admissions',
                    'Total_Bed_Days_12mths',
                    'Avg_LoS_Last_12mths',
                    'StDev_LoS_12mths',
                    'Problem_List']

    last_admission = ['Latest_Discharge_Date', 
    'Days_Between_Discharge_and_Appointment', 'Latest_Discharge_Destination',
    'Latest_Discharge_CDS_APC_ID', 'Admin_Type', 'Ward', 'Last_IP_HRG', 'Last_IP_Proc', 
    'Avg_Charlston_Score_Last_24_Months', 'Patient_Died', 'IP_Diag_1', 'IP_Spec', 'IP_LoS', 
    'Max_NEWS_Last_24_Months', 'Highest_Rockwood_Last_24_Months']

    bloods = ['First_C_reactive_protein',
    'First_Haemoglobin_Result', 'First_Lactate_Result', 'First_White_Blood_Count',
    'First_Alanine_Aminotransferase', 'First_Troponin_Result', 'First_Urea_Result', 
    'First_Creatinine_Result', 'First_Estimated_GFR', 'Latest_Folate_Result', 
    'Latest_Vitamin_D_Result', 'Latest_T4_Result', 'First_POCT_02_Result', 
    'First_POCT_C02_Result',
    'Latest_Blood_Culture_Result', 'Date_of_Latest_Blood_Culture', 
    'Latest_Urea_Culture_Result', 'Date_of_Latest_Urea_Culture',]

    drugs = ['Oral_Antibiotics', 'Oral_Antibiotics_Order_DateTm', 'IV_Antibiotics',
    'IV_Antibiotics_Order_DateTm', 'Oral_Analgesicis', 'Oral_Analgesicis_Order_DateTm',
    'IV_Analgesicis', 'IV_Analgesicis_Order_DateTm', 'Diuretics', 'Diuretics_Order_DateTm',
    'apixaban', 'aspirin', 'atorvastatin', 'clopidogrel', 'dabigatran', 'rivaroxaban', 
    'ticagrelor']

    imaging = ['CT Chest/Abdomen/Pelvis + Contrast', 'CT Chest/Abdomen/Pelvis', 'CT Neck/Chest/Abdomen/Pelvis', 
    'CT Neck/Chest/Abdomen/Pelvis + Contrast', 'CT Chest/Abdomen + Contrast', 'CT Chest and abdomen', 
    'CT Abdomen and pelvis', 'CT Abdomen and pelvis with contrast', 'CT Neck/Chest/Abdomen',
    'CT Neck/Chest/Abdomen + Contrast', 'CT Angiogram aorta', 'CT Chest', 'CT Chest with contrast', 
    'CT Chest low dose', 'CT Chest high resolution', 'US Cardiac Echo Transthoracic',
    'US Cardiac Echo Complex Congenital', 'US Cardiac Echo Stress', 'CT Angiogram pulmonary', 
    'CT Angiogram lower limb Both', 'CT Abdomen', 'CT Pelvis', 'CT Abdomen with contrast', 
    'CT Guided Biopsy Abdomen', 'CT Guided Drainage Abdomen', 'US Cardiac Echo Transoesophageal',
    'CT Guided Biopsy Pelvis', 'CT Pelvis with contrast']


    # In[27]:


    df['drug_flag'] = (df[drugs].ne(0) & df[drugs].notna()).any(axis=1).astype(int)

    df['img_flag'] = df[imaging].notna().any(axis=1).astype(int)

    df['last_admission_flag'] = df[last_admission].apply(lambda x: (x != 0) & x.notna(), 
                                    axis=1).any(axis=1).astype(int)

    df['last_ae_flag'] = df[last_ae].apply(lambda x: (x != 0) & x.notna(), 
                                    axis=1).any(axis=1).astype(int)

    df['service_factors_flag'] = df[service_factors].apply(lambda x: (x != 0) & x.notna(), 
                                    axis=1).any(axis=1).astype(int)

    df['service_usage_flag'] = df[service_usage].apply(lambda x: (x != 0) & x.notna(), 
                                    axis=1).any(axis=1).astype(int)


    df['bloods_flag'] = df[bloods].apply(lambda x: (x != 0) & x.notna(), 
                                    axis=1).any(axis=1).astype(int)

    df.rename(columns={'Booking Staff': 'Booking_Staff'}, inplace=True)


    # Define how the feature will be engineered

    # In[29]:


    label_encode = [
        'Referring Consultant Code',
        # 'NHS Service Agreement No',
        #'Created By',
        'Last Location',
        'Presenting Complaint',
        'Chief Complaint',
        'Latest_Discharge_Destination',
        'Admin_Type',
        'Ward',
        'Last_IP_HRG',
        'Last_IP_Proc',
        'Language_Spoken',
        'Religion',
        'IP_Diag_1',
        'IP_Spec',
        'Latest_Discharge_Pathway',
        'Day_of_Week',
        'Month',
        'Overseas Visitor Status Code',
        'Slot_Time',
        'Local Authority Code',
        'Resident CCG Code',
        'Arrival Mode CDS',
        'NOK Relation',
        'Appointment Type',
        'Appointment Location',
        #'Consultant',
    # 'Commissioner Org',
        'GP Practice Code',
        'Patient Pathway Org Code',
        'Consultant Code',
    # 'Responsible CCG',
    # 'Slot Type',
        'Slot Status'
    ]

    one_hot_encode = [
        'Gender',
        'Ethnicity',
        #'Language_Spoken',
        #'Religion',
        #'Reporting_Site',
        #'Physical_Site',
        'Specialty',
        'Booking_Staff',
        #'Division',
        #'Sub-Division 1',
        'Administrative Category',
        'First Attendance',
        'Communication Method',
        'Resource Type',
        #'Booking Staff',
        'Referral Source',
        'Referral Priority',
        #'Referral Service Type Request',
        #'RTT Status Group',
        'CDS Record Type',
        'Attendance Mode',
        'RTT Status',
        'Lead Clinician Type',
        #'Site for Reporting'
    ]


    encode_differently = [
        'Activity_Date',
        'Appointment_Date',
        'Activity Date',
        'Site Physical',
        'Slot Template Calculated',
        'Resource',
        'Main Specialty',
        'GP Code',
        'Referral Received Datetime',
        'Provider Org',
        'Last Updated By',
        'Problem_List',
        'Latest_Discharge_Date',
        #'First_C_reactive_protein',
        #'First_Haemoglobin_Result',
        #'First_White_Blood_Count',
        #'First_Urea_Result',
        #'First_Creatinine_Result',
        #'First_Estimated_GFR',
        'Oral_Antibiotics_Order_DateTm',
        'IV_Antibiotics_Order_DateTm',
        'Diuretics_Order_DateTm',
        'IV_Analgesicis_Order_DateTm'
        #'Slot_Time' 
    ]


    # Convert flags for fields and reduce cardinality

    # In[30]:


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


    # One Hot Encoding

    # In[ ]:


    #print(df.columns)

    one_hot_encode = [col for col in one_hot_encode if col in df.columns]

    #print("One hot encoding columns: ", one_hot_encode)


    # In[32]:


    one_hot = pd.get_dummies(df[one_hot_encode])

    df = df.drop(one_hot_encode, axis=1)

    # Combine the one-hot encoded columns with the original DataFrame
    df = df.join(one_hot)

    # print(df.shape)

    # df.head()


    # Label Encoding using previously trained transformer

    # In[19]:


    # # Load the saved LabelEncoder from the file using joblib
    # filename = 'label_encoder.pkl'
    # loaded_le= load(filename)

    # print("Loaded LabelEncoder:", loaded_le)
    # print(f"Labels to be encoded: ", label_encode)


    # In[20]:


    # # Loop through each column in the label_encode list and apply LabelEncoder
    # for col in label_encode:
    #     if col in df.columns:  # Ensure the column exists in the DataFrame
    #         df[col] = loaded_le.fit_transform(df[col].astype(str))  # Convert to string to handle non-numeric data
    #         print(f"Encoded {col} with LabelEncoder.")


    # In[21]:


    # import pickle

    # filename = 'label_encoder.pkl'

    # with open('label_encoder.pkl', 'rb') as f:
    #     loaded_encoders = pickle.load(f)  # Load the dictionary of LabelEncoders
    #     print(f"LabelEncoders loaded from {filename}")


    # In[22]:


    # for col in label_encode:
    #     if col in df.columns:  # Ensure the column exists in the DataFrame
    #         label_encoder = loaded_encoders[col]
    #         try:
    #             df[col] = label_encoder.transform(df[col].astype(str))  # Convert to string to handle non-numeric data
    #             print(f"Encoded {col} with LabelEncoder.") 
    #         except ValueError as e:
    #             print(f"Error encoding {col}: {e}")
    #             # Handle the error as needed, e.g., skip the column or log the issue
    #             # df[col] = np.nan  # Optionally set to NaN or some default value   


    # Load Ordinal Encoder

    # In[34]:


    import pickle
    encoderFile = "//Lnasv5/cafe$/01 Whipps Cross BI/4 Projects/Outpatient DNAs/Data/encoder.pkl"
    with open(encoderFile, 'rb') as f:
        loaded_encoder = pickle.load(f)


    # Apply Ordinal Encoder to Live Data

    # In[24]:


    df[label_encode] = loaded_encoder.transform(df[label_encode].astype(str))


    # Extract required fields for forecast

    # In[25]:


    # Load training data headers from required_features_all_features.csv
    csvFile = "//Lnasv5/cafe$/01 Whipps Cross BI/4 Projects/Outpatient DNAs/Data/xgboost_all_features_required.csv"
    required_features_df = pd.read_csv(csvFile)

    #convert to list
    required_columns = required_features_df['Required_Features'].tolist()

    print(f"Required columns for the XGBoost model:")
    print(required_columns)


    # In[26]:


    p_df = df['Problem_List']


    # Problem list handling

    # In[27]:


    df['Problem_List_Flag'] = df['Problem_List'].notnull().astype(int)

    p_df = df['Problem_List']

    problem_series = p_df.dropna().str.split(', ').explode()

    required_problems = required_features_df[required_features_df['Required_Features'].str.contains('Problem_')]['Required_Features']
    required_problems = required_problems.str.replace('Problem_', '').tolist()

    # print(required_problems)

    #for problem in top_50_problems:
    #    df[f'Problem_{problem}'] = p_df.apply(lambda x: int(problem in x.split(', ')) \
    #                                           if pd.notna(x) else 0)

    # Step 4: One-hot encode these top 50 problems
    for problem in required_problems:
        df[f'Problem_{problem}'] = p_df.apply(lambda x: int(problem in x.split(', ')) \
                                            if pd.notna(x) else 0)

    #drop the problem list column

    df.drop(columns=['Problem_List'], inplace=True, errors='ignore')



    # Handle special characters in the feature names

    # In[28]:


    # find columns that contain '[' ']' or '<'

    special_characters = df.columns[df.columns.str.contains(r'[\[\]<>]')].tolist()

    # print(f'Special characters columns: {special_characters}')

    #replace special characters with '_'
    df.columns = df.columns.str.replace(r'[\[\]<>]', '_', regex=True)

    special_characters = df.columns[df.columns.str.contains(r'[\[\]<>]')].tolist()

    # print(f'Special characters columns: {special_characters}')


    # In[29]:


    # Check if all required columns are present in the DataFrame
    missing_columns = [col for col in required_columns if col not in df.columns]
    extra_columns = [col for col in df.columns if col not in required_columns]

    # Print the results
    # if not missing_columns and not extra_columns:
    #     print("All headers in the table match the values in the list.")
    # else:
    #     if missing_columns:
    #         print("Missing columns in the DataFrame:", missing_columns)
    #     if extra_columns:
    #         print("Extra columns in the DataFrame:", extra_columns)


    # In[30]:


    # print(f"Number of Missing columns: {len(missing_columns)}")
    # print(f"Number of Extra columns: {len(extra_columns)}")


    # Drop Columns not needed including those not in the required input for the model

    # In[31]:


    df.drop(columns=extra_columns, inplace=True, errors='ignore')


    # Engineer the features 

    # In[32]:


    correct_types = pd.read_csv('//Lnasv5/cafe$/01 Whipps Cross BI/4 Projects/Outpatient DNAs/Data/Corrected_Column_Types.csv', header=None)

    numeric_cols = correct_types[correct_types[1].isin(['int64', 'int32'])][0].tolist()
    boolean_cols = correct_types[correct_types[1] == 'bool'][0].tolist()
    date_cols = correct_types[correct_types[1] == 'date'][0].tolist()
    float_cols = correct_types[correct_types[1].isin(['float64', 'float32'])][0].tolist()

    for col in boolean_cols:
        if col in df.columns:
            try: 
                df[col] = df[col].replace({'Y': 1, 'Y': 0})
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
                print(f"Column {col} converted to numeric.")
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
                print(f"Error in float. Now stripping text from {col}: {e}")
                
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
        elif 'Booking_Staff' in col:
                df[col] = df[col].astype(bool)
                print(f"Column {col} converted to boolean.")
        
        elif df[col].nunique() == 2:
            df[col] = df[col].astype(bool)
            print(f"Column {col} converted to boolean.")
                
        else:
            print(f"Column {col} not found in the specified types.")

    # print(df.dtypes)


    # In[33]:


    # print(df.shape)

    # df.to_csv('op_forecast_data.csv')


    # In[34]:


    #df_processed = pd.read_csv('op_forecast_data.csv')

    df_processed = df.copy()

    # df_processed.shape


    # In[35]:


    # model = XGBClassifier(enable_categorical=True, 
    #                       use_label_encoder=False, 
    #                       eval_metric='logloss', 
    #                       tree_method='hist', 
                        #   n_jobs=-1)
    jsonFile = "//Lnasv5/cafe$/01 Whipps Cross BI/4 Projects/Outpatient DNAs/Data/xgboost_all_features.json"
    model = XGBClassifier(enable_categorical=True)
    model.load_model(jsonFile)

    # Verify the model is loaded
    #vprint("Model loaded successfully!")


    # In[36]:


    for col in required_columns:
        if col not in df_processed.columns:
            df_processed[col] = 0  # Add the missing column with default value 0

    # Verify the updated DataFrame
    print("Updated df_processed shape after adding colums:", df_processed.shape)



    # In[37]:


    df_processed = df_processed[df_processed.columns.intersection(required_columns)]

    print("Updated df_processed shape after deleting colums:", df_processed.shape)


    # In[38]:


    # Check if all required columns are present in the DataFrame
    missing_columns = [col for col in required_columns if col not in df_processed.columns]
    extra_columns = [col for col in df_processed.columns if col not in required_columns]

    # Print the results
    if not missing_columns and not extra_columns:
        print("All headers in the table match the values in the list.")
    else:
        if missing_columns:
            print("Missing columns in the DataFrame:", missing_columns)
        if extra_columns:
            print("Extra columns in the DataFrame:", extra_columns)


    # Double check all features are present in the data

    # In[39]:


    feature_importance = model.get_booster().feature_names


    # In[40]:


    # Get feature names from the model
    model_features = model.get_booster().feature_names

    # Get column names from the DataFrame
    df_columns = df_processed.columns.tolist()

    # Find missing and extra columns
    missing_columns = [col for col in model_features if col not in df_columns]
    extra_columns = [col for col in df_columns if col not in model_features]

    print("Missing columns:", missing_columns)
    print("Extra columns:", extra_columns)


    # In[41]:


    df_processed = df_processed[model_features]  # Keep only the columns required by the model


    # In[42]:


    # Predict using the model
    dna_forecast = model.predict(df_processed)


    # In[43]:


    def prediction_certainty(model, X):
        probabilities = model.predict_proba(X)
        certainty = np.max(probabilities, axis=1) - np.partition(probabilities, -2, axis=1)[:, -2]
        return certainty


    # In[44]:


    y_pred_prob = model.predict_proba(df_processed)[:, 1]


    # In[45]:


    forecast_df = pd.DataFrame(dna_forecast, columns=['DNA_Forecast'])
    forecast_prob_df = pd.DataFrame(y_pred_prob, columns=['DNA_Prob_Forecast'])


    # In[46]:


    df_with_forecast = df.copy()
    df_with_forecast = pd.concat([df_with_forecast, forecast_df, forecast_prob_df], axis=1)

    #df_with_forecast.to_csv('future_op_bookings_with_forecast.csv', index=False)


    # Base Data with Forecast Added

    # In[47]:


    base_data_with_forecast = pd.concat([base_data, 
                        forecast_df['DNA_Forecast'], 
                        forecast_prob_df['DNA_Prob_Forecast']], 
                        axis=1)



    base_data_with_forecast.to_csv('//Lnasv5/cafe$/01 Whipps Cross BI/4 Projects/Outpatient DNAs/Data/future_op_bookings_with_forecast.csv',index=False)


    # Store forecast into data warehouse
    # 

    # In[ ]:


    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    server = 'BH2VMDWRL1,5002'
    database = 'BH_INFORMATION'
    table_name = 'Trust_Future_OP_Forecast'


    # Construct the SQLAlchemy connection string
    connection_string = f"mssql+pyodbc://@{server}/{database}?driver=ODBC+Driver+17+for+SQL+Server&Trusted_Connection=yes"

    # Create the SQLAlchemy engine
    engine = create_engine(connection_string)

    #Store the DataFrame into the SQL table
    try:
        with engine.begin() as connection:
            base_data_with_forecast.to_sql(
                    table_name, 
                    connection, 
                    if_exists='replace', 
                    index=False, 
                    chunksize=10000)
        print(f"DataFrame successfully stored in the table '{table_name}' in batches of 5000 rows.")
        # emailSuccess()
    except Exception as e:
        print(f"An error occurred: {e}")
        engine.dispose()
        emailFailure()
    finally:
        # Dispose of the engine
        engine.dispose()


def emailSuccess():
    localFunction = inspect.stack()[0][3]
    callerFunction = inspect.stack()[1][3]
    endFunction = log.startText(localFunction, callerFunction)
    outlook = win32com.client.Dispatch('outlook.application')
    mail = outlook.CreateItem(0)
    mail.SentOnBehalfOfName = 'bartshealth.business.intelligenceunit@nhs.net'
    now = log.getTimeStampUK()
    nowData = log.getTimeStampSQL()
    # mail.To = """
    #     HARDS, David (BARTS HEALTH NHS TRUST) <david.hards@nhs.net>
    # """
    mail.To = """
        ANDREWS, Peter (BARTS HEALTH NHS TRUST) <peter.andrews@nhs.net>
    """
    mail.Cc = """
        BUSINESS.INTELLIGENCEUNIT (BARTS HEALTH NHS TRUST) <bartshealth.business.intelligenceunit@nhs.net>
    """
    mail.Subject = f"""Outpatient DNA Forecast: Complete. {now}""" 
    
    mail.Body =f"""Outpatient DNA Forecast was successful.
Completed at {nowData}.
This is an automatically generated email.
        """
    mail.Send()
    del mail
    del outlook
    log.endText(endFunction)


def emailFailure():
    localFunction = inspect.stack()[0][3]
    callerFunction = inspect.stack()[1][3]
    endFunction = log.startText(localFunction, callerFunction)
    outlook = win32com.client.Dispatch('outlook.application')
    mail = outlook.CreateItem(0)
    mail.SentOnBehalfOfName = 'bartshealth.business.intelligenceunit@nhs.net'
    now = log.getTimeStampUK()
    nowData = log.getTimeStampSQL()
    # mail.To = """
    #     HARDS, David (BARTS HEALTH NHS TRUST) <david.hards@nhs.net>
    # """
    mail.To = """
        bartshealth.WXBIU@nhs.net
    """
    mail.Cc = """
        BUSINESS.INTELLIGENCEUNIT (BARTS HEALTH NHS TRUST) <bartshealth.business.intelligenceunit@nhs.net>
    """
    mail.Subject = f"""Outpatient DNA Forecast: Failure. {now}""" 
    
    mail.Body =f"""Outpatient DNA Forecast failed.
Failed at {nowData}.
This is an automatically generated email.
        """
    mail.Send()
    del mail
    del outlook
    log.endText(endFunction)

    # In[ ]:

if __name__ == "__main__":
    main()

