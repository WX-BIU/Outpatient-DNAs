import streamlit as st
import pandas as pd
from sqlalchemy import create_engine
import plotly.express as px

st.set_page_config(page_title="Outpatient DNA Forecast", layout="wide")

# NHS styling
st.markdown("""
    <style>
    /* NHS Blue */
    .main {
        background-color: #f0f4f5;
    }
    header[data-testid="stHeader"] {
        background: #005eb8;
    }
    .stApp {
        font-family: 'Arial', 'Helvetica Neue', Helvetica, Arial, sans-serif;
    }
    h1, h2, h3, h4 {
        color: #005eb8;
        font-family: 'Arial', 'Helvetica Neue', Helvetica, Arial, sans-serif;
    }
    .css-1d391kg {  /* Sidebar header */
        background-color: #005eb8 !important;
        color: #fff !important;
    }
    .css-1v0mbdj {  /* Sidebar */
        background-color: #e8edee !important;
    }
    .stButton>button {
        background-color: #007f3b;
        color: white;
        border-radius: 4px;
        border: none;
        font-weight: bold;
    }
    .stButton>button:hover {
        background-color: #005eb8;
        color: white;
    }
    /* Increase sidebar width */
    section[data-testid="stSidebar"] {
        min-width: 350px;
        max-width: 350px;
        width: 350px;
    }
    </style>
""", unsafe_allow_html=True)

# NHS logo (optional)
st.markdown(
    """
    <div style="position: absolute; top: 1.2rem; right: 2rem; z-index: 100;">
        <img src="https://assets.nhs.uk/images/nhs-logo.png" width="120">
    </div>
    """,
    unsafe_allow_html=True
)





# Database connection details
server = '***REMOVED-SQL-SERVER***'
database = 'BH_INFORMATION'
table_name = 'Trust_Future_OP_Forecast'

# Construct the SQLAlchemy connection string
connection_string = f"mssql+pyodbc://@{server}/{database}?driver=ODBC+Driver+17+for+SQL+Server&Trusted_Connection=yes"

# Create the SQLAlchemy engine
engine = create_engine(connection_string)

# Load data from the database
@st.cache_data
def load_data():
    query = f"SELECT * FROM {table_name}"
    with engine.connect() as connection:
        data = pd.read_sql(query, connection)
    return data

def DNA_Risk(prob):
    if prob < 0.5:
        return "Low"
    elif prob < 0.8:
        return "Medium"
    elif prob < 0.9:
        return "High"
    else:
        return "Very High"
    
def High_Risk_DNA(prob):
    if prob > 0.8:
        return 1
    return 0



# Streamlit app
st.title("Outpatient DNA Forecast")
#st.subheader("AI Forecast of the Risk of a Patient Not Attending an Appointment")

# Load data
#st.write("Loading data...")
data = load_data()
#st.write("Data loaded successfully!")

data['Risk'] = data['DNA_Prob_Forecast'].apply(DNA_Risk)
data['High_Risk_DNA'] = data['DNA_Prob_Forecast'].apply(High_Risk_DNA)
data['Confidence Score'] = data['DNA_Prob_Forecast'] * 100


# Filters
st.sidebar.header("Filters")
# Start with the full data
filtered_data = data.copy()

#Allow the user to filter by Site
reporting_site_options = sorted(filtered_data['Reporting_Site'].dropna().unique())
selected_reporting_site = st.sidebar.selectbox("Select Reporting Site", options=["All"] + list(reporting_site_options))

if selected_reporting_site != "All":
    filtered_data = filtered_data[filtered_data['Reporting_Site'] == selected_reporting_site]



# Specialty filter options (always from full data)
specialty_options = sorted(filtered_data['Specialty'].dropna().unique())
selected_specialty = st.sidebar.selectbox("Select Specialty", options=["All"] + list(specialty_options))

if selected_specialty != "All":
    filtered_data = filtered_data[filtered_data['Specialty'] == selected_specialty]

# Appointment Type options (from filtered data)
appointment_type_options = sorted(filtered_data['Appointment Type'].dropna().unique())
selected_appointment_type = st.sidebar.selectbox("Select Appointment Type", options=["All"] + list(appointment_type_options))

