#Load required libraries
import pandas as pd
import numpy as np
import pyodbc
from sklearn.preprocessing import LabelEncoder
from collections import Counter
#from xgboost import XGBClassifier
from joblib import load
from sklearn.preprocessing import LabelEncoder
import win32com.client
import inspect
import sys
from sqlalchemy import create_engine
import urllib
import pickle
import pyarrow as pa
import pyarrow.parquet as pq

from config import DATA_DIR

site_name = 'Royal London'

#df = base_df.copy()

file_for_processing = f'{DATA_DIR}/OP_Training_Data_{site_name}.parquet'

df = pd.read_parquet(file_for_processing)

df['dna_flag'] = df['Attended or Did Not Attend Code'].isin([7, 3]).astype(int)



system_fields = ['OPA_ID', 
                'Person ID',
                'CDS_OPA_ID',
                'Encounter_Id', 
                'MRN',
                'Attendance Id', 
                'Episode Id',
                'Fin Number', 
                'Visit Id', 
                'CDS Record Type', 
                'UBRN',
                'Patient Pathway Id',
                'SUS Is Valid', 
                'Record Update Date',
                'Patient Pathway Id',
                'Latest_IP_Enc_id',
                'Admission_Encounter_Id']

demographics =  ['Age on Appointment', 
                    'Gender', 
                    'Ethnicity', 
                    'Language_Spoken',
                    'Religion', 
                    'Safeguarding Alert', 
                    'In Care Home', 
                    'Is Homeless', 
                    'Local Authority Code', 
                    'Resident CCG Code', 
                    'Date of Death - Traced', 
                    'Date of Death – Discovery',
                    'Mobile Telephone',
                    #'Mobile Telephone – Discovery',
                    #'Marital Status',
                    #'Update Date – Discovery' 
                    'NOK Relation',
                    #'NOK PostCode', 
                    #'NOK Mobile Telephone', 
                    'IMD Decile', 
                    'Latest_Measured_Weight_This_Spell', 
                    'Latest_Measured_Height_This_Spell',
                    'Latest_Discharge_Pathway',
                    'Latest_Discharge_Delay_Days', 
                    'Avg_Delay']

oupatient_base =    ['Activity_Date', 
                        'Appointment_Date', 
                        'Reporting_Site', 
                        'Physical_Site', 
                        'Physical_Site_not_Reporting_Site', 
                        'Specialty', 
                        'Activity Date', 
                        'Site for Reporting', 
                        'Site Physical', 
                        'Site Responsible', 
                        'Site Original', 
                        'Division', 
                        'Sub-Division 1', 
                        'Spec', 
                        'Administrative Category', 
                        'Appointment Type', 
                        'Appointment Location Text', 
                        'Appointment Location', 
                        'First Attendance', 
                        'Attendance Mode', 
                        'Communication Method', 
                        'Slot Type', 
                        'Slot Template', 
                        'Slot Template Calculated', 
                        'Slot Start DateTime', 
                        'Slot Duration Mins', 
                        'Slot Status', 
                        'Resource', 
                        'Resource Type', 
                        'Attended or Did Not Attend Code', 
                        'Attended or Did Not Attend', 
                        'Attendance Outcome', 
                        'Consultant Code', 'Consultant', 
                        'Lead Clinician Type', 
                        'Main Specialty', 
                        'Treatment Function', 
                        'Local Sub Specialty Code', 
                        'Local Sub Specialty', 
                        'Booking Date', 
                        'Booking Staff', 
                        'Days from Booking to Appointment', 
                        'Weeks from Booking to Appointment', 
                        'Last DNA Cancel DateTime', 'Resident CCG', 'GP Code', 
                        'GP Practice Code', 'Responsible CCG', 'Overseas Visitor Status Code', 'Referral Received Datetime', 
                        'Referral Source', 'Referral Priority Code', 'Referral Priority',
                        'UBRN', 
                        'Referral Service Type Request', 'Days Wait from Referral', 'Referring Consultant Code', 
                        'Provider Org Code', 'Provider Org', 'RTT Status Code', 'RTT Status', 'RTT Status Group', 
                        'Patient Pathway Org Code', 'Commissioner Org', 'Commissioner Serial No', 
                        'NHS Service Agreement No', 'Created By', 'Last Updated By', 'SUS Is Valid', 'Record Update Date' ]

