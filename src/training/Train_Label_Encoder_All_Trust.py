import pandas as pd
from sklearn.preprocessing import OrdinalEncoder
import pickle

from config import DATA_DIR

# List of files
files = [
    f'{DATA_DIR}/OP_Training_Data_Royal London.parquet',
    f'{DATA_DIR}/OP_Training_Data_St Barts.parquet',
    f'{DATA_DIR}/OP_Training_Data_Newham.parquet',
    f'{DATA_DIR}/OP_Training_Data_Whipps Cross.parquet'
]

# Your label_encode list
label_encode = [
    'Referring Consultant Code',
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
    'Commissioner Org',
    'GP Practice Code',
    'Patient Pathway Org Code',
    'Consultant Code',
    'Slot Status',
    'Booking Staff'
]

# Collect unique values for each column across all files
unique_values = {col: set() for col in label_encode}

for file in files:
    df = pd.read_parquet(file)
    df['Activity_Date'] = pd.to_datetime(df['Activity_Date'], errors='coerce')
    df['Day_of_Week'] = df['Activity_Date'].dt.day_name()
    df['Month'] = df['Activity_Date'].dt.month_name()
    df['Slot_Time'] = df['Slot Start DateTime'].dt.time

    for col in label_encode:
        if col in df.columns:
            # Standardize and add unique values
            vals = df[col].fillna('missing').astype(str).str.strip().str.lower().unique()
            unique_values[col].update(vals)

# Build a DataFrame with all unique values per column
df_unique = pd.DataFrame({col: pd.Series(list(vals)) for col, vals in unique_values.items()})


# Train the OrdinalEncoder
encoder = OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)
encoder.fit(df_unique[label_encode])

# Save the encoder to a pickle file
with open(f'{DATA_DIR}/ordinal_encoder_all_sites.pkl', 'wb') as f:
    pickle.dump(encoder, f)