if selected_appointment_type != "All":
    filtered_data = filtered_data[filtered_data['Appointment Type'] == selected_appointment_type]

# Appointment Location options (from filtered data)
appointment_location_options = sorted(filtered_data['Appointment Location Text'].dropna().unique())
selected_appointment_location = st.sidebar.selectbox("Select Appointment Location", options=["All"] + list(appointment_location_options))

if selected_appointment_location != "All":
    filtered_data = filtered_data[filtered_data['Appointment Location Text'] == selected_appointment_location]

# DNA Risk options (from filtered data)
risk_options = ["Low", "Medium", "High", "Very High"]
available_risks = [r for r in risk_options if r in filtered_data['Risk'].unique()]
selected_dna_risk = st.sidebar.selectbox("Select DNA Risk", options=["All"] + available_risks)

if selected_dna_risk != "All":
    filtered_data = filtered_data[filtered_data['Risk'] == selected_dna_risk]

# Date filter (from filtered data)
min_date = pd.to_datetime(filtered_data['Activity_Date']).min()
max_date = pd.to_datetime(filtered_data['Activity_Date']).max()
selected_date = st.sidebar.date_input(
    "Select Date",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

if selected_date:
    start_date, end_date = selected_date
    filtered_data = filtered_data[
        (pd.to_datetime(filtered_data['Activity_Date']) >= pd.to_datetime(start_date)) &
        (pd.to_datetime(filtered_data['Activity_Date']) <= pd.to_datetime(end_date))
    ]
# Remap DNA_Forecast values from 1/0 to Yes/No
filtered_data['DNA_Forecast_Text'] = filtered_data['DNA_Forecast'].replace({1: "Yes", 0: "No"})

# Display filtered data
st.write("Filtered Data Count:",
         len(filtered_data), 
         "      |       Expected DNAs:" ,
         sum(filtered_data['DNA_Forecast']),
         "      |       Expected DNA Rate (High Risk) %:" ,
         round(sum(filtered_data['High_Risk_DNA']) / len(filtered_data) * 100, 2),
         )

#Fields to display
fields_to_display = [
    'Activity_Date', 
    'MRN',
    'Mobile_Number',
    'GP_Record_Mobile_Number',
    'Fin Number',
    'Specialty',  
    'Appointment Location Text', 
    'Appointment Type',
    'DNA_Forecast_Text',
    #'DNA_Prob_Forecast',
    'Confidence Score'
]

filtered_data = filtered_data[fields_to_display]

filtered_data_renamed = filtered_data.rename(columns={
    'Activity_Date': 'Appointment Date',
    'MRN': 'MRN',
    'Mobile_Number': 'Mobile Number',
    'GP_Record_Mobile_Number': 'Mobile Number (GP Record)',
    'Fin Number': 'Fin Number',
    'Specialty': 'Specialty',  
    'Appointment Location Text': 'Location', 
    'Appointment Type': 'Appointment Type',
    'DNA_Forecast_Text': 'Expected DNA',
    #'DNA_Prob_Forecast': 'DNA Probability Forecast'
})

# # Display filtered data
# st.dataframe(filtered_data_renamed, 
#              use_container_width=True)


# Display filtered data
st.dataframe(filtered_data_renamed, 
             column_config={
                 'Appointment Date': st.column_config.DateColumn(
                     "Appointment Date",
                     format="DD/MM/YYYY",
                 ),
                 'MRN': st.column_config.TextColumn(),
                 'Mobile Number': st.column_config.TextColumn(),
                 'Mobile Number (GP Record)': st.column_config.TextColumn(),
                 'Fin Number': st.column_config.TextColumn(),
                 'Specialty': st.column_config.TextColumn(),
                 'Location': st.column_config.TextColumn(),
                 'Appointment Type': st.column_config.TextColumn(),
                 'Expected DNA': st.column_config.TextColumn(),
                 'Confidence Score': st.column_config.NumberColumn(
                        "Confidence Score",      
                        format="%.2f%%",
                        help="Confidentce level of DNA forecast"
                 )
             })




# Close the database connection
engine.dispose()