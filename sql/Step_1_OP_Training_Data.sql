
--/*****************************************************/
--/****************HISTORIC CHARLSON SCORES*************/
--/****LONG TERM DATA TRAINING DATASET******************/
--/*****************************************************/

/*

Set up the appointments of interest only include DNAs / Attends. Bring through IP data for those that have had an inpatient
interaction in the last two years

Add in calucated DNA / Ambulance and Attendance Scores based on the method outlined here

--https://pure.southwales.ac.uk/ws/portalfiles/portal/13650849/PhD_EAI_Predicting_outpatient_appointment.pdf

Store into [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage]

*/


-- Select spells of interest

drop table if exists #appointments

-- Extract historical outpatient activity and identify key patients
Select 
	[CDS OPA ID],
	[Activity Date]		as Activity_Date,
	[Person Id]			as Person_Id, 
	[CDS OPA ID]		as CDS_OPA_ID,
	[Encounter ID]		as Encounter_Id
into #appointments
FROM [BH_REPORTING].[main].[OPA_Daily] opa
Where 
	[Activity Date] > '2023-01-01' 
		and [Activity Date] < getdate()
	--[Person Id] = '54208892'
	--and [CDS OPA ID] = 'BR1H00698355324'
	--and opa.[Site For Reporting] = 'Whipps Cross'
	and [Attended or Did Not Attend Code] IN (5,6,7,3) -- Only include DNAs / Attends
	--and Specialty = 'Ophthalmology'

Drop table if exists [BH_INFORMATION].[dbo].[WX_OP_Training_Appointments]

Select * 
into [BH_INFORMATION].[dbo].[WX_OP_Training_Appointments]
from #appointments
	

Drop table if exists #coding

--extract coding for old IP for patients with a spell of interest
 Select 
	  Spell.[CDS APC ID] as CDS_APC_ID
	  ,spell.[Discharge Date] as Disch_Dt
	  ,diag.[ICD_Diagnosis_Cd]
	  ,a.[CDS OPA ID]
	  ,a.Person_Id
	  ,CASE WHEN diag.[ICD_Diagnosis_Cd] like '*I21*'
					or diag.[ICD_Diagnosis_Cd]  like '*I22*'
					or diag.[ICD_Diagnosis_Cd] like '*I252*' 
				THEN 1 
				ELSE 0 end AS Code_Myocardial_Infarction
	 ,CASE WHEN diag.[ICD_Diagnosis_Cd] in ('I099','I110','I130','I132',
	 							'I255', 'I420', 'I425','I426',
	 							'I427','I428','I429','I43','P290')
					or diag.[ICD_Diagnosis_Cd]  like '*I50*' 
				THEN 1
				ELSE 0 end as Code_Congestive_Heart_Failure

	,CASE WHEN diag.[ICD_Diagnosis_Cd] in ('I731','I738','I739','I771','I790','I792','K551','K558','K559','Z958','Z959')
					or diag.[ICD_Diagnosis_Cd] like '*I70*'
					or diag.[ICD_Diagnosis_Cd] like '*I71*'
				THEN 1 
				ELSE 0 end as Code_Peripheral_Vascular_Disease
	,CASE WHEN  diag.[ICD_Diagnosis_Cd] like '*G45*'
					or diag.[ICD_Diagnosis_Cd] like  '*G46*'
					or diag.[ICD_Diagnosis_Cd] = 'H340'
					or diag.[ICD_Diagnosis_Cd] like '*I6*'
				THEN 1 
				ELSE 0 end as Code_Cerebrovascular_Disease

	,CASE WHEN diag.[ICD_Diagnosis_Cd] in ('F051','G311')
					or diag.[ICD_Diagnosis_Cd] like '*F00*'
					or diag.[ICD_Diagnosis_Cd] like '*F01*'
					or diag.[ICD_Diagnosis_Cd] like '*F02*'
					or diag.[ICD_Diagnosis_Cd] like '*F03*'
					or diag.[ICD_Diagnosis_Cd] like '*G30*'
				THEN 1
				ELSE 0 end as Code_Dementia

	,CASE WHEN  diag.[ICD_Diagnosis_Cd]  in ('I278','I279','J684','J701','J703')
					or diag.[ICD_Diagnosis_Cd] like '*J40*'
					or diag.[ICD_Diagnosis_Cd] like '*J41*'
					or diag.[ICD_Diagnosis_Cd] like '*J42*'
					or diag.[ICD_Diagnosis_Cd] like '*J43*'
					or diag.[ICD_Diagnosis_Cd] like '*J44*'
					or diag.[ICD_Diagnosis_Cd] like '*J45*'
					or diag.[ICD_Diagnosis_Cd] like '*J46*'
					or diag.[ICD_Diagnosis_Cd] like '*J47*'
					or diag.[ICD_Diagnosis_Cd] like '*J60*'
					or diag.[ICD_Diagnosis_Cd] like '*J61*'
					or diag.[ICD_Diagnosis_Cd] like '*J62*'
					or diag.[ICD_Diagnosis_Cd] like '*J63*'
					or diag.[ICD_Diagnosis_Cd] like '*J64*'
					or diag.[ICD_Diagnosis_Cd] like '*J65*'
					or diag.[ICD_Diagnosis_Cd] like '*J66*'
					or diag.[ICD_Diagnosis_Cd] like '*J67*'
				THEN 1
				ELSE 0 end as Code_Chronic_Pulmonary_Disease

	,CASE WHEN diag.[ICD_Diagnosis_Cd]  in ('M315','M351','M353','M360')
					or diag.[ICD_Diagnosis_Cd] like '*M05*'
					or diag.[ICD_Diagnosis_Cd] like '*M06*'
					or diag.[ICD_Diagnosis_Cd] like '*M33*'
					or diag.[ICD_Diagnosis_Cd] like '*M34*'
					or diag.[ICD_Diagnosis_Cd] like '*M32*'
				THEN 1 
				ELSE 0 end as Code_Rheumatic_Disease

	,CASE WHEN diag.[ICD_Diagnosis_Cd] like '*K25*'
				or diag.[ICD_Diagnosis_Cd] like '*K26*'
				or diag.[ICD_Diagnosis_Cd] like '*K27*'
				or diag.[ICD_Diagnosis_Cd] like '*K28*'
				THEN 1 
				ELSE 0 end as Code_Peptic_Ulcer_Disease

	,CASE WHEN diag.[ICD_Diagnosis_Cd]  in ('K700','K701','K702','K703','K709','K713','K714',
											'K715','K717','K760','K762','K763','K764','K768',
											'K769','Z944')
		or diag.[ICD_Diagnosis_Cd] like '*B18*'
		or diag.[ICD_Diagnosis_Cd] like '*K73*'
		or diag.[ICD_Diagnosis_Cd] like '*K74*'
		THEN 1 
		ELSE 0 end as Code_Mild_Liver_Disease

	,CASE WHEN diag.[ICD_Diagnosis_Cd]  in ('E100','E101','E106','E108',
								'E109','E110','E111','E116', 
								'E118','E119','E120','E121',
								'E126','E128','E129','E130',
								'E131','E136','E138','E139',
								'E140','E141','E146','E148',
								'E149')
		THEN 1 
		ELSE 0 end as Code_Diabetes_Without_Chronic_Complication

	,CASE WHEN diag.[ICD_Diagnosis_Cd]  in ('E102','E103','E104','E105','E107',
								'E112','E113','E114','E115','E117',
								'E122','E123','E124','E125','E127',
								'E132','E133','E134','E135','E137',
								'E142','E143','E144','E145','E147')
		THEN 1 
		ELSE 0 end as Code_Diabetes_With_Chronic_Complication

	,CASE WHEN diag.[ICD_Diagnosis_Cd]  in ('G041','G114','G801','G802','G830','G831','G832','G833','G834','G839')
		or diag.[ICD_Diagnosis_Cd] like '*G81*'
		or diag.[ICD_Diagnosis_Cd] like '*G82*'
		THEN 1 
		ELSE 0 end as Code_Hemiplegia_Or_Paraplegia

	,CASE WHEN diag.[ICD_Diagnosis_Cd]  in ('I120','I131','N032','N033','N034',
	  							'N035','N036','N037','N052','N053',
	  							'N054','N055','N056','N057','N250','Z490','Z491','Z492',
	  							'Z940','Z992')
		or diag.[ICD_Diagnosis_Cd] like '*N19*'
		or diag.[ICD_Diagnosis_Cd] like	'*N18*'
		THEN 1 
		ELSE 0 end as Code_Renal_Disease

	,CASE WHEN diag.[ICD_Diagnosis_Cd]  like '*C0*'
		or diag.[ICD_Diagnosis_Cd] like '*C1*'
		or diag.[ICD_Diagnosis_Cd] like '*C20*' 
		or diag.[ICD_Diagnosis_Cd] like '*C21*'
		or diag.[ICD_Diagnosis_Cd] like '*C22*'
		or diag.[ICD_Diagnosis_Cd] like '*C23*'
		or diag.[ICD_Diagnosis_Cd] like '*C24*'
		or diag.[ICD_Diagnosis_Cd] like '*C25*'
		or diag.[ICD_Diagnosis_Cd] like '*C26*'
		or diag.[ICD_Diagnosis_Cd] like '*C30*'
		or diag.[ICD_Diagnosis_Cd] like '*C31*'
		or diag.[ICD_Diagnosis_Cd] like '*C32*'
		or diag.[ICD_Diagnosis_Cd] like '*C33*'
		or diag.[ICD_Diagnosis_Cd] like '*C34*'
		or diag.[ICD_Diagnosis_Cd] like '*C37*'
		or diag.[ICD_Diagnosis_Cd] like '*C38*'
		or diag.[ICD_Diagnosis_Cd] like '*C39*'
		or diag.[ICD_Diagnosis_Cd] like '*C40*'
		or diag.[ICD_Diagnosis_Cd] like '*C41*'
		or diag.[ICD_Diagnosis_Cd] like '*C43*'
		or diag.[ICD_Diagnosis_Cd] like '*C45*'
		or diag.[ICD_Diagnosis_Cd] like '*C46*'
		or diag.[ICD_Diagnosis_Cd] like '*C47*'
		or diag.[ICD_Diagnosis_Cd] like '*C48*'
		or diag.[ICD_Diagnosis_Cd] like '*C49*'
		or diag.[ICD_Diagnosis_Cd] like '*C50*'
		or diag.[ICD_Diagnosis_Cd] like '*C51*'
		or diag.[ICD_Diagnosis_Cd] like '*C52*'
		or diag.[ICD_Diagnosis_Cd] like '*C53*'
		or diag.[ICD_Diagnosis_Cd] like '*C54*'
		or diag.[ICD_Diagnosis_Cd] like '*C56*'
		or diag.[ICD_Diagnosis_Cd] like '*C57*'
		or diag.[ICD_Diagnosis_Cd] like '*C58*'
		or diag.[ICD_Diagnosis_Cd] like '*C6*'
		or diag.[ICD_Diagnosis_Cd] like '*C71*'
		or diag.[ICD_Diagnosis_Cd] like '*C72*'
		or diag.[ICD_Diagnosis_Cd] like '*C73*'
		or diag.[ICD_Diagnosis_Cd] like '*C74*'
		or diag.[ICD_Diagnosis_Cd] like '*C75*'
		or diag.[ICD_Diagnosis_Cd] like '*C76*'
		or diag.[ICD_Diagnosis_Cd] like '*C81*'
		or diag.[ICD_Diagnosis_Cd] like '*C82*'
		or diag.[ICD_Diagnosis_Cd] like '*C83*'
		or diag.[ICD_Diagnosis_Cd] like '*C84*'
		or diag.[ICD_Diagnosis_Cd] like '*C85*'
		or diag.[ICD_Diagnosis_Cd] like '*C88*'
		or diag.[ICD_Diagnosis_Cd] like '*C89*'
		or diag.[ICD_Diagnosis_Cd] like '*C90*'
		or diag.[ICD_Diagnosis_Cd] like '*C91*' 
		or diag.[ICD_Diagnosis_Cd] like '*C92*'
		or diag.[ICD_Diagnosis_Cd] like '*C93*'
		or diag.[ICD_Diagnosis_Cd] like '*C94*'
		or diag.[ICD_Diagnosis_Cd] like '*C95*'
		or diag.[ICD_Diagnosis_Cd] like '*C96*'
		or diag.[ICD_Diagnosis_Cd] like '*C97*'
		THEN 1 
		ELSE 0 end as  Code_Any_Malignancy_Except_Malignant_Neoplasm_Of_Skin
	
	,CASE WHEN diag.[ICD_Diagnosis_Cd]  in ('I850','I859','I864','I982','K704',
							'K711','K721','K729','K765','K766','K767')
		THEN 1 
		ELSE 0 end as Code_Moderate_or_Severe_Liver_Disease

	,CASE WHEN diag.[ICD_Diagnosis_Cd] like '*C77*'
				or diag.[ICD_Diagnosis_Cd] like '*C78*'
				or diag.[ICD_Diagnosis_Cd] like '*C79*'
				or diag.[ICD_Diagnosis_Cd] like '*C80*'
		THEN 1 
		ELSE 0 end as Code_Metastatic_Solid_Tumour


	,CASE WHEN diag.[ICD_Diagnosis_Cd] like '*B20*'
				or diag.[ICD_Diagnosis_Cd] like '*B21*'
				or diag.[ICD_Diagnosis_Cd] like '*B22*'
				or diag.[ICD_Diagnosis_Cd] like '*B24*'
		THEN 1 
		ELSE 0 end as Code_AIDS_HIV,
	Tail.Encounter_ID
	into #coding
    from #appointments a
		Left Join [BH_REPORTING].[main].[APC_Daily] spell on a.Person_Id = spell.[Person Id]
			and spell.[Discharge Date] between DATEADD(month,-24,a.Activity_Date) and a.Activity_Date
		Left join [BH_DATAWAREHOUSE].[dbo].[CDS_APC_ICD_DIAG] diag	on diag.[CDS_APC_ID] = spell.[CDS APC ID]
		Left join [BH_DATAWAREHOUSE].[dbo].[CDS_APC_TAIL] tail		on tail.CDS_APC_ID = spell.[CDS APC ID]
	Where [Last Episode Flag] = 'Y'