outpatient_scores = ['Ambulance_Score', 'Patient_Canx_Score', 
                        'Hosp_Canx_Score', 'DNA_Score', 'Attend_Score', 'Attend_Last_Five_Years', 'DNA_Last_Five_Years',
                        'Hosp_Canx_Last_Five_Years', 'Patient_Canx_Last_Five_Years', 'Total_Appointments_Last_Five_Years']


last_ae = ['Arrival Mode CDS', 
            'Time To Initial Assessment (Mins)',
            'Time To Treatment (Mins)', 
            'Time In Department (Mins)', 
            'Last Location', 
            'Presenting Complaint',
            'Chief Complaint', 
            'Mental Health Status', 
            'Alcohol Drug Involvement 1']


service_factors = ['Number_of_Red_Blood_Cell_Counts', 
                       'Deceased Date', 
                       'AE_Attended_All_Types_12mths', 
                       'AE_Decisions_to_Admit_12mths', 
                       'AE_Total_Time_12Mths',
                       'Avg_AE_Time_12Mths', 
                       'Std_AE_Time_12Mths', 
                       'Total_Admissions', 
                       'Total_Bed_Days_12mths', 
                       'Avg_LoS_Last_12mths', 
                       'StDev_LoS_12mths',
                       'Problem_List']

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

last_admission = [#'Latest_Discharge_Date', 
                      'Days_Between_Discharge_and_Appointment', 
                      'Latest_Discharge_Destination',
                     
                     #  'Latest_Discharge_CDS_APC_ID', 
                      'Admin_Type', 
                      'Ward', 
                      'Last_IP_HRG', 
                      'Last_IP_Proc', 
                      'Avg_Charlston_Score_Last_24_Months', 
                      'Patient_Died', 
                      'IP_Diag_1', 
                      'IP_Spec', 
                      'IP_LoS', 
                      'Max_NEWS_Last_24_Months', 
                      'Highest_Rockwood_Last_24_Months']

bloods = ['First_C_reactive_protein',
                'First_Haemoglobin_Result', 'First_Lactate_Result', 'First_White_Blood_Count',
                'First_Alanine_Aminotransferase', 'First_Troponin_Result', 'First_Urea_Result', 
                'First_Creatinine_Result', 'First_Estimated_GFR', 'Latest_Folate_Result', 
                'Latest_Vitamin_D_Result', 'Latest_T4_Result', 'First_POCT_02_Result', 
                'First_POCT_C02_Result',
                'Latest_Blood_Culture_Result', 'Date_of_Latest_Blood_Culture', 
                'Latest_Urea_Culture_Result', 'Date_of_Latest_Urea_Culture',]

