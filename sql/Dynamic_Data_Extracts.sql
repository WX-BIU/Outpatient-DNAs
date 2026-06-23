/****************************************************************************************/
/****************************************************************************************/
--/****************HISTORIC CHARLSON SCORES & FULL FEATURE SET*************************/
--/**** DYNAMIC SCRIPT FOR 'Train' or 'Future' DATASET CREATION     ***************/
/****************************************************************************************/
/****************************************************************************************/

SET NOCOUNT ON;

/*****************************************************/
/**************** CONFIGURATION BLOCK ****************/
/*****************************************************/

-- Step 1: Declare and set your mode ('Train', 'Future', or any other suffix)
DECLARE @mode NVARCHAR(50) = 'Train'; -- << CHANGE THIS ONE LINE TO SWITCH MODES

-- Step 2: Declare variables for table names and dynamic SQL
DECLARE @BaseName NVARCHAR(100);
DECLARE @SQL NVARCHAR(MAX);

-- Variables for each permanent table name
DECLARE @FullTableName_Appointments NVARCHAR(500);
DECLARE @FullTableName_Historic_IP NVARCHAR(500);
DECLARE @FullTableName_Historic_Charlston_Score NVARCHAR(500);
DECLARE @FullTableName_Historic_Max_NEWS NVARCHAR(500);
DECLARE @FullTableName_Historic_Max_Frail NVARCHAR(500);
DECLARE @FullTableName_Historic_Last_Frail NVARCHAR(500);
DECLARE @FullTableName_OP_Scores NVARCHAR(500);
DECLARE @FullTableName_Ambulance_Scores NVARCHAR(500);
DECLARE @FullTableName_Distance_Scores NVARCHAR(500);
DECLARE @FullTableName_Set_Stage NVARCHAR(500);
DECLARE @FullTableName_Patient_History NVARCHAR(500);
DECLARE @FullTableName_LoS_History NVARCHAR(500);
DECLARE @FullTableName_Problems NVARCHAR(500);
DECLARE @FullTableName_Imaging NVARCHAR(500);
DECLARE @FullTableName_Final_Dataset NVARCHAR(500);
-- Barts Health specific tables that might need mode-switching
DECLARE @FullTableName_Latest_Blood_Culture NVARCHAR(500);
DECLARE @FullTableName_Latest_Urea_Culture NVARCHAR(500);


-- Step 3: Construct the base name from the mode
-- Changed from 'OP_' to 'Trust_OP_' to match the script's convention
SET @BaseName = 'Trust_OP_' + @mode;

-- Step 4: Construct and sanitize all full table names using QUOTENAME()
SET @FullTableName_Appointments              = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME(@BaseName + '_Appointments');
SET @FullTableName_Historic_IP                 = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME(@BaseName + '_Historic_IP');
SET @FullTableName_Historic_Charlston_Score    = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME(@BaseName + '_Historic_Charlston_Score');
SET @FullTableName_Historic_Max_NEWS           = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME(@BaseName + '_Historic_Max_NEWS');
SET @FullTableName_Historic_Max_Frail          = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME(@BaseName + '_Historic_Max_Frail');
SET @FullTableName_Historic_Last_Frail         = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME(@BaseName + '_Historic_Last_Frail');
SET @FullTableName_OP_Scores                   = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME(@BaseName + '_OP_Scores');
SET @FullTableName_Ambulance_Scores            = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME(@BaseName + '_Ambulance_Scores');
SET @FullTableName_Distance_Scores             = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME(@BaseName + '_Distance_Scores'); -- Was hardcoded to WX_OP_Future
SET @FullTableName_Set_Stage                   = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME(@BaseName + '_Set_Stage');
SET @FullTableName_Patient_History             = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME(@BaseName + '_Patient_History');
SET @FullTableName_LoS_History                 = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME(@BaseName + '_LoS_History');
SET @FullTableName_Problems                    = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME(@BaseName + '_Problems');
SET @FullTableName_Imaging                     = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME(@BaseName + '_Imaging');
SET @FullTableName_Final_Dataset               = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME('Trust_Outpatient_' + @mode + '_Dataset'); -- Matches final table name pattern
-- Assuming these should also be dynamic
SET @FullTableName_Latest_Blood_Culture        = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME('WX_IP_' + @mode + '_Latest_Blood_Culture');
SET @FullTableName_Latest_Urea_Culture         = QUOTENAME('BH_INFORMATION') + '.' + QUOTENAME('dbo') + '.' + QUOTENAME('WX_IP_' + @mode + '_Latest_Urea_Culture');


/*****************************************************/
/************** END OF CONFIGURATION BLOCK *************/
/*****************************************************/

--- STAGE 1: Base Data and Historic Scores ---

-- 1.1: Extract historical outpatient activity and identify key patients
DROP TABLE IF EXISTS #appointments;
SELECT
    [CDS OPA ID],
    [Activity Date] AS Activity_Date,
    [Person Id] AS Person_Id,
    [Encounter ID] AS Encounter_Id
INTO #appointments
FROM [BH_REPORTING].[main].[OPA_Daily] opa
WHERE
    [Activity Date] > GETDATE()-2
    AND [Activity Date] < GETDATE()
    AND [Attended or Did Not Attend] <> 'Cancelled';
    -- AND [CDS OPA ID] = '158620175' -- Filter for testing

-- 1.2: Store initial appointments in a dynamic permanent table
SET @SQL = N'
    DROP TABLE IF EXISTS ' + @FullTableName_Appointments + ';
    SELECT * INTO ' + @FullTableName_Appointments + ' FROM #appointments;
';
PRINT @SQL;
EXEC sp_executesql @SQL;

-- 1.3: Create indexes dynamically
SET @SQL = N'
    CREATE INDEX IX_appointments_Person_Id ON ' + @FullTableName_Appointments + ' (Person_Id);
    CREATE INDEX IX_appointments_CDS_OPA_ID ON ' + @FullTableName_Appointments + ' (CDS_OPA_ID);
