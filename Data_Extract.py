
#Load required libraries
import pandas as pd
# import numpy as np
import pyodbc
# from sklearn.preprocessing import LabelEncoder
# from collections import Counter
# from xgboost import XGBClassifier
# from joblib import load
# from sklearn.preprocessing import LabelEncoder
# import win32com.client
# import inspect
# import sys
from sqlalchemy import create_engine
import urllib
import pickle
import pyarrow as pa
import pyarrow.parquet as pq


server = '***REMOVED-SQL-SERVER***'
database = 'BH_INFORMATION'
params = urllib.parse.quote_plus(
        f"DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={server};DATABASE={database};Trusted_Connection=yes"
    )
engine = create_engine(f"mssql+pyodbc:///?odbc_connect={params}")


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
    pq.write_table(table, f'***REMOVED-PATH***/OP_Training_Data_{safe_site}.parquet')

engine.dispose()


# query = """
#     SELECT 
#       [Age on Appointment]
#       ,[Gender]
#       ,[Ethnicity]
#       ,[Language_Spoken]
#       ,[Religion]
#       ,[Safeguarding Alert]
#       ,[In Care Home]
#       ,[Is Homeless]
#       ,[Local Authority Code]
#       ,[Resident CCG Code]
#       ,[Date of Death - Traced]
#       ,[Date of Death – Discovery]
#       ,[NOK Relation]
#       ,[NOK Mobile Telephone]
#       ,[IMD Decile]
#       ,[Latest_Measured_Weight_This_Spell]
#       ,[Latest_Measured_Height_This_Spell]
#       ,[Activity_Date]
#       ,[Appointment_Date]
#       ,[Reporting_Site]
#       ,[Physical_Site]
#       ,[Physical_Site_not_Reporting_Site]
#       ,[Specialty]
#       ,[Activity Date]
#       ,[Site for Reporting]
#       ,[Division]
#       ,[Sub-Division 1]
#       ,[Spec]
#       ,[Administrative Category]
#       ,[Appointment Type]
#       ,[Appointment Location Text]
#       ,[First Attendance]
#       ,[Attendance Mode]
#       ,[Communication Method]
#       ,[Slot Type]
#       ,[Slot Template]
#       ,[Slot Template Calculated]
#       ,[Slot Start DateTime]
#       ,[Slot Duration Mins]
#       ,[Slot Status]
#       ,[Resource]
#       ,[Resource Type]
#       ,[Attended or Did Not Attend Code]
#       ,[Attended or Did Not Attend]
#       ,[Attendance Outcome]
#       ,[Consultant Code]
#       ,[Consultant]
#       ,[Lead Clinician Type]
#       ,[Booking Staff]
#       ,[Days from Booking to Appointment]
#       ,[Last DNA Cancel DateTime]
#       ,[Resident CCG]
#       ,[GP Code]
#       ,[GP Practice Code]
#       ,[Responsible CCG]
#       ,[Overseas Visitor Status Code]
#       ,[Referral Received Datetime]
#       ,[Referral Source]
#       ,[Referral Priority]
#       ,[Referral Service Type Request]
#       ,[Days Wait from Referral]
#       ,[Referring Consultant Code]
#       ,[RTT Status]
#       ,[RTT Status Group]
#       ,[Patient Pathway Org Code]
#       ,[Commissioner Org]
#       ,[Commissioner Serial No]
#       ,[Ambulance_Score]
#       ,[Patient_Canx_Score]
#       ,[Hosp_Canx_Score]
#       ,[DNA_Score]
#       ,[Attend_Score]
#       ,[Attend_Last_Five_Years]
#       ,[DNA_Last_Five_Years]
#       ,[Hosp_Canx_Last_Five_Years]
#       ,[Patient_Canx_Last_Five_Years]
#       ,[Total_Appointments_Last_Five_Years]
#       ,[Arrival Mode CDS]
#       ,[Time To Initial Assessment (Mins)]
#       ,[Time To Treatment (Mins)]
#       ,[Time In Department (Mins)]
#       ,[Last Location]
#       ,[Presenting Complaint]
#       ,[Chief Complaint]
#       ,[Mental Health Status]
#       ,[Alcohol Drug Involvement 1]
#       ,[Number_of_Red_Blood_Cell_Counts]
#       ,[Deceased Date]
#       ,[AE_Attended_All_Types_12mths]
#       ,[AE_Decisions_to_Admit_12mths]
#       ,[AE_Total_Time_12Mths]
#       ,[Avg_AE_Time_12Mths]
#       ,[Std_AE_Time_12Mths]
#       ,[Total_Admissions]
#       ,[Total_Bed_Days_12mths]
#       ,[Avg_LoS_Last_12mths]
#       ,[StDev_LoS_12mths]
#       ,[Problem_List]
#       ,[Days_Between_Discharge_and_Appointment]
#       ,[Latest_Discharge_Destination]
#       ,[Admin_Type]
#       ,[Ward]
#       ,[Last_IP_HRG]
#       ,[Last_IP_Proc]
#       ,[Avg_Charlston_Score_Last_24_Months]
#       ,[Patient_Died]
#       ,[IP_Diag_1]
#       ,[IP_Spec]
#       ,[IP_LoS]
#       ,[Max_NEWS_Last_24_Months]
#       ,[Highest_Rockwood_Last_24_Months]
#       ,[First_C_reactive_protein]
#       ,[First_Haemoglobin_Result]
#       ,[First_Lactate_Result]
#       ,[First_White_Blood_Count]
#       ,[First_Alanine_Aminotransferase]
#       ,[First_Troponin_Result]
#       ,[First_Urea_Result]
#       ,[First_Creatinine_Result]
#       ,[First_Estimated_GFR]
#       ,[Latest_Folate_Result]
#       ,[Latest_Vitamin_D_Result]
#       ,[Latest_T4_Result]
#       ,[First_POCT_02_Result]
#       ,[First_POCT_C02_Result]
#       ,[Oral_Antibiotics]
#       ,[IV_Antibiotics]
#       ,[Oral_Analgesicis]
#       ,[IV_Analgesicis]
#       ,[Diuretics]
#       ,[apixaban]
#       ,[aspirin]
#       ,[atorvastatin]
#       ,[clopidogrel]
#       ,[dabigatran]
#       ,[rivaroxaban]
#       ,[ticagrelor]
#       ,[Latest_Blood_Culture_Result]
#       ,[Date_of_Latest_Blood_Culture]
#       ,[Latest_Urea_Culture_Result]
#       ,[Date_of_Latest_Urea_Culture]
#       ,[Latest_Discharge_Pathway]
#       ,[Latest_Discharge_Delay_Days]
#       ,[Avg_Delay]
#       ,UBRN
#       ,[Patient Pathway Id]
#       ,[Mobile Telephone]
#       ,[Counter_Flag]
#   FROM [BH_INFORMATION].[dbo].[OP_Training_Dataset] 
#   Where Reporting_Site = 'St Bart'''s'
#     """

# df = pd.read_sql(query, engine)
# engine.dispose()


#         # In[24]:

# table = pa.Table.from_pandas(df)

# pq.write_table(table, '***REMOVED-PATH***/OP_Training_Data_St_Barts.parquet')