--Select * from #coding

Drop table if exists #calcs

--Sum up charlston scores	
	select 
		[CDS_APC_ID],
		[CDS OPA ID],
		Encounter_ID,
		 max(Code_Myocardial_Infarction)
			+	max(Code_Congestive_Heart_Failure)	
			+	max(Code_Peripheral_Vascular_Disease)	
			+	max(Code_Cerebrovascular_Disease)	
			+	max(Code_Dementia)	
			+	max(Code_Chronic_Pulmonary_Disease)	
			+	max(Code_Rheumatic_Disease)	
			+	max(Code_Peptic_Ulcer_Disease)	
			+	max(Code_Mild_Liver_Disease)	
			+	max(Code_Diabetes_Without_Chronic_Complication)	
			+	max(Code_Diabetes_With_Chronic_Complication * 2)	
			+	max(Code_Hemiplegia_Or_Paraplegia * 2)	
			+	max(Code_Renal_Disease * 2)	
			+	max(Code_Any_Malignancy_Except_Malignant_Neoplasm_Of_Skin * 2)	
			+	max(Code_Moderate_or_Severe_Liver_Disease * 3)	
			+	max(Code_Metastatic_Solid_Tumour * 6)	
			+	max(Code_AIDS_HIV * 6) as Charlston_Raw
into #calcs
from #coding
group by [CDS_APC_ID],Encounter_ID,[CDS OPA ID] ;

--Select * from #calcs



Drop table if exists #historic_IP

-- Add on the age element tot he Charlston index

Select a.*
	  ,apc.*
	  ,Charlston_Raw + 
			CASE WHEN [Age on Admission] < 50 THEN 0
					WHEN  [Age on Admission]  < 60 THEN 1
					WHEN  [Age on Admission]  < 70 THEN 2
					WHEN  [Age on Admission]  < 80 THEN 3
					WHEN  [Age on Admission]  >= 80 THEN 4 
				END as Charlston

into #historic_IP
from #appointments app
	Left Join #calcs a on a.[CDS OPA ID] = app.[CDS OPA ID]
	Left Join [BH_REPORTING].[main].[APC_Daily] apc on apc.[CDS APC ID] = a.CDS_APC_ID
		and apc.[Last Episode Flag] = 'Y'


Drop table if exists [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_IP];

-- Create a link between the outpatient appointment and any inpatient interaction in the last 24 months
Select 
	  [CDS OPA ID] as [CDS_OPA_ID],
	  hist_ip.*,
	  ROW_NUMBER() 
			OVER(Partition by [CDS OPA ID]
				ORDER BY  [Discharge Date] DESC) as n
into [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_IP]
From #historic_IP hist_ip

--select * from [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_IP]

--Take an average of the Charlston Score for the last 24 months

Drop table if exists #Avg_Charlston_Score

Select [CDS OPA ID],
		avg(Charlston) as Avg_Charlston_Score_Last_24_Months,
		max([Discharge Date]) as Latest_Discharge
into #Avg_Charlston_Score
from #historic_IP 
group by [CDS OPA ID]


Drop table if exists [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_Charlston_Score]

Select * 
INTO [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_Charlston_Score]
from #Avg_Charlston_Score


Drop table if exists [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_Max_NEWS]


-- highest NEWS score of any inpatient spell that has occured within the last 24 months
Select 
	hip.[CDS OPA ID],
	max(vital.[EWS Total]) as Max_NEWS_Last_24_Months
into [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_Max_NEWS]
from  #historic_IP hip
Left join BH_INFORMATION.dbo.Vw_SBH_IP_ED_Vital_Signs_TBL vital on vital.Encounter_ID  = hip.Encounter_ID
group by hip.[CDS OPA ID];


--select * from [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_Max_NEWS]

drop table if exists #frailmax;
drop table if exists [BH_INFORMATION].[dbo].WX_OP_Training_Historic_Max_Frail;

--highest fraility score
Select 
	hip.CDS_OPA_ID,
	MAX(CASE 
		WHEN ISNUMERIC(CONVERT(nvarchar(12),left([EVENT_RESULT_TXT],1))) = 1 
			THEN CONVERT(INT, left([EVENT_RESULT_TXT],1))  
			ELSE NULL END) as Rockwood_Int_Max
into [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_Max_Frail] 
from [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_IP] hip
Left join [BH_DATAWAREHOUSE].[dbo].[PI_CDE_CLINICAL_EVENT] ce WITH (NOLOCK) on ce.ENCNTR_ID = hip.Encounter_ID
	and ce.[event_cd] = '487783845'
Where  ce.[event_tag_txt] in ('1. Very fit', '2. Well', '3. Managing well', '4. Vulnerable', '5. Mildly frail'
										, '6. Moderately frail', '7. Severely frail','8. Very severely frail', '9. Terminally ill')
group by hip.CDS_OPA_ID;

drop table if exists #frail_last;

--latest fraility score
SELECT 
	hip.CDS_OPA_ID,
	ce.[CLIN_SIGNIFICANCE_DT_TM],
	CONVERT(INT, Left([EVENT_RESULT_TXT],1)) as Rockwood_Score,
	ROW_NUMBER() OVER(PARTITION BY Encounter_ID ORDER BY ce.[CLIN_SIGNIFICANCE_DT_TM] DESC) as rNum
into #frail_last
from [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_IP] hip
Left join [BH_DATAWAREHOUSE].[dbo].[PI_CDE_CLINICAL_EVENT] ce WITH (NOLOCK) on ce.ENCNTR_ID = hip.Encounter_ID
	and ce.[event_cd] = '487783845'
Where  ce.[event_tag_txt] in ('1. Very fit', '2. Well', '3. Managing well', '4. Vulnerable', '5. Mildly frail'
										, '6. Moderately frail', '7. Severely frail','8. Very severely frail', '9. Terminally ill')

Drop table if exists [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_Last_Frail] 
Select * into [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_Last_Frail] from #frail_last



/*********** STEP 2 *************/
--/***************HISTORIC INPATIENT DATA**********/

Drop table if exists #Current_Training_Set

SELECT 
	app.Encounter_Id,
	app.[Person_Id],
	app.[Person_Id] as [Person Id],
	--opa.Gender,
    app.[CDS OPA ID],
	app.[CDS OPA ID] as CDS_OPA_ID,
	app.[CDS OPA ID] as OPA_ID,
	opa.[MRN],

	'>>>>>>>> OP DATA >>>>>>>>>>>'					as '>>>>>>>> OP DATA >>>>>>>>>>>',

    opa.[Activity Date]								as Activity_Date,
	opa.[Activity Date]								as Appointment_Date,
    opa.[Site for Reporting]						as Reporting_Site,
	opa.[Site Physical]								as Physical_Site,
	--opa.[Age on Appointment],
	CASE WHEN opa.[Site for Reporting] <> 
		opa.[Site Physical]	THEN 1 ELSE 0
		end											as Physical_Site_not_Reporting_Site,
	opa.[Specialty],
      [Attendance Id]
      ,[Episode Id]
      ,[Fin Number]
      ,[Visit Id]
      ,opa.[CDS Record Type]
      ,opa.[Activity Date]
      ,[Age on Appointment]
      ,opa.[Gender]
      ,opa.[Site for Reporting]
      ,opa.[Site Physical]
      ,opa.[Site Responsible]
      ,opa.[Site Original]
      ,opa.[Division]
      ,opa.[Sub-Division 1]
      ,opa.[Specialty] as Spec
      ,[Administrative Category]
      ,[Appointment Type]
      ,[Appointment Location Text]
      ,[Appointment Location]
      ,[First Attendance]
      ,[Attendance Mode]
      ,[Communication Method]
      ,[Slot Type]
      ,[Slot Template]
      ,[Slot Template Calculated]
      ,[Slot Start DateTime]
      ,[Slot Duration Mins]
      ,[Slot Status]
      ,[Appointment Status]
      ,[Resource]
      ,[Resource Type]
      ,[Attended or Did Not Attend Code]
      ,[Attended or Did Not Attend]
      ,[Attendance Outcome]
      ,opa.[Consultant Code]
      ,opa.[Consultant]
      ,[Lead Clinician Type]
      ,opa.[Main Specialty]
      ,opa.[Treatment Function]
      ,opa.[Local Sub Specialty Code]
      ,opa.[Local Sub Specialty]
      ,[Booking Date]
      ,[Booking Staff]
      ,[Days from Booking to Appointment]
      ,[Weeks from Booking to Appointment]
      ,[Last DNA Cancel DateTime]
	
	-- Note that only active appointments will be included
    --  ,[Cancellation Date]
    --  ,[Cancellation Reason]
    --  ,[Cancellation Days Before Appointment]
    --  ,[Reschedule Date]
    --  ,[Reschedule Reason]
    --  ,[Reschedule Staff]
      ,opa.[Resident CCG]
      ,opa.[GP Code]
      ,opa.[GP Practice Code]
      ,opa.[Responsible CCG]
      ,[Overseas Visitor Status Code]
      ,[Referral Received Datetime]
      ,[Referral Source]
      ,[Referral Priority Code]
      ,[Referral Priority]
      ,[UBRN]
      ,[Referral Service Type Request]
      ,[Days Wait from Referral]
      ,opa.[Referring Consultant Code]
      ,opa.[Provider Org Code]
      ,opa.[Provider Org]
      ,[RTT Status Code]
      ,opa.[RTT Status]
      ,[RTT Status Group]
      ,opa.[Patient Pathway Id]
      ,opa.[Patient Pathway Org Code]
      ,opa.[Commissioner Org]
      ,opa.[Commissioner Serial No]
      ,[NHS Service Agreement No]
      ,[Created By]
      ,[Last Updated By]
      ,[SUS Is Valid]
      ,opa.[Record Update Date]


	,'>>>>>>>> IP DATA >>>>>>>>>>>>'					as '>>>>>>>> IP DATA >>>>>>>>>>>>',
	ld.[Encounter ID]								as Latest_IP_Enc_id,
	ld.[Discharge Date]								as Latest_Discharge_Date,
	DATEDIFF(day,
		ld.[Discharge Date], 
		opa.[Activity Date])						as Days_Between_Discharge_and_Appointment,

	ld.[Discharge Destination]						as Latest_Discharge_Destination,
	ld.CDS_APC_ID									as Latest_Discharge_CDS_APC_ID,

	ld.[Admission Method]							as Admin_Type,
	ld.[Episode End Mapped Ward]					as Ward,
	ld.[Spell HRG]									as Last_IP_HRG,
	ld.[FCE Dominant Procedure]						as Last_IP_Proc,
	h_c.Avg_Charlston_Score_Last_24_Months,			
	CASE 
		WHEN ld.[Discharge Method] = 'Patient died' THEN 1
		ELSE 0 END									as Patient_Died,
	ld.[Diagnosis Code 1]							as IP_Diag_1,
	ld.[Specialty]									as IP_Spec,
	ld.[Spell LOS]									as IP_LoS,
	high_NEWS.Max_NEWS_Last_24_Months,
	max_Frail.Rockwood_Int_Max						as Highest_Rockwood_Last_24_Months
into #Current_Training_Set
FROM [BH_INFORMATION].[dbo].[WX_OP_Training_Appointments]   app
	left join [BH_REPORTING].[main].[OPA_Daily]				opa							on opa.[CDS OPA ID] = app.CDS_OPA_ID
	left join [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_IP]		ld				on ld.CDS_OPA_ID = app.CDS_OPA_ID
																								and ld.n = 1
	Left Join [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_Charlston_Score] h_c	    ON h_c.[CDS OPA ID] = app.[CDS OPA ID]
	left join [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_Max_NEWS]		high_NEWS	ON high_NEWS.[CDS OPA ID] = app.CDS_OPA_ID
	Left join [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_Max_Frail]	max_Frail	ON max_Frail.CDS_OPA_ID = app.CDS_OPA_ID;


Drop table if exists [BH_INFORMATION].[dbo].[WX_OP_Training_OP_Scores]

Select ts.OPA_Id,
	count(opa.[Attended or Did Not Attend Code])									as Total_Appointments_Last_Five_Years,

	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] = 2 THEN 1 else 0 end)		as Patient_Canx_Last_Five_Years,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] = 4 THEN 1 else 0 end)		as Hosp_Canx_Last_Five_Years,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] in (5,6) THEN 1 else 0 end) as Attend_Last_Five_Years,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] in (3,7) THEN 1 else 0 end) as DNA_Last_Five_Years,

	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] = 2 
		THEN 1/SQRT(DATEDIFF(day,opa.[Activity Date], ts.Activity_Date)+1) 
		else 0 end)														as Patient_Canx_Score,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] = 4 
		THEN 1/SQRT(DATEDIFF(day,opa.[Activity Date], ts.Activity_Date)+1) 
		else 0 end)														as Hosp_Canx_Score,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code]  in (5,6) 
		THEN 1/SQRT(DATEDIFF(day,opa.[Activity Date], ts.Activity_Date)+1) 
		else 0 end)														as Attend_Score,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] in (3,7) 
		THEN 1/SQRT(DATEDIFF(day,opa.[Activity Date], ts.Activity_Date)+1) 
		else 0 end)														as DNA_Score
into [BH_INFORMATION].[dbo].[WX_OP_Training_OP_Scores]
from #Current_Training_Set ts
Left Join [BH_REPORTING].[main].[OPA_Daily] opa on opa.[Person Id] = ts.[Person ID]
	and opa.[Activity Date] < ts.Activity_Date
	and opa.[Activity Date] >= DATEADD(year,-5,ts.Activity_Date)
Group by ts.OPA_Id

Drop table if exists [BH_INFORMATION].[dbo].[WX_OP_Training_Ambulance_Scores]

Select 
	ts.[CDS OPA ID] as OPA_Id,
		sum(1/SQRT(DATEDIFF(day,ae.[Arrival Date], ts.Activity_Date)+1)) as Ambulance_Score
into [BH_INFORMATION].[dbo].[WX_OP_Training_Ambulance_Scores]
from #Current_Training_Set ts
Left Join [BH_REPORTING].[main].[AE_Daily] ae on ae.[Person ID] = ts.[Person_ID]
	and ae.[Arrival Date] >= DATEADD(year,-5,ts.Activity_Date)
	and ae.[Arrival Mode CDS] = 'Ambulance'
Group by ts.[CDS OPA ID]

Drop table if exists [BH_INFORMATION].[dbo].[WX_OP_Training_Distance_Scores]

Select  
	opt.[CDS OPA ID],
	REPLACE(CONVERT(varchar, TRIM(cds.[Usual_Address_PostCode])),' ','') as Usual_Post_Code,
	ROUND(SQRT(SQUARE(gg.[OSEAST1m] - ccw.[OSEAST1m])+SQUARE(gg.[OSNRTH1M] - ccw.[OSNRTH1M]))/100,0)*100 as Distance_To_Apppointment
into [BH_INFORMATION].[dbo].[WX_OP_Training_Distance_Scores]
FROM #Current_Training_Set opt
Left Join [BH_DATAWAREHOUSE].[dbo].[CDS_OP_ALL] cds						on cds.[CDS_OPA_ID] = opt.[CDS OPA ID]
left join [BH_REFERENCE].[dbo].[Lkp_Grid_All] gg		
	on REPLACE(CONVERT(varchar, TRIM(cds.[Usual_Address_PostCode])),' ','') = REPLACE(CONVERT(varchar, TRIM(gg.PostCode_Varchar)),' ','') 
left join [BH_INFORMATION].[LIVE\TopuriaJ].[Clinic_Coordinates] ccw		on ccw.Site_CD = CASE WHEN cds.Locn_Site_Cd = 'R8T1Q' THEN 'R1HKH'
																								ELSE cds.Locn_Site_Cd end




Drop table if exists [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage]	

Select ts.*,
	Ambulance_Score,
	Patient_Canx_Score,
	Hosp_Canx_Score,
	DNA_Score,
	Attend_Score,
	Attend_Last_Five_Years,
	DNA_Last_Five_Years,
	Hosp_Canx_Last_Five_Years,
	Patient_Canx_Last_Five_Years,
	op_score.Total_Appointments_Last_Five_Years,
	distance_score.Distance_To_Apppointment,
	Usual_Post_Code
into [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage]
from #Current_Training_Set ts
	Left Join [BH_INFORMATION].[dbo].[WX_OP_Training_OP_Scores]			op_score	on op_score.OPA_Id = ts.OPA_Id 
	Left Join [BH_INFORMATION].[dbo].[WX_OP_Training_Ambulance_Scores]	amb_score	on amb_score.OPA_Id = ts.OPA_Id
	Left Join [BH_INFORMATION].[dbo].[WX_OP_Training_Distance_Scores]	distance	on distance_score.[CDS OPA ID] = ts.OPA_Id



--Select top 10 * from [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] where Ambulance_Score IS NOT NULL