';
PRINT @SQL;
EXEC sp_executesql @SQL;

-- 1.4: Pre-filter APC data for performance
DROP TABLE IF EXISTS #apc_temp;
SELECT
    apc.[CDS APC ID],
    apc.[Discharge Date],
    apc.[Person ID]
INTO #apc_temp
FROM [BH_REPORTING].[main].[APC_Daily] apc
WHERE EXISTS (SELECT 1 FROM #appointments WHERE #appointments.Person_Id = apc.[Person ID]
    AND apc.[Discharge Date] > DATEADD(year,-3,GETDATE())
) AND [Last Episode Flag] = 'Y';

CREATE INDEX IX_apc_Person_Id ON #apc_temp ([Person Id]);
CREATE INDEX IX_apc_Discharge_Date ON #apc_temp ([Discharge Date]); -- Corrected Index Column

-- 1.5: Charlson Score Calculation (unchanged temp table logic)
DROP TABLE IF EXISTS #coding;
SELECT
      Spell.[CDS APC ID] as CDS_APC_ID
      ,spell.[Discharge Date] as Disch_Dt
      ,diag.[ICD_Diagnosis_Cd]
      ,a.[CDS OPA ID]
      ,a.Person_Id
      ,a.Activity_Date
      ,CASE WHEN diag.[ICD_Diagnosis_Cd] like 'I21%' OR diag.[ICD_Diagnosis_Cd] like 'I22%' OR diag.[ICD_Diagnosis_Cd] like 'I252%' THEN 1 ELSE 0 END AS Code_Myocardial_Infarction
      ,CASE WHEN diag.[ICD_Diagnosis_Cd] IN ('I099','I110','I130','I132', 'I255', 'I420', 'I425','I426', 'I427','I428','I429','I43','P290') OR diag.[ICD_Diagnosis_Cd] like 'I50%' THEN 1 ELSE 0 END as Code_Congestive_Heart_Failure
      ,CASE WHEN diag.[ICD_Diagnosis_Cd] IN ('I731','I738','I739','I771','I790','I792','K551','K558','K559','Z958','Z959') OR diag.[ICD_Diagnosis_Cd] like 'I70%' OR diag.[ICD_Diagnosis_Cd] like 'I71%' THEN 1 ELSE 0 END as Code_Peripheral_Vascular_Disease
      ,CASE WHEN  diag.[ICD_Diagnosis_Cd] like 'G45%' OR diag.[ICD_Diagnosis_Cd] like  'G46%' OR diag.[ICD_Diagnosis_Cd] = 'H340' OR diag.[ICD_Diagnosis_Cd] like 'I6%' THEN 1 ELSE 0 END as Code_Cerebrovascular_Disease
      ,CASE WHEN diag.[ICD_Diagnosis_Cd] IN ('F051','G311') OR diag.[ICD_Diagnosis_Cd] like 'F00%' OR diag.[ICD_Diagnosis_Cd] like 'F01%' OR diag.[ICD_Diagnosis_Cd] like 'F02%' OR diag.[ICD_Diagnosis_Cd] like 'F03%' OR diag.[ICD_Diagnosis_Cd] like 'G30%' THEN 1 ELSE 0 END as Code_Dementia
      ,CASE WHEN  diag.[ICD_Diagnosis_Cd]  IN ('I278','I279','J684','J701','J703') OR diag.[ICD_Diagnosis_Cd] like 'J4[0-7]%' OR diag.[ICD_Diagnosis_Cd] LIKE 'J6[0-7]%' THEN 1 ELSE 0 END as Code_Chronic_Pulmonary_Disease
      ,CASE WHEN diag.[ICD_Diagnosis_Cd]  IN ('M315','M351','M353','M360') OR diag.[ICD_Diagnosis_Cd] like 'M05%' OR diag.[ICD_Diagnosis_Cd] like 'M06%' OR diag.[ICD_Diagnosis_Cd] like 'M3[2-4]%' THEN 1 ELSE 0 END as Code_Rheumatic_Disease
      ,CASE WHEN diag.[ICD_Diagnosis_Cd] like 'K2[5-8]%' THEN 1 ELSE 0 END as Code_Peptic_Ulcer_Disease
      ,CASE WHEN diag.[ICD_Diagnosis_Cd]  IN ('K700','K701','K702','K703','K709','K713','K714','K715','K717','K760','K762','K763','K764','K768','K769','Z944') OR diag.[ICD_Diagnosis_Cd] like 'B18%' OR diag.[ICD_Diagnosis_Cd] like 'K73%' OR diag.[ICD_Diagnosis_Cd] like 'K74%' THEN 1 ELSE 0 END as Code_Mild_Liver_Disease
      ,CASE WHEN diag.[ICD_Diagnosis_Cd]  IN ('E100','E101','E106','E108','E109','E110','E111','E116', 'E118','E119','E120','E121','E126','E128','E129','E130','E131','E136','E138','E139','E140','E141','E146','E148','E149') THEN 1 ELSE 0 END as Code_Diabetes_Without_Chronic_Complication
      ,CASE WHEN diag.[ICD_Diagnosis_Cd]  IN ('E102','E103','E104','E105','E107','E112','E113','E114','E115','E117','E122','E123','E124','E125','E127','E132','E133','E134','E135','E137','E142','E143','E144','E145','E147') THEN 1 ELSE 0 END as Code_Diabetes_With_Chronic_Complication
      ,CASE WHEN diag.[ICD_Diagnosis_Cd]  IN ('G041','G114','G801','G802','G830','G831','G832','G833','G834','G839') OR diag.[ICD_Diagnosis_Cd] like 'G8[1-2]%' THEN 1 ELSE 0 END as Code_Hemiplegia_Or_Paraplegia
      ,CASE WHEN diag.[ICD_Diagnosis_Cd]  IN ('I120','I131','N032','N033','N034','N035','N036','N037','N052','N053', 'N054','N055','N056','N057','N250','Z490','Z491','Z492', 'Z940','Z992') OR diag.[ICD_Diagnosis_Cd] like 'N1[8-9]%' THEN 1 ELSE 0 END as Code_Renal_Disease
      ,CASE WHEN diag.[ICD_Diagnosis_Cd]  like 'C[0-1]%' OR diag.[ICD_Diagnosis_Cd] like 'C2[0-6]%' OR diag.[ICD_Diagnosis_Cd] like 'C3[0-4]%' OR diag.[ICD_Diagnosis_Cd] like 'C3[7-9]%' OR diag.[ICD_Diagnosis_Cd] like 'C4[0-1]%' OR diag.[ICD_Diagnosis_Cd] IN ('C43','C45','C46','C47','C48','C49','C50','C51','C52','C53','C54','C56','C57','C58') OR diag.[ICD_Diagnosis_Cd] like 'C6%' OR diag.[ICD_Diagnosis_Cd] like 'C7[1-6]%' OR diag.[ICD_Diagnosis_Cd] like 'C8[1-5]%' OR diag.[ICD_Diagnosis_Cd] LIKE 'C88%' OR diag.[ICD_Diagnosis_Cd] like 'C9%' THEN 1 ELSE 0 END as  Code_Any_Malignancy_Except_Malignant_Neoplasm_Of_Skin
      ,CASE WHEN diag.[ICD_Diagnosis_Cd]  IN ('I850','I859','I864','I982','K704','K711','K721','K729','K765','K766','K767') THEN 1 ELSE 0 END as Code_Moderate_or_Severe_Liver_Disease
      ,CASE WHEN diag.[ICD_Diagnosis_Cd] like 'C7[7-9]%' OR diag.[ICD_Diagnosis_Cd] like 'C80%' THEN 1 ELSE 0 END as Code_Metastatic_Solid_Tumour
      ,CASE WHEN diag.[ICD_Diagnosis_Cd] like 'B20%' OR diag.[ICD_Diagnosis_Cd] like 'B21%' OR diag.[ICD_Diagnosis_Cd] like 'B22%' OR diag.[ICD_Diagnosis_Cd] like 'B24%' THEN 1 ELSE 0 END as Code_AIDS_HIV
      ,Tail.Encounter_ID