drugs = ['Oral_Antibiotics',# 'Oral_Antibiotics_Order_DateTm', 
                'IV_Antibiotics',
                #'IV_Antibiotics_Order_DateTm', 
                'Oral_Analgesicis', 
                #'Oral_Analgesicis_Order_DateTm',
                'IV_Analgesicis', 
                #'IV_Analgesicis_Order_DateTm', 
                'Diuretics', 
                #'Diuretics_Order_DateTm',
                'apixaban', 'aspirin', 'atorvastatin', 
                'clopidogrel', 'dabigatran', 'rivaroxaban', 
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


# df['drug_flag'] = (df[drugs].ne(0) & df[drugs].notna()).any(axis=1).astype(int)

# #df['img_flag'] = df[imaging].notna().any(axis=1).astype(int)

# df['last_admission_flag'] = df[last_admission].apply(lambda x: (x != 0) & x.notna(), 
#                                     axis=1).any(axis=1).astype(int)

# df['last_ae_flag'] = df[last_ae].apply(lambda x: (x != 0) & x.notna(), 
#                                     axis=1).any(axis=1).astype(int)

# df['service_factors_flag'] = df[service_factors].apply(lambda x: (x != 0) & x.notna(), 
#                                     axis=1).any(axis=1).astype(int)

# df['service_usage_flag'] = df[service_usage].apply(lambda x: (x != 0) & x.notna(), 
#                                     axis=1).any(axis=1).astype(int)


# df['bloods_flag'] = df[bloods].apply(lambda x: (x != 0) & x.notna(), 
#                                     axis=1).any(axis=1).astype(int)
df['drug_flag'] = (df[drugs].ne(0) & df[drugs].notna()).any(axis=1).astype(int)
df['img_flag'] = df[imaging].notna().any(axis=1).astype(int)
df['last_admission_flag'] = (df[last_admission].ne(0) & df[last_admission].notna()).any(axis=1).astype(int)
df['last_ae_flag'] = (df[last_ae].ne(0) & df[last_ae].notna()).any(axis=1).astype(int)
df['service_factors_flag'] = (df[service_factors].ne(0) & df[service_factors].notna()).any(axis=1).astype(int)
df['service_usage_flag'] = (df[service_usage].ne(0) & df[service_usage].notna()).any(axis=1).astype(int)
df['bloods_flag'] = ((df[bloods] != 0) & df[bloods].notna()).any(axis=1).astype(int)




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
        'Responsible CCG',
        'Arrival Mode CDS',
        'NOK Relation',
        'Appointment Type',
        'Appointment Location',
        'Division',
        'Sub-Division 1',
        'Slot Template Calculated',
        'Last Updated By',
        'Resource',
        'GP Code',
        'Referral Service Type Request',
        #'Consultant',
        'Commissioner Org',
        'GP Practice Code',
        'Patient Pathway Org Code',
        'Consultant Code',
    # 'Responsible CCG',
    # 'Slot Type',
        'Slot Status',
        'Booking Staff'
    ]

one_hot_encode = [
        'Gender',
        'Ethnicity',
        'Site Responsible',
        #'Language_Spoken',
        #'Religion',
        #'Reporting_Site',
        'Physical_Site',
        'Specialty',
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
        #'Resource',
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
        #'Oral_Antibiotics_Order_DateTm',
        #'IV_Antibiotics_Order_DateTm',
        #'Diuretics_Order_DateTm',
        #'IV_Analgesicis_Order_DateTm',
        'Mobile Telephone'
        #'Slot_Time' 
    ]


    # Convert flags for fields and reduce cardinality

    # In[30]:


df['UBRN_flag'] = df['UBRN'].notnull().astype(int)
#df['NOK_Mob_flag'] = df['NOK Mobile Telephone'].notnull().astype(int)
#df['NOK_Address_flag'] = df['NOK PostCode'].notnull().astype(int)
df['Pathway_flag'] = df['Patient Pathway Id'].notnull().astype(int)
df['Has_Slot_Template_flag'] = df['Slot Template'].notnull().astype(int)
df['Slot Start DateTime'] = pd.to_datetime(df['Slot Start DateTime'], errors='coerce')
df['Slot_Time'] = df['Slot Start DateTime'].dt.time
df['Activity_Date'] = pd.to_datetime(df['Activity_Date'], errors='coerce')
df['Day_of_Week'] = df['Activity_Date'].dt.day_name() 
df['Month'] = df['Activity_Date'].dt.month_name()
df['Has_Mobile_Number'] = df['Mobile Telephone'].notnull().astype(int)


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

del one_hot

# Fill nulls with a placeholder string and standardize
for col in label_encode:
    if col in df.columns:
        df[col] = df[col].fillna('missing').astype(str).str.strip().str.lower()


    # Create the Ordinal Encoder and fit it to the training data
