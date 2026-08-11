"""Single source of truth for the feature-engineering column lists shared by
Clean_Train_Data.py (training), Outpatient_Forecast.py (the scheduled forecast
pipeline), View_Forecast_Decisions_For_Patient.py (single-patient diagnostic
utility), and src/analysis/shap_utils.py.

These lists used to be copy-pasted independently into each of the first three
files above, which let them silently drift out of sync (see the
`train_forecast_feature_drift` note in project memory, and the encode_differently
/ demographics / last_admission / drugs / system diffs found 2026-08-11 when this
module was extracted). Import from here instead of redefining any of these lists
locally - if a list needs to change, change it once, here.

Content is taken from Clean_Train_Data.py as the canonical version throughout
(training defines what the deployed model actually saw), with inactive/commented
entries dropped rather than carried forward as dead weight. Plain data only - no
imports beyond the stdlib, no side effects, safe to import from anywhere.
"""

# Columns pd.read_sql pulls in purely as row/system identifiers - never features.
# Actively dropped in Clean_Train_Data.py; defined but not (currently) used for an
# explicit drop in Outpatient_Forecast.py or View_Forecast_Decisions_For_Patient.py
# (those rely on the later required_columns reindex to strip anything the trained
# model doesn't recognise).
system_fields = [
    "OPA_ID",
    "Person ID",
    "CDS_OPA_ID",
    "Encounter_Id",
    "MRN",
    "Attendance Id",
    "Episode Id",
    "Fin Number",
    "Visit Id",
    "CDS Record Type",
    "UBRN",
    "Patient Pathway Id",
    "SUS Is Valid",
    "Record Update Date",
    "Latest_IP_Enc_id",
    "Admission_Encounter_Id",
]

# Not currently read downstream anywhere (dead in all 3 consumer scripts, kept for
# reference / possible future use rather than deleted outright).
demographics = [
    "Age on Appointment",
    "Gender",
    "Ethnicity",
    "Language_Spoken",
    "Religion",
    "Safeguarding Alert",
    "In Care Home",
    "Is Homeless",
    "Local Authority Code",
    "Resident CCG Code",
    "Date of Death - Traced",
    "Date of Death – Discovery",
    "Mobile Telephone",
    "NOK Relation",
    "IMD Decile",
    "Latest_Measured_Weight_This_Spell",
    "Latest_Measured_Height_This_Spell",
    "Latest_Discharge_Pathway",
    "Latest_Discharge_Delay_Days",
    "Avg_Delay",
]

# Not currently read downstream anywhere in src/ (dead code; its only real use was
# in an archived Old_Scripts/ notebook). Kept for reference.
oupatient_base = [
    "Activity_Date",
    "Appointment_Date",
    "Reporting_Site",
    "Physical_Site",
    "Physical_Site_not_Reporting_Site",
    "Specialty",
    "Activity Date",
    "Site for Reporting",
    "Site Physical",
    "Site Responsible",
    "Site Original",
    "Division",
    "Sub-Division 1",
    "Spec",
    "Administrative Category",
    "Appointment Type",
    "Appointment Location Text",
    "Appointment Location",
    "First Attendance",
    "Attendance Mode",
    "Communication Method",
    "Slot Type",
    "Slot Template",
    "Slot Template Calculated",
    "Slot Start DateTime",
    "Slot Duration Mins",
    "Slot Status",
    "Resource",
    "Resource Type",
    "Attended or Did Not Attend Code",
    "Attended or Did Not Attend",
    "Attendance Outcome",
    "Consultant Code",
    "Consultant",
    "Lead Clinician Type",
    "Main Specialty",
    "Treatment Function",
    "Local Sub Specialty Code",
    "Local Sub Specialty",
    "Booking Date",
    "Booking Staff",
    "Days from Booking to Appointment",
    "Weeks from Booking to Appointment",
    "Last DNA Cancel DateTime",
    "Resident CCG",
    "GP Code",
    "GP Practice Code",
    "Responsible CCG",
    "Overseas Visitor Status Code",
    "Referral Received Datetime",
    "Referral Source",
    "Referral Priority Code",
    "Referral Priority",
    "UBRN",
    "Referral Service Type Request",
    "Days Wait from Referral",
    "Referring Consultant Code",
    "Provider Org Code",
    "Provider Org",
    "RTT Status Code",
    "RTT Status",
    "RTT Status Group",
    "Patient Pathway Org Code",
    "Commissioner Org",
    "Commissioner Serial No",
    "NHS Service Agreement No",
    "Created By",
    "Last Updated By",
    "SUS Is Valid",
    "Record Update Date",
]

# Engineered risk-score columns, passed through as numeric features.
outpatient_scores = [
    "Ambulance_Score",
    "Patient_Canx_Score",
    "Hosp_Canx_Score",
    "DNA_Score",
    "Attend_Score",
    "Attend_Last_Five_Years",
    "DNA_Last_Five_Years",
    "Hosp_Canx_Last_Five_Years",
    "Patient_Canx_Last_Five_Years",
    "Total_Appointments_Last_Five_Years",
]

# Feeds the last_ae_flag computation.
last_ae = [
    "Arrival Mode CDS",
    "Time To Initial Assessment (Mins)",
    "Time To Treatment (Mins)",
    "Time In Department (Mins)",
    "Last Location",
    "Presenting Complaint",
    "Chief Complaint",
    "Mental Health Status",
    "Alcohol Drug Involvement 1",
]

# Feeds the service_factors_flag computation.
service_factors = [
    "Number_of_Red_Blood_Cell_Counts",
    "Deceased Date",
    "AE_Attended_All_Types_12mths",
    "AE_Decisions_to_Admit_12mths",
    "AE_Total_Time_12Mths",
    "Avg_AE_Time_12Mths",
    "Std_AE_Time_12Mths",
    "Total_Admissions",
    "Total_Bed_Days_12mths",
    "Avg_LoS_Last_12mths",
    "StDev_LoS_12mths",
    "Problem_List",
]

# Feeds the service_usage_flag computation.
service_usage = [
    "AE_Attended_All_Types_12mths",
    "AE_Decisions_to_Admit_12mths",
    "AE_Total_Time_12Mths",
    "Avg_AE_Time_12Mths",
    "Std_AE_Time_12Mths",
    "Total_Admissions",
    "Total_Bed_Days_12mths",
    "Avg_LoS_Last_12mths",
    "StDev_LoS_12mths",
    "Problem_List",
]

# Feeds the last_admission_flag computation. 'Latest_Discharge_Date' and
# 'Latest_Discharge_CDS_APC_ID' are deliberately excluded (inactive in the
# canonical/training definition).
last_admission = [
    "Days_Between_Discharge_and_Appointment",
    "Latest_Discharge_Destination",
    "Admin_Type",
    "Ward",
    "Last_IP_HRG",
    "Last_IP_Proc",
    "Avg_Charlston_Score_Last_24_Months",
    "Patient_Died",
    "IP_Diag_1",
    "IP_Spec",
    "IP_LoS",
    "Max_NEWS_Last_24_Months",
    "Highest_Rockwood_Last_24_Months",
]

# Feeds the bloods_flag computation.
bloods = [
    "First_C_reactive_protein",
    "First_Haemoglobin_Result",
    "First_Lactate_Result",
    "First_White_Blood_Count",
    "First_Alanine_Aminotransferase",
    "First_Troponin_Result",
    "First_Urea_Result",
    "First_Creatinine_Result",
    "First_Estimated_GFR",
    "Latest_Folate_Result",
    "Latest_Vitamin_D_Result",
    "Latest_T4_Result",
    "First_POCT_02_Result",
    "First_POCT_C02_Result",
    "Latest_Blood_Culture_Result",
    "Date_of_Latest_Blood_Culture",
    "Latest_Urea_Culture_Result",
    "Date_of_Latest_Urea_Culture",
]

# Feeds the drug_flag computation. The *_Order_DateTm timestamp columns are
# deliberately excluded (inactive in the canonical/training definition) - see
# the train_forecast_feature_drift memory note, this was the original fix.
drugs = [
    "Oral_Antibiotics",
    "IV_Antibiotics",
    "Oral_Analgesicis",
    "IV_Analgesicis",
    "Diuretics",
    "apixaban",
    "aspirin",
    "atorvastatin",
    "clopidogrel",
    "dabigatran",
    "rivaroxaban",
    "ticagrelor",
]

# Feeds the img_flag computation.
imaging = [
    "CT Chest/Abdomen/Pelvis + Contrast",
    "CT Chest/Abdomen/Pelvis",
    "CT Neck/Chest/Abdomen/Pelvis",
    "CT Neck/Chest/Abdomen/Pelvis + Contrast",
    "CT Chest/Abdomen + Contrast",
    "CT Chest and abdomen",
    "CT Abdomen and pelvis",
    "CT Abdomen and pelvis with contrast",
    "CT Neck/Chest/Abdomen",
    "CT Neck/Chest/Abdomen + Contrast",
    "CT Angiogram aorta",
    "CT Chest",
    "CT Chest with contrast",
    "CT Chest low dose",
    "CT Chest high resolution",
    "US Cardiac Echo Transthoracic",
    "US Cardiac Echo Complex Congenital",
    "US Cardiac Echo Stress",
    "CT Angiogram pulmonary",
    "CT Angiogram lower limb Both",
    "CT Abdomen",
    "CT Pelvis",
    "CT Abdomen with contrast",
    "CT Guided Biopsy Abdomen",
    "CT Guided Drainage Abdomen",
    "US Cardiac Echo Transoesophageal",
    "CT Guided Biopsy Pelvis",
    "CT Pelvis with contrast",
]

# Ordinal-encoded via the shared pickled sklearn.preprocessing.OrdinalEncoder at
# Data/ordinal_encoder_all_sites.pkl. Order matters here: it matches
# encoder.feature_names_in_ exactly (confirmed by loading the pickle directly),
# which is what lets a code -> category decode map be built reliably.
label_encode = [
    "Referring Consultant Code",
    "Last Location",
    "Presenting Complaint",
    "Chief Complaint",
    "Latest_Discharge_Destination",
    "Admin_Type",
    "Ward",
    "Last_IP_HRG",
    "Last_IP_Proc",
    "Language_Spoken",
    "Religion",
    "IP_Diag_1",
    "IP_Spec",
    "Latest_Discharge_Pathway",
    "Day_of_Week",
    "Month",
    "Overseas Visitor Status Code",
    "Slot_Time",
    "Local Authority Code",
    "Resident CCG Code",
    "Responsible CCG",
    "Arrival Mode CDS",
    "NOK Relation",
    "Appointment Type",
    "Appointment Location",
    "Division",
    "Sub-Division 1",
    "Slot Template Calculated",
    "Last Updated By",
    "Resource",
    "GP Code",
    "Referral Service Type Request",
    "Commissioner Org",
    "GP Practice Code",
    "Patient Pathway Org Code",
    "Consultant Code",
    "Slot Status",
    "Booking Staff",
]

# pd.get_dummies'd - each entry becomes several "{field}_{category}" columns.
one_hot_encode = [
    "Gender",
    "Ethnicity",
    "Site Responsible",
    "Physical_Site",
    "Specialty",
    "Administrative Category",
    "First Attendance",
    "Communication Method",
    "Resource Type",
    "Referral Source",
    "Referral Priority",
    "CDS Record Type",
    "Attendance Mode",
    "RTT Status",
    "Lead Clinician Type",
]

# Dropped outright in Clean_Train_Data.py (special handling / not encoded as a
# normal feature). Outpatient_Forecast.py currently defines this list but never
# acts on it - those columns fall through to the later required_columns reindex
# instead, which strips anything the trained model doesn't recognise.
encode_differently = [
    "Activity_Date",
    "Appointment_Date",
    "Activity Date",
    "Site Physical",
    "Slot Template Calculated",
    "Main Specialty",
    "GP Code",
    "Referral Received Datetime",
    "Provider Org",
    "Last Updated By",
    "Problem_List",
    "Latest_Discharge_Date",
    "Mobile Telephone",
]