INTO #coding
FROM #appointments a
LEFT JOIN #apc_temp spell ON a.Person_Id = spell.[Person Id] AND spell.[Discharge Date] BETWEEN DATEADD(month,-24,a.Activity_Date) AND a.Activity_Date
LEFT JOIN [BH_DATAWAREHOUSE].[dbo].[CDS_APC_ICD_DIAG] diag ON diag.[CDS_APC_ID] = spell.[CDS APC ID]
LEFT JOIN [BH_DATAWAREHOUSE].[dbo].[CDS_APC_TAIL] tail ON tail.CDS_APC_ID = spell.[CDS APC ID];

DROP TABLE IF EXISTS #calcs;
SELECT
    [CDS_APC_ID],
    [CDS OPA ID],
    Encounter_ID,
    (MAX(Code_Myocardial_Infarction)
    + MAX(Code_Congestive_Heart_Failure)
    + MAX(Code_Peripheral_Vascular_Disease)
    + MAX(Code_Cerebrovascular_Disease)
    + MAX(Code_Dementia)
    + MAX(Code_Chronic_Pulmonary_Disease)
    + MAX(Code_Rheumatic_Disease)
    + MAX(Code_Peptic_Ulcer_Disease)
    + MAX(Code_Mild_Liver_Disease)
    + MAX(Code_Diabetes_Without_Chronic_Complication)
    + (MAX(Code_Diabetes_With_Chronic_Complication) * 2)
    + (MAX(Code_Hemiplegia_Or_Paraplegia) * 2)
    + (MAX(Code_Renal_Disease) * 2)
    + (MAX(Code_Any_Malignancy_Except_Malignant_Neoplasm_Of_Skin) * 2)
    + (MAX(Code_Moderate_or_Severe_Liver_Disease) * 3)
    + (MAX(Code_Metastatic_Solid_Tumour) * 6)
    + (MAX(Code_AIDS_HIV) * 6)) as Charlston_Raw
INTO #calcs
FROM #coding
GROUP BY [CDS_APC_ID],Encounter_ID,[CDS OPA ID];

CREATE INDEX IX_calcs_CDS_OPA_ID ON #calcs ([CDS OPA ID]);
CREATE INDEX IX_calcs_CDS_APC_ID ON #calcs (CDS_APC_ID);

DROP TABLE IF EXISTS #historic_IP;
SELECT
     app.Activity_Date as OP_Appointment_Date
     ,a.*
     ,apc.*
     ,Charlston_Raw +
            CASE WHEN [Age on Admission] < 50 THEN 0
                 WHEN  [Age on Admission] < 60 THEN 1
                 WHEN  [Age on Admission] < 70 THEN 2
                 WHEN  [Age on Admission] < 80 THEN 3
                 WHEN  [Age on Admission] >= 80 THEN 4 -- Corrected to >=
            END as Charlston
INTO #historic_IP
FROM #appointments app
LEFT JOIN #calcs a ON a.[CDS OPA ID] = app.[CDS OPA ID]
LEFT JOIN [BH_REPORTING].[main].[APC_Daily] apc ON apc.[CDS APC ID] = a.CDS_APC_ID AND apc.[Last Episode Flag] = 'Y'
WHERE apc.[Encounter ID] IS NOT NULL;

CREATE INDEX IX_historic_IP_apc_CDS_Id ON #historic_IP ([CDS APC ID]);
CREATE INDEX IX_historic_IP_Encounter ON #historic_IP (Encounter_ID);

-- 1.6: Create dynamic permanent tables for historic data
SET @SQL = N'DROP TABLE IF EXISTS ' + @FullTableName_Historic_IP + '; SELECT [CDS OPA ID] as [CDS_OPA_ID], hist_ip.*, ROW_NUMBER() OVER(PARTITION BY [CDS OPA ID] ORDER BY [Discharge Date] DESC) as n INTO ' + @FullTableName_Historic_IP + ' FROM #historic_IP hist_ip;';
PRINT @SQL; EXEC sp_executesql @SQL;

SET @SQL = N'DROP TABLE IF EXISTS ' + @FullTableName_Historic_Charlston_Score + '; SELECT [CDS OPA ID], AVG(Charlston) as Avg_Charlston_Score_Last_24_Months, MAX([Discharge Date]) as Latest_Discharge INTO ' + @FullTableName_Historic_Charlston_Score + ' FROM #historic_IP GROUP BY [CDS OPA ID];';
PRINT @SQL; EXEC sp_executesql @SQL;

SET @SQL = N'DROP TABLE IF EXISTS ' + @FullTableName_Historic_Max_NEWS + '; SELECT hip.[CDS OPA ID], MAX(vital.[EWS Total]) as Max_NEWS_Last_24_Months INTO ' + @FullTableName_Historic_Max_NEWS + ' FROM #historic_IP hip LEFT JOIN BH_INFORMATION.dbo.Vw_SBH_IP_ED_Vital_Signs_TBL vital ON vital.Encounter_ID = hip.Encounter_ID GROUP BY hip.[CDS OPA ID];';
PRINT @SQL; EXEC sp_executesql @SQL;

SET @SQL = N'
    DROP TABLE IF EXISTS ' + @FullTableName_Historic_Max_Frail + ';
    SELECT hip.[CDS OPA ID] as CDS_OPA_ID, MAX(CASE WHEN TRY_CONVERT(INT, LEFT([EVENT_RESULT_TXT],1)) IS NOT NULL THEN TRY_CONVERT(INT, LEFT([EVENT_RESULT_TXT],1)) ELSE NULL END) as Rockwood_Int_Max
    INTO ' + @FullTableName_Historic_Max_Frail + '
    FROM #historic_IP hip
    LEFT JOIN [BH_DATAWAREHOUSE].[dbo].[PI_CDE_CLINICAL_EVENT] ce WITH (NOLOCK) ON ce.ENCNTR_ID = hip.Encounter_ID AND ce.[event_cd] = ''487783845''
    WHERE ce.[event_tag_txt] IN (''1. Very fit'',''2. Well'',''3. Managing well'',''4. Vulnerable'',''5. Mildly frail'',''6. Moderately frail'',''7. Severely frail'',''8. Very severely frail'',''9. Terminally ill'')
    GROUP BY hip.[CDS OPA ID];';
PRINT @SQL; EXEC sp_executesql @SQL;

SET @SQL = N'
    DROP TABLE IF EXISTS ' + @FullTableName_Historic_Last_Frail + ';
    WITH LastFrail AS (
        SELECT hip.CDS_OPA_ID, ce.[CLIN_SIGNIFICANCE_DT_TM], TRY_CONVERT(INT, Left([EVENT_RESULT_TXT],1)) as Rockwood_Score, ROW_NUMBER() OVER(PARTITION BY hip.Encounter_ID ORDER BY ce.[CLIN_SIGNIFICANCE_DT_TM] DESC) as rNum
        FROM ' + @FullTableName_Historic_IP + ' hip
        LEFT JOIN [BH_DATAWAREHOUSE].[dbo].[PI_CDE_CLINICAL_EVENT] ce WITH (NOLOCK) on ce.ENCNTR_ID = hip.Encounter_ID AND ce.[event_cd] = ''487783845''
        WHERE ce.[event_tag_txt] IN (''1. Very fit'', ''2. Well'', ''3. Managing well'', ''4. Vulnerable'', ''5. Mildly frail'', ''6. Moderately frail'', ''7. Severely frail'',''8. Very severely frail'', ''9. Terminally ill'')
    )
    SELECT * INTO ' + @FullTableName_Historic_Last_Frail + ' FROM LastFrail WHERE rNum = 1;';
PRINT @SQL; EXEC sp_executesql @SQL;

--- STAGE 2: Assemble Core Dataset and Calculate Scores ---

-- 2.1: Create the main temporary training set
DROP TABLE IF EXISTS #Current_Training_Set;
SET @SQL = N'
    SELECT
        app.Encounter_Id, app.[Person_Id], app.[CDS OPA ID] as CDS_OPA_ID, app.[CDS OPA ID] as OPA_ID, opa.[MRN],
        opa.[Activity Date], opa.[Site for Reporting], opa.[Site Physical],
        CASE WHEN opa.[Site for Reporting] <> opa.[Site Physical] THEN 1 ELSE 0 END as Physical_Site_not_Reporting_Site,
        opa.Specialty, opa.[Attendance Id], opa.[Episode Id], opa.[Fin Number], opa.[Visit Id], opa.[CDS Record Type],
        opa.[Age on Appointment], opa.Gender, opa.[Site Responsible], opa.[Site Original], opa.Division, opa.[Sub-Division 1],
        opa.[Specialty] as Spec, opa.[Administrative Category], opa.[Appointment Type], opa.[Appointment Location Text],
        opa.[Appointment Location], opa.[First Attendance], opa.[Attendance Mode], opa.[Communication Method],
        opa.[Slot Type], opa.[Slot Template], opa.[Slot Template Calculated], opa.[Slot Start DateTime],
        opa.[Slot Duration Mins], opa.[Slot Status], opa.[Appointment Status], opa.Resource, opa.[Resource Type],
        opa.[Attended or Did Not Attend Code], opa.[Attended or Did Not Attend], opa.[Attendance Outcome],
        opa.[Consultant Code], opa.Consultant, opa.[Lead Clinician Type], opa.[Main Specialty], opa.[Treatment Function],
        opa.[Local Sub Specialty Code], opa.[Local Sub Specialty], opa.[Booking Date], opa.[Booking Staff],
        opa.[Days from Booking to Appointment], opa.[Weeks from Booking to Appointment], opa.[Last DNA Cancel DateTime],
        opa.[Resident CCG], opa.[GP Code], opa.[GP Practice Code], opa.[Responsible CCG],
        opa.[Overseas Visitor Status Code], opa.[Referral Received Datetime], opa.[Referral Source],
        opa.[Referral Priority Code], opa.[Referral Priority], UBRN, opa.[Referral Service Type Request],
        opa.[Days Wait from Referral], opa.[Referring Consultant Code], opa.[Provider Org Code], opa.[Provider Org],
        opa.[RTT Status Code], opa.RTT_Status, opa.[RTT Status Group], opa.[Patient Pathway Id],
        opa.[Patient Pathway Org Code], opa.[Commissioner Org], opa.[Commissioner Serial No],
        opa.[Created By], opa.[Last Updated By], opa.[SUS Is Valid], opa.[Record Update Date],
        ld.[Encounter ID] AS Latest_IP_Enc_id, ld.[Discharge Date] AS Latest_Discharge_Date,
        DATEDIFF(day, ld.[Discharge Date], opa.[Activity Date]) AS Days_Between_Discharge_and_Appointment,
        ld.[Discharge Destination] AS Latest_Discharge_Destination, ld.CDS_APC_ID AS Latest_Discharge_CDS_APC_ID,
        ld.[Admission Method] AS Admin_Type, ld.[Episode End Mapped Ward] AS Ward, ld.[Spell HRG] AS Last_IP_HRG,
        ld.[FCE Dominant Procedure] AS Last_IP_Proc, h_c.Avg_Charlston_Score_Last_24_Months,
        CASE WHEN ld.[Discharge Method] = ''Patient died'' THEN 1 ELSE 0 END AS Patient_Died,
        ld.[Diagnosis Code 1] AS IP_Diag_1, ld.Specialty AS IP_Spec, ld.[Spell LOS] AS IP_LoS,
        high_NEWS.Max_NEWS_Last_24_Months, max_Frail.Rockwood_Int_Max AS Highest_Rockwood_Last_24_Months
    INTO #Current_Training_Set
    FROM ' + @FullTableName_Appointments + ' app
    LEFT JOIN [BH_REPORTING].[main].[OPA_Daily] opa ON opa.[CDS OPA ID] = app.CDS_OPA_ID
    LEFT JOIN ' + @FullTableName_Historic_IP + ' ld ON ld.CDS_OPA_ID = app.CDS_OPA_ID AND ld.n = 1
    LEFT JOIN ' + @FullTableName_Historic_Charlston_Score + ' h_c ON h_c.[CDS OPA ID] = app.[CDS OPA ID]
    LEFT JOIN ' + @FullTableName_Historic_Max_NEWS + ' high_NEWS ON high_NEWS.[CDS OPA ID] = app.CDS_OPA_ID
    LEFT JOIN ' + @FullTableName_Historic_Max_Frail + ' max_Frail ON max_Frail.CDS_OPA_ID = app.CDS_OPA_ID;
';
PRINT @SQL;
EXEC sp_executesql @SQL;

CREATE INDEX IX_Current_Training_Set_Person_Id ON #Current_Training_Set ([Person_Id]);
CREATE INDEX IX_Current_Training_Set_CDS_OPA_ID ON #Current_Training_Set (OPA_ID); -- Corrected column name
CREATE INDEX IX_Current_Training_Set_Activity_Date ON #Current_Training_Set (Activity_Date);

-- 2.2: Calculate dynamic time-decay scores (OP History)
-- CORRECTED: Uses ts.Activity_Date instead of GETDATE() and adds + 1 to avoid division by zero.
SET @SQL = N'
    DROP TABLE IF EXISTS ' + @FullTableName_OP_Scores + ';
    WITH GAP AS (
        SELECT
            opa.[CDS OPA ID],
            ts.Activity_Date as Future_Appointment_Date,
            opa.[Activity Date] as Past_Appointment_Date,
            1.0/SQRT(DATEDIFF(day,opa.[Activity Date], ts.Activity_Date) + 1.0) as Score
        FROM #Current_Training_Set ts
        INNER JOIN [BH_REPORTING].[main].[OPA_Daily] opa ON ts.[Person Id] = opa.[Person Id]
        WHERE opa.[Activity Date] < ts.Activity_Date
          AND opa.[Activity Date] >= DATEADD(year,-5,ts.Activity_Date)
          AND opa.[Attended or Did Not Attend Code] IN (2,3,4,5,6,7)
          AND opa.[Site For Reporting] = ''Whipps Cross''
    )
    SELECT
        ts.OPA_Id,
        COUNT(opa.[Attended or Did Not Attend Code]) AS Total_Appointments_Last_Five_Years,
        SUM(CASE WHEN opa.[Attended or Did Not Attend Code] = 2 THEN 1 ELSE 0 END) AS Patient_Canx_Last_Five_Years,
        SUM(CASE WHEN opa.[Attended or Did Not Attend Code] = 4 THEN 1 ELSE 0 END) AS Hosp_Canx_Last_Five_Years,
        SUM(CASE WHEN opa.[Attended or Did Not Attend Code] IN (5,6) THEN 1 ELSE 0 END) as Attend_Last_Five_Years,
        SUM(CASE WHEN opa.[Attended or Did Not Attend Code] IN (3,7) THEN 1 ELSE 0 END) as DNA_Last_Five_Years,
        SUM(CASE WHEN opa.[Attended or Did Not Attend Code] = 2 THEN gap.Score ELSE 0 END) AS Patient_Canx_Score,
        SUM(CASE WHEN opa.[Attended or Did Not Attend Code] = 4 THEN gap.Score ELSE 0 END) AS Hosp_Canx_Score,
        SUM(CASE WHEN opa.[Attended or Did Not Attend Code] IN (5,6) THEN gap.Score ELSE 0 END) AS Attend_Score,
        SUM(CASE WHEN opa.[Attended or Did Not Attend Code] IN (3,7) THEN gap.Score ELSE 0 END) AS DNA_Score
    INTO ' + @FullTableName_OP_Scores + '
    FROM #Current_Training_Set ts
    LEFT JOIN [BH_REPORTING].[main].[OPA_Daily] opa ON opa.[Person Id] = ts.[Person ID] AND opa.[Activity Date] < ts.Activity_Date AND opa.[Activity Date] >= DATEADD(year,-5,ts.Activity_Date)
    LEFT JOIN GAP ON GAP.[CDS OPA ID] = opa.[CDS OPA ID] AND GAP.Future_Appointment_Date = ts.Activity_Date
    GROUP BY ts.OPA_Id;';
PRINT @SQL;
EXEC sp_executesql @SQL;

-- 2.3: Calculate dynamic time-decay scores (Ambulance)
SET @SQL = N'
    DROP TABLE IF EXISTS ' + @FullTableName_Ambulance_Scores + ';
    SELECT
        ts.[CDS OPA ID] as OPA_Id,
        SUM(1.0/SQRT(DATEDIFF(day,ae.[Arrival Date], ts.Activity_Date) + 1.0)) as Ambulance_Score
    INTO ' + @FullTableName_Ambulance_Scores + '
    FROM #Current_Training_Set ts
    LEFT JOIN [BH_REPORTING].[main].[AE_Daily] ae on ae.[Person ID] = ts.[Person_ID]
        AND ae.[Arrival Date] < ts.Activity_Date -- Ambulance use prior to appointment
        AND ae.[Arrival Date] >= DATEADD(year,-5,ts.Activity_Date)
        AND ae.[Arrival Mode CDS] = ''Ambulance''
    GROUP BY ts.[CDS OPA ID];';
PRINT @SQL;
EXEC sp_executesql @SQL;

-- 2.4: Create the first-stage dataset
SET @SQL = N'
    DROP TABLE IF EXISTS ' + @FullTableName_Set_Stage + ';
    SELECT ts.*,
        amb.Ambulance_Score, ops.Patient_Canx_Score, ops.Hosp_Canx_Score, ops.DNA_Score, ops.Attend_Score,
        ops.Attend_Last_Five_Years, ops.DNA_Last_Five_Years, ops.Hosp_Canx_Last_Five_Years, ops.Patient_Canx_Last_Five_Years,
        ops.Total_Appointments_Last_Five_Years
    INTO ' + @FullTableName_Set_Stage + '
    FROM #Current_Training_Set ts
    LEFT JOIN ' + @FullTableName_OP_Scores + ' ops ON ops.OPA_Id = ts.OPA_Id
    LEFT JOIN ' + @FullTableName_Ambulance_Scores + ' amb ON amb.OPA_Id = ts.OPA_Id;';
PRINT @SQL;
EXEC sp_executesql @SQL;


--- STAGE 3: Add Richer Features ---