# from sklearn.preprocessing import OrdinalEncoder

# encoder = OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)
# df[label_encode] = encoder.fit_transform(df[label_encode])
   
#     # Save the encoder to a fileimport pickle

# with open('Data/data_encoder_newham.pkl', 'wb') as f:
#         pickle.dump(encoder, f)

import pickle
encoderFile = f"{DATA_DIR}/ordinal_encoder_all_sites.pkl"
with open(encoderFile, 'rb') as f:
    loaded_encoder = pickle.load(f)

df[label_encode] = loaded_encoder.transform(df[label_encode].astype(str))



df['Problem_List_Flag'] = df['Problem_List'].notnull().astype(int)

p_df = df['Problem_List']

problem_series = p_df.dropna().str.split(', ').explode()

problem_counts = Counter(problem_series)

    # Step 3: Select the top 50 most common problems
top_50_problems = [problem for problem, count in problem_counts.most_common(50)]

    # Step 4: One-hot encode these top 50 problems
    # Build all Problem_* columns in one pass and concat once, rather than assigning
    # each column individually (avoids fragmenting the DataFrame - see pandas
    # PerformanceWarning - and is much faster for 50 columns).
problem_sets = p_df.apply(lambda x: set(x.split(', ')) if pd.notna(x) else set())
problem_cols = pd.DataFrame(
    {
        f'Problem_{problem}': problem_sets.apply(lambda s, problem=problem: int(problem in s))
        for problem in top_50_problems
    },
    index=df.index,
)
# Drop any same-named columns first so concat can't create duplicate column
# labels (pd.concat does not overwrite like df[col] = ... would).
df = df.drop(columns=problem_cols.columns, errors='ignore')
df = pd.concat([df, problem_cols], axis=1)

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

high_cardinality = [
    'OPA_ID',
    'Attendance Id',
    'Visit Id',
    'Encounter_Id',
    'Booking Date',
    #'Attend_Score',
    'Fin Number',
    'Patient Pathway Id',
    'Episode Id',
    'MRN',
    'Person ID',
    #'Hosp_Canx_Score',
    #'Problem_List',
    'Latest_IP_Enc_id',
    #'Latest_Discharge_CDS_APC_ID',
    #'UBRN',
    'Latest_Discharge_Date',
    #'DNA_Score',
    #'Patient_Canx_Score',
    #'NOK Mobile Telephone',
    'IV_Analgesicis_Order_DateTm',
    'IV_Antibiotics_Order_DateTm',
    'Referral Received Datetime',
    #'Std_AE_Time_12Mths',
    'Slot Start DateTime',
    'Diuretics_Order_DateTm',
    #'Ambulance_Score',
    #'NOK PostCode',
    'Record Update Date',
    'Mobile Telephone',
    'Usual_Post_Code',
    'Mobile Telephone – Discovery',
    'Update Date – Discovery'

]

high_nulls = [
    'Date of Death – Discovery',
    'Mental Health Status',
    'Latest_Vitamin_D_Result',
    'Alcohol Drug Involvement 1',
    'Date_of_Latest_Blood_Culture',
    'Date_of_Latest_Urea_Culture',
    'Latest_Blood_Culture_Result',
    'Latest_Urea_Culture_Result',
    'Admission_Encounter_Id',
    'Deceased Date',
    'Date of Death - Traced',
    'First_POCT_02_Result',
    'First_POCT_C02_Result',
    'First_Lactate_Result',
    'Last DNA Cancel DateTime',
    'Latest_Discharge_Delay_Days',
    'Oral_Analgesicis_Order_DateTm',
    'Latest_Blood_Culture_Result',
    'Oral_Analgesicis',
    'IV_Analgesicis_Order_DateTm'
    'First_Troponin_Result',
    'Avg_Delay',
    'Highest_Rockwood_Last_24_Months',
    'Local Sub Specialty Code',
    'Local Sub Specialty',
    'Time To Initial Assessment (Mins)',
    'Attendance Outcome',
    'Counter_Flag',
    'Marital Status'
]




label_fields = [
    '>>>> DEMOGRAPHICS >>>>>',
    '>>>> DEMOGRAPHICS >>>>>',
    '____ DEMOGRAPHICS _____',
    '____ OUTPATIENT DETAILS ______',
    '________ Outpatient Scores ____________',
    '________ IP DATA ________',
    '>>>> OUTPATIENT DETAILS >>>>>',
    '>>>> Last Admission - Service Factors >>>>>',
    '>>>> OUTPATIENT DETAILS >>>>>',
    '>>>> OUTPATIENT DETAILS >>>>>>',
    '>>>> SERVICE USAGE >>>>>',
    '>>>>>> BLOOD RESULTS >>>>>',
    '>>>>>> Social Care >>>>>',
    '>>>>>>>> Cultures >>>>>>',
    '>>>>>>>> DRUG CHART >>>>>>',
    '>>>>>>>> IP DATA >>>>>>>>',
    '>>>>>>>> Outpatient Scores >>>>>>>>>>>',
    '>>>>>>>>>> Imaging >>>>>>>>>',
    '>>>>>>>> Cultures >>>>>>>',
    '>>>>>> Social Care >>>>>>',
    '>>>>>>>> Outpatient Scores >>>>>>>>>>>>',
    '____ Last Admission - Service Factors _____',
    '____ SERVICE USAGE _____',
    '______ BLOOD RESULTS _____',
    '________ DRUG CHART ______',
    '__________ Imaging _________',
    '________ Cultures _______',
    '______ Social Care ______'
]

high_correlation = [
    'Activity_Date,'
    'Activity Date',
    'Appointment_Date'
    'Site Responsible',
    'Site Original',
    'Created By',
    'Reporting_Site',
    'Physical_Site',
    'Physical_Site_not_Reporting_Site',
    'Site for Reporting',
    'Site Physical',
    'Provider Org Code',
    'MAIN SPECIALTY',
    'Provider Org',
    'Spec',
    'Treatment Function',
    'Appointment Location Text',
    'Slot Template',
    'Slot Start DateTime',
    'Attended or Did Not Attend Code',
    'Treatment Function',
    'Resident CCG',
    'Referral Priority Code',
    'service_factors_flag',
    'Avg_Delay',
    'Provider Org Code',
    'RTT Status Code',
    'RTT Status Group',
    'Commissioner Serial No',
    'Attend_Last_Five_Years',
    'Attended or Did Not Attend Code',
    'Weeks from Booking to Appointment',
    'Hosp_Canx_Last_Five_Years',
    'Patient_Canx_Last_Five_Years',
    'Total_Appointments_Last_Five_Years',
    'DNA_Last_Five_Years',
    'Time In Department (Mins)',
    'AE_Attended_All_Types_12mths',
    'AE_Total_Time_12Mths',
    'Total_Bed_Days_12mths',
    'Latest_Discharge_Delay_Days',
    'last_admission_flag',
    'Usual_Post_Code',
    'Resident CCG Code'

    ]

df.drop(columns=['Activity Date',
                 'Activity_Date',
                 'Appointment_Date',
                 'Attended or Did Not Attend',
                 'Consultant',
                 'Main Specialty',
                 'Slot Type'],
                 inplace=True,
                 errors='ignore')

imaging = ['CT Chest/Abdomen/Pelvis + Contrast', 'CT Chest/Abdomen/Pelvis', 'CT Neck/Chest/Abdomen/Pelvis', 
'CT Neck/Chest/Abdomen/Pelvis + Contrast', 'CT Chest/Abdomen + Contrast', 'CT Chest and abdomen', 
'CT Abdomen and pelvis', 'CT Abdomen and pelvis with contrast', 'CT Neck/Chest/Abdomen',
'CT Neck/Chest/Abdomen + Contrast', 'CT Angiogram aorta', 'CT Chest', 'CT Chest with contrast', 
'CT Chest low dose', 'CT Chest high resolution', 'US Cardiac Echo Transthoracic',
'US Cardiac Echo Complex Congenital', 'US Cardiac Echo Stress', 'CT Angiogram pulmonary', 
'CT Angiogram lower limb Both', 'CT Abdomen', 'CT Pelvis', 'CT Abdomen with contrast', 
'CT Guided Biopsy Abdomen', 'CT Guided Drainage Abdomen', 'US Cardiac Echo Transoesophageal',
'CT Guided Biopsy Pelvis', 'CT Pelvis with contrast']

columns_to_drop = imaging
   

    #Manually drop columns that are not needed for the model

   
df.drop(columns=system_fields, inplace=True,errors='ignore')
df.drop(columns=high_correlation, inplace=True,errors='ignore')
#df.drop(columns=columns_to_drop, errors='ignore')
df.drop(columns=label_fields,inplace=True, errors='ignore')
df.drop(columns=high_cardinality, inplace=True,errors='ignore')
df.drop(columns=high_nulls, inplace=True,errors='ignore')
df.drop(columns=imaging, inplace=True,errors='ignore')#
df.drop(columns=encode_differently, inplace=True, errors='ignore')
# Drop columns that are outcomes or not known at the time of prediction
df.drop(columns=['Attended of Did Not Attend',
                 'Unnamed: 0',
                 'Attended or Did Not Attend'], 
                 inplace=True, 
                 errors='ignore')
#Further reduction to reduce memory usage
df.drop(columns=['Site Responsible',
                 'Division',
                 'Sub-Division 1',
                 'Communication Method',
                 'Slot Template Calculated',
                 'Resource',
                 'Booking Staff',
                 'GP Code',
                 'Responsible CCG',
                 'Referral Service Type Request',
                 'Commissioner Org',
                 'NHS Service Agreement No'],
                 inplace=True,
                 errors='ignore')



#df.drop(columns=['CDS_OPA_ID'] inplace=True, errors='ignore')

   

    # Engineer the features 

    # In[32]:


#df = base_df.copy()
#df_test = df[['Safeguarding Alert']]

correct_types = pd.read_csv(f'{DATA_DIR}/Corrected_Column_Types.csv', header=None)

numeric_cols = correct_types[correct_types[1].isin(['int64', 'int32'])][0].tolist()
boolean_cols = correct_types[correct_types[1] == 'bool'][0].tolist()
date_cols = correct_types[correct_types[1] == 'date'][0].tolist()
float_cols = correct_types[correct_types[1].isin(['float64', 'float32'])][0].tolist()

for col in boolean_cols:
    if col in df.columns:
            try: 
                df[col] = df[col].replace({'Y': 1, 'N': 0})
                print(f'Column converted to 1 and 0 {col}')
            except Exception as e:
                print(f'Error converting column {col}: {e}')
    else :
            print(f'Column {col} not found in DataFrame.')


    # Convert columns to appropriate data types
for col in df.columns: # type: ignore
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
    elif df[col].nunique() == 2 and (col not in numeric_cols + boolean_cols + date_cols + float_cols):
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0).astype(bool)
        print(f"Column {col} converted to boolean.")   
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
    else:
        print(f"Column {col} not found in the specified types.")




table = pa.Table.from_pandas(df)

# Write the PyArrow Table to a Parquet file
pq.write_table(table, f'{DATA_DIR}/OP_Training_Data__Processed_{site_name}.parquet')

    # Set the column that is the target variable
target = 'dna_flag'

# Store colunn headers into csv file
column_headers = df.columns.tolist()

column_headers = pd.DataFrame(column_headers)
column_headers.to_csv(f'{DATA_DIR}/Input_Headers.csv', index=False, header=False)

print(f"Data processing complete. Processed data saved to '{DATA_DIR}/OP_Training_Data__Processed_{site_name}.parquet'.")
# %%