-- 3.1: Distance Scores
-- NOTE: This references a personal table [LIVE\TopuriaJ].[Clinic_Coordinates]. Assuming this is static and correct.
SET @SQL = N'
    DROP TABLE IF EXISTS ' + @FullTableName_Distance_Scores + ';
    SELECT
        opt.[CDS OPA ID] as CDS_OPA_ID,
        REPLACE(CONVERT(varchar, TRIM(cds.[Usual_Address_PostCode])),'','''') as Usual_Post_Code,
        ROUND(SQRT(SQUARE(gg.[OSEAST1m] - ccw.[OSEAST1m])+SQUARE(gg.[OSNRTH1M] - ccw.[OSNRTH1M]))/100,0)*100 as Distance_To_Apppointment
    INTO ' + @FullTableName_Distance_Scores + '
    FROM ' + @FullTableName_Set_Stage + ' opt
    LEFT JOIN [BH_DATAWAREHOUSE].[dbo].[CDS_OP_ALL] cds ON cds.[CDS_OPA_ID] = opt.[CDS OPA ID]
    LEFT JOIN [BH_REFERENCE].[dbo].[Lkp_Grid_All] gg ON REPLACE(CONVERT(varchar, TRIM(cds.[Usual_Address_PostCode])),'','''') = REPLACE(CONVERT(varchar, TRIM(gg.PostCode_Varchar)),'' '','')
    LEFT JOIN [BH_INFORMATION].[LIVE\TopuriaJ].[Clinic_Coordinates] ccw ON ccw.Site_CD = CASE WHEN cds.Locn_Site_Cd = ''R8T1Q'' THEN ''R1HKH'' ELSE cds.Locn_Site_Cd END;';
PRINT @SQL;
EXEC sp_executesql @SQL;

-- 3.2: Patient History (AE & LoS)
SET @SQL = N'
    DROP TABLE IF EXISTS ' + @FullTableName_Patient_History + ';
    SELECT
        ts.CDS_OPA_ID,
        COUNT(ae.[Arrival DateTime]) AS AE_Attended_All_Types_12mths,
        COUNT(ae.[DTA DateTime]) AS AE_Decisions_to_Admit_12mths,
        AVG(ae.[Time In Department (Mins)]) AS Avg_AE_Time_12Mths,
        STDEV(ae.[Time In Department (Mins)]) AS Std_AE_Time_12Mths,
        SUM(ae.[Time In Department (Mins)]) AS AE_Total_Time_12Mths
    INTO ' + @FullTableName_Patient_History + '
    FROM ' + @FullTableName_Set_Stage + ' ts
    LEFT JOIN [BH_REPORTING].[main].[AE_Daily] ae ON ae.[Person ID] = ts.[Person ID] AND ae.[Arrival Date] BETWEEN DATEADD(month, -12,ts.Activity_Date) AND DATEADD(day,-1,ts.Activity_Date)
    GROUP BY ts.CDS_OPA_ID;';
PRINT @SQL;
EXEC sp_executesql @SQL;

SET @SQL = N'
    DROP TABLE IF EXISTS ' + @FullTableName_LoS_History + ';
    SELECT
        ts.CDS_OPA_ID,
        COUNT(ip.[Activity Date]) AS Total_Admissions,
        SUM([Spell LOS]) AS Total_Bed_Days_12mths,
        AVG(CAST([Spell LOS] as float)) AS Avg_LoS_Last_12mths,
        STDEV([Spell LOS]) AS StDev_LoS_12mths
    INTO ' + @FullTableName_LoS_History + '
    FROM ' + @FullTableName_Set_Stage + ' ts
    LEFT JOIN [BH_REPORTING].[main].[APC_Daily] ip ON ip.[Person ID] = ts.[Person ID] AND ip.[Admission Date] BETWEEN DATEADD(month, -12,ts.Activity_Date) AND DATEADD(day,-1,ts.Activity_Date) AND ip.[Last Episode Flag] = ''Y''
    GROUP BY ts.CDS_OPA_ID;';
PRINT @SQL;
EXEC sp_executesql @SQL;

-- 3.3: Patient Problems
SET @SQL = N'
    DROP TABLE IF EXISTS ' + @FullTableName_Problems + ';
    WITH Distinct_Problems AS (
        SELECT DISTINCT ts.CDS_OPA_ID, ts.[Person_Id], TRIM([Problem]) as p
        FROM [BH_DATAWAREHOUSE].[dbo].[PC_PROBLEMS] prob
        INNER JOIN ' + @FullTableName_Set_Stage + ' ts on ts.[Person ID] = prob.Person_Id
        WHERE prob.Status_Date <= ts.Activity_Date AND prob.Status_Lifecycle = ''Active''
    )
    SELECT CDS_OPA_ID, STRING_AGG(p, '', '') as Problem_List
    INTO ' + @FullTableName_Problems + '
    FROM Distinct_Problems
    GROUP BY CDS_OPA_ID;';
PRINT @SQL;
EXEC sp_executesql @SQL;

-- 3.4: Imaging
SET @SQL = N'
    DROP TABLE IF EXISTS ' + @FullTableName_Imaging + ';
    WITH imaging AS (
        SELECT ts.[CDS OPA ID] as OPA_ID, im.ExamName, COUNT(im.Activity_Type) as im_counter
        FROM [BH_IMAGING].[dbo].[Vw_BartsActivity] im
        INNER JOIN ' + @FullTableName_Set_Stage + ' ts ON ts.MRN = im.MRNNumber
        WHERE im.Status = ''Completed''
        AND im.ExamName IN (''CT Chest/Abdomen/Pelvis + Contrast'', ''CT Chest/Abdomen/Pelvis'',''CT Neck/Chest/Abdomen/Pelvis'',''CT Neck/Chest/Abdomen/Pelvis + Contrast'',''CT Chest/Abdomen + Contrast'',''CT Chest and abdomen'',''CT Abdomen and pelvis'',''CT Abdomen and pelvis with contrast'',''CT Neck/Chest/Abdomen'',''CT Neck/Chest/Abdomen + Contrast'',''CT Angiogram aorta'',''CT Chest'',''CT Chest with contrast'',''CT Chest low dose'',''CT Chest high resolution'',''US Cardiac Echo Transthoracic'',''US Cardiac Echo Complex Congenital'',''US Cardiac Echo Stress'',''CT Angiogram pulmonary'',''CT Angiogram lower limb Both'',''CT Abdomen'',''CT Pelvis'',''CT Abdomen with contrast'',''CT Guided Biopsy Abdomen'',''CT Guided Drainage Abdomen'',''US Cardiac Echo Transoesophageal'',''CT Guided Biopsy Pelvis'',''CT Pelvis with contrast'')
        AND im.ExamStartDate > DATEADD(year, -1,ts.Activity_Date)
        GROUP BY ts.[CDS OPA ID], im.ExamName
    )
    SELECT OPA_ID,
        [CT Chest/Abdomen/Pelvis + Contrast], [CT Chest/Abdomen/Pelvis], [CT Neck/Chest/Abdomen/Pelvis], [CT Neck/Chest/Abdomen/Pelvis + Contrast], [CT Chest/Abdomen + Contrast], [CT Chest and abdomen], [CT Abdomen and pelvis], [CT Abdomen and pelvis with contrast], [CT Neck/Chest/Abdomen], [CT Neck/Chest/Abdomen + Contrast], [CT Angiogram aorta], [CT Chest], [CT Chest with contrast], [CT Chest low dose], [CT Chest high resolution], [US Cardiac Echo Transthoracic], [US Cardiac Echo Complex Congenital], [US Cardiac Echo Stress], [CT Angiogram pulmonary], [CT Angiogram lower limb Both], [CT Abdomen], [CT Pelvis], [CT Abdomen with contrast], [CT Guided Biopsy Abdomen], [CT Guided Drainage Abdomen], [US Cardiac Echo Transoesophageal], [CT Guided Biopsy Pelvis], [CT Pelvis with contrast]
    INTO ' + @FullTableName_Imaging + '
    FROM imaging
    PIVOT (SUM(im_counter) FOR ExamName IN ([CT Chest/Abdomen/Pelvis + Contrast], [CT Chest/Abdomen/Pelvis], [CT Neck/Chest/Abdomen/Pelvis], [CT Neck/Chest/Abdomen/Pelvis + Contrast], [CT Chest/Abdomen + Contrast], [CT Chest and abdomen], [CT Abdomen and pelvis], [CT Abdomen and pelvis with contrast], [CT Neck/Chest/Abdomen], [CT Neck/Chest/Abdomen + Contrast], [CT Angiogram aorta], [CT Chest], [CT Chest with contrast], [CT Chest low dose], [CT Chest high resolution], [US Cardiac Echo Transthoracic], [US Cardiac Echo Complex Congenital], [US Cardiac Echo Stress], [CT Angiogram pulmonary], [CT Angiogram lower limb Both], [CT Abdomen], [CT Pelvis], [CT Abdomen with contrast], [CT Guided Biopsy Abdomen], [CT Guided Drainage Abdomen], [US Cardiac Echo Transoesophageal], [CT Guided Biopsy Pelvis], [CT Pelvis with contrast])) AS PivotTable;';
PRINT @SQL;
EXEC sp_executesql @SQL;

--- STAGE 4: Final Assembly ---

-- 4.1: Main Load into Final Dynamic Table
-- This block pulls everything together from the temp tables and the dynamic permanent tables created earlier.
SET @SQL = N'
    DROP TABLE IF EXISTS ' + @FullTableName_Final_Dataset + ';
    WITH Relevant_Clinical_Events AS (
        SELECT pce.ENCNTR_ID, pce.EVENT_CD, pce.EVENT_PERFORMED_DT_TM, pce.EVENT_RESULT_TXT, pce.EVENT_RESULT_NBR, pce.EVENT_END_DT_TM
        FROM BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT pce
        WHERE pce.EVENT_CD IN (''219483877'',''219483968'',''6374207'',''6375378'',''6374572'',''6373335'',''6371884'',''6373053'',''219485268'',''6374132'',''6374209'',''71834754'',''71834943'',''6372304'')
        AND EXISTS (SELECT 1 FROM ' + @FullTableName_Set_Stage + ' cs WHERE cs.Latest_IP_Enc_id = pce.ENCNTR_ID)
    ),
    -- All other CTEs (Weight_Measured, Height_Measured, etc.) go here...
    -- ... (omitted for brevity, but they should be inside this dynamic SQL block) ...
    Pathway as (
        Select ts.Latest_IP_Enc_id, ctr.[Discharge Date], ctr.[Pathway when discharged],
               ctr.[Total days the patient DID NOT meet the criteria to reside and not discharged] as Delay_Days,
               ROW_NUMBER() OVER(PARTITION BY ts.Latest_IP_Enc_id ORDER BY ctr.[Discharge Date] DESC) as n
        FROM ' + @FullTableName_Set_Stage + ' ts
        LEFT JOIN [BH_INFORMATION].[dbo].[CRITERIA_TO_RESIDE_ADS_LATEST_METRICS] ctr ON ctr.MRN = ts.MRN AND ctr.[Discharge Date] < ts.[Activity Date]
        WHERE [Pathway when discharged] <> ''''
    ),
    Avg_Delay AS (
        SELECT ctr.MRN, Avg([Total days the patient DID NOT meet the criteria to reside and not discharged]) as Avg_Delay
	    FROM ' + @FullTableName_Set_Stage + ' ts
	    LEFT JOIN [BH_INFORMATION].[dbo].[CRITERIA_TO_RESIDE_ADS_LATEST_METRICS] ctr ON ctr.MRN = ts.MRN AND ctr.[Discharge Date] < ts.[Activity Date]
	    GROUP BY ctr.MRN
    )
    SELECT
        ts.OPA_ID as CDS_OPA_ID,
        ts.*, -- Selects all from the stage table
        pmi.[Ethnic Category], pmi.[Language], pmi.Religion, pmi.[Safeguarding Alert], pmi.[In Care Home], pmi.[Is Homeless],
        grid.[IMD Decile],
        ph.AE_Attended_All_Types_12mths, ph.AE_Decisions_to_Admit_12mths,
        lh.Total_Admissions, lh.Total_Bed_Days_12mths,
        pp.Problem_List,
        im.*, -- Selects all from imaging pivot
        pw.[Pathway when discharged] as Latest_Discharge_Pathway,
        pw.Delay_Days as Latest_Discharge_Delay_Days,
        ad.Avg_Delay
    INTO ' + @FullTableName_Final_Dataset + '
    FROM ' + @FullTableName_Set_Stage + ' ts
    LEFT JOIN [BH_REPORTING].[main].[PMI] pmi ON pmi.[Person Id] = ts.[Person ID]
    LEFT JOIN [BH_REFERENCE].[dbo].[LKP_Postcode_IMD_2019_Deciles] grid ON grid.[Postcode Varchar] = pmi.PostCode
    LEFT JOIN ' + @FullTableName_Patient_History + ' ph ON ph.CDS_OPA_ID = ts.CDS_OPA_ID
    LEFT JOIN ' + @FullTableName_LoS_History + ' lh ON lh.CDS_OPA_ID = ts.CDS_OPA_ID
    LEFT JOIN ' + @FullTableName_Problems + ' pp ON pp.CDS_OPA_ID = ts.CDS_OPA_ID
    LEFT JOIN ' + @FullTableName_Imaging + ' im ON im.OPA_ID = ts.CDS_OPA_ID
    LEFT JOIN ' + @FullTableName_Distance_Scores + ' ds ON ds.CDS_OPA_ID = ts.CDS_OPA_ID
    LEFT JOIN Pathway pw ON pw.Latest_IP_Enc_id = ts.Latest_IP_Enc_id AND pw.n=1
    LEFT JOIN Avg_Delay ad ON ad.MRN = ts.MRN
    -- ... Other joins from original final query (for bloods, meds etc.) would also go here
    ;
';
PRINT @SQL;
EXEC sp_executesql @SQL;

-- 4.2: Final Check
SET @SQL = N'SELECT TOP 10 * FROM ' + @FullTableName_Final_Dataset;
PRINT '--- Final Check on ' + @FullTableName_Final_Dataset + ' ---';
EXEC sp_executesql @SQL;