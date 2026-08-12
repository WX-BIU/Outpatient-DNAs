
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

SET NOCOUNT ON;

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
	[Activity Date] > getdate()
	and [Activity Date] < getdate() + (6*7)
	and [Attended or Did Not Attend] <> 'Cancelled'
--[Person Id] = '54208892'
--and [CDS OPA ID] = 'BR1H00698355324'
--and opa.[Site For Reporting] = 'Whipps Cross'
--and [Attended or Did Not Attend Code] IN (5,6,7,3) -- Only include DNAs / Attends
--and Specialty = 'Ophthalmology'

--Select min([Activity_Date]), max([Activity_Date]) from  #appointments




Drop table if exists [BH_INFORMATION].[dbo].[Trust_Future_Appointments]

Select *
into [BH_INFORMATION].[dbo].[Trust_Future_Appointments]
from #appointments

CREATE INDEX IX_appointments_Person_Id ON [BH_INFORMATION].[dbo].[Trust_Future_Appointments] (Person_Id);
CREATE INDEX IX_appointments_CDS_OPA_ID ON [BH_INFORMATION].[dbo].[Trust_Future_Appointments] (CDS_OPA_ID);

Drop table if exists #apc_temp

Select
	apc.[CDS APC ID],
	apc.[Discharge Date],
	apc.[Person ID]
Into #apc_temp
from [BH_REPORTING].[main].[APC_Daily] apc
Where Exists (Select 1
	from #appointments
	where #appointments.Person_Id = apc.[Person ID]
		and apc.[Discharge Date] > dateadd(year,-3,getdate())
	) and [Last Episode Flag] = 'Y'

CREATE INDEX IX_apc_Person_Id ON #apc_temp ([Person Id]);
CREATE INDEX IX_apc_Discharge_Date ON #apc_temp ([CDS APC ID]);


Drop table if exists #coding

--extract coding for old IP for patients with a spell of interest
Select
	Spell.[CDS APC ID] as CDS_APC_ID
	  , spell.[Discharge Date] as Disch_Dt
	  , diag.[ICD_Diagnosis_Cd]
	  , a.[CDS OPA ID]
	  , a.Person_Id
	  , a.Activity_Date
	  , CASE WHEN diag.[ICD_Diagnosis_Cd] like '*I21*'
		or diag.[ICD_Diagnosis_Cd]  like '*I22*'
		or diag.[ICD_Diagnosis_Cd] like '*I252*' 
				THEN 1 
				ELSE 0 end AS Code_Myocardial_Infarction
	 , CASE WHEN diag.[ICD_Diagnosis_Cd] in ('I099','I110','I130','I132',
	 							'I255', 'I420', 'I425','I426',
	 							'I427','I428','I429','I43','P290')
		or diag.[ICD_Diagnosis_Cd]  like '*I50*' 
				THEN 1
				ELSE 0 end as Code_Congestive_Heart_Failure

	, CASE WHEN diag.[ICD_Diagnosis_Cd] in ('I731','I738','I739','I771','I790','I792','K551','K558','K559','Z958','Z959')
		or diag.[ICD_Diagnosis_Cd] like '*I70*'
		or diag.[ICD_Diagnosis_Cd] like '*I71*'
				THEN 1 
				ELSE 0 end as Code_Peripheral_Vascular_Disease
	, CASE WHEN  diag.[ICD_Diagnosis_Cd] like '*G45*'
		or diag.[ICD_Diagnosis_Cd] like  '*G46*'
		or diag.[ICD_Diagnosis_Cd] = 'H340'
		or diag.[ICD_Diagnosis_Cd] like '*I6*'
				THEN 1 
				ELSE 0 end as Code_Cerebrovascular_Disease

	, CASE WHEN diag.[ICD_Diagnosis_Cd] in ('F051','G311')
		or diag.[ICD_Diagnosis_Cd] like '*F00*'
		or diag.[ICD_Diagnosis_Cd] like '*F01*'
		or diag.[ICD_Diagnosis_Cd] like '*F02*'
		or diag.[ICD_Diagnosis_Cd] like '*F03*'
		or diag.[ICD_Diagnosis_Cd] like '*G30*'
				THEN 1
				ELSE 0 end as Code_Dementia

	, CASE WHEN  diag.[ICD_Diagnosis_Cd]  in ('I278','I279','J684','J701','J703')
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

	, CASE WHEN diag.[ICD_Diagnosis_Cd]  in ('M315','M351','M353','M360')
		or diag.[ICD_Diagnosis_Cd] like '*M05*'
		or diag.[ICD_Diagnosis_Cd] like '*M06*'
		or diag.[ICD_Diagnosis_Cd] like '*M33*'
		or diag.[ICD_Diagnosis_Cd] like '*M34*'
		or diag.[ICD_Diagnosis_Cd] like '*M32*'
				THEN 1 
				ELSE 0 end as Code_Rheumatic_Disease

	, CASE WHEN diag.[ICD_Diagnosis_Cd] like '*K25*'
		or diag.[ICD_Diagnosis_Cd] like '*K26*'
		or diag.[ICD_Diagnosis_Cd] like '*K27*'
		or diag.[ICD_Diagnosis_Cd] like '*K28*'
				THEN 1 
				ELSE 0 end as Code_Peptic_Ulcer_Disease

	, CASE WHEN diag.[ICD_Diagnosis_Cd]  in ('K700','K701','K702','K703','K709','K713','K714',
											'K715','K717','K760','K762','K763','K764','K768',
											'K769','Z944')
		or diag.[ICD_Diagnosis_Cd] like '*B18*'
		or diag.[ICD_Diagnosis_Cd] like '*K73*'
		or diag.[ICD_Diagnosis_Cd] like '*K74*'
		THEN 1 
		ELSE 0 end as Code_Mild_Liver_Disease

	, CASE WHEN diag.[ICD_Diagnosis_Cd]  in ('E100','E101','E106','E108',
								'E109','E110','E111','E116', 
								'E118','E119','E120','E121',
								'E126','E128','E129','E130',
								'E131','E136','E138','E139',
								'E140','E141','E146','E148',
								'E149')
		THEN 1 
		ELSE 0 end as Code_Diabetes_Without_Chronic_Complication

	, CASE WHEN diag.[ICD_Diagnosis_Cd]  in ('E102','E103','E104','E105','E107',
								'E112','E113','E114','E115','E117',
								'E122','E123','E124','E125','E127',
								'E132','E133','E134','E135','E137',
								'E142','E143','E144','E145','E147')
		THEN 1 
		ELSE 0 end as Code_Diabetes_With_Chronic_Complication

	, CASE WHEN diag.[ICD_Diagnosis_Cd]  in ('G041','G114','G801','G802','G830','G831','G832','G833','G834','G839')
		or diag.[ICD_Diagnosis_Cd] like '*G81*'
		or diag.[ICD_Diagnosis_Cd] like '*G82*'
		THEN 1 
		ELSE 0 end as Code_Hemiplegia_Or_Paraplegia

	, CASE WHEN diag.[ICD_Diagnosis_Cd]  in ('I120','I131','N032','N033','N034',
	  							'N035','N036','N037','N052','N053',
	  							'N054','N055','N056','N057','N250','Z490','Z491','Z492',
	  							'Z940','Z992')
		or diag.[ICD_Diagnosis_Cd] like '*N19*'
		or diag.[ICD_Diagnosis_Cd] like	'*N18*'
		THEN 1 
		ELSE 0 end as Code_Renal_Disease

	, CASE WHEN diag.[ICD_Diagnosis_Cd]  like '*C0*'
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
	
	, CASE WHEN diag.[ICD_Diagnosis_Cd]  in ('I850','I859','I864','I982','K704',
							'K711','K721','K729','K765','K766','K767')
		THEN 1 
		ELSE 0 end as Code_Moderate_or_Severe_Liver_Disease

	, CASE WHEN diag.[ICD_Diagnosis_Cd] like '*C77*'
		or diag.[ICD_Diagnosis_Cd] like '*C78*'
		or diag.[ICD_Diagnosis_Cd] like '*C79*'
		or diag.[ICD_Diagnosis_Cd] like '*C80*'
		THEN 1 
		ELSE 0 end as Code_Metastatic_Solid_Tumour


	, CASE WHEN diag.[ICD_Diagnosis_Cd] like '*B20*'
		or diag.[ICD_Diagnosis_Cd] like '*B21*'
		or diag.[ICD_Diagnosis_Cd] like '*B22*'
		or diag.[ICD_Diagnosis_Cd] like '*B24*'
		THEN 1 
		ELSE 0 end as Code_AIDS_HIV,
	Tail.Encounter_ID
into #coding
from #appointments a
	Left Join #apc_temp										spell on a.Person_Id = spell.[Person Id]
		and spell.[Discharge Date] 
				between DATEADD(month,-24,a.Activity_Date) 
					and a.Activity_Date
	Left join [BH_DATAWAREHOUSE].[dbo].[CDS_APC_ICD_DIAG]	diag on diag.[CDS_APC_ID] = spell.[CDS APC ID]
	Left join [BH_DATAWAREHOUSE].[dbo].[CDS_APC_TAIL]		tail on tail.CDS_APC_ID = spell.[CDS APC ID]

--Select top 100  * from #coding

Drop table if exists #calcs

--Sum up charlston scores	
select
	[CDS_APC_ID],
	[CDS OPA ID],
	--Activity_Date,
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
group by [CDS_APC_ID],Encounter_ID,[CDS OPA ID];

--Select top 20  * from #calcs
--Select count(*) from #calcs

CREATE INDEX IX_calcs_CDS_OPA_ID ON #calcs ([CDS OPA ID]);
CREATE INDEX IX_calcs_CDS_APC_ID ON #calcs (CDS_APC_ID);



Drop table if exists #historic_IP

-- Add on the age element to the Charlston index

Select
	-- app.[CDS OPA ID] 
	app.Activity_Date as OP_Appointment_Date
	  , a.*
	  , apc.*
	  , Charlston_Raw + 
			CASE WHEN [Age on Admission] < 50 THEN 0
					WHEN  [Age on Admission]  < 60 THEN 1
					WHEN  [Age on Admission]  < 70 THEN 2
					WHEN  [Age on Admission]  < 80 THEN 3
					WHEN  [Age on Admission]  > 80 THEN 4 
				END as Charlston
into #historic_IP
from #appointments app
	Left Join #calcs a on a.[CDS OPA ID] = app.[CDS OPA ID]
	Left Join [BH_REPORTING].[main].[APC_Daily] apc on apc.[CDS APC ID] = a.CDS_APC_ID
		and apc.[Last Episode Flag] = 'Y'
Where apc.[Encounter ID] IS NOT NULL

--Select  * from #historic_IP

CREATE INDEX IX_apc_CDS_Id ON #historic_IP ([CDS APC ID]);
CREATE INDEX IX_apc_Encounter ON #historic_IP (Encounter_ID);

--select top 10 * from #historic_IP

Drop table if exists [BH_INFORMATION].[dbo].[Trust_OP_Future_Historic_IP];

-- Create a link between the outpatient appointment and any inpatient interaction in the last 24 months
Select
	[CDS OPA ID] as [CDS_OPA_ID],
	hist_ip.*,
	ROW_NUMBER() 
			OVER(Partition by [CDS OPA ID]
				ORDER BY  [Discharge Date] DESC) as n
into [BH_INFORMATION].[dbo].[Trust_OP_Future_Historic_IP]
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


Drop table if exists [BH_INFORMATION].[dbo].[Trust_OP_Future_Historic_Charlston_Score]

Select *
INTO [BH_INFORMATION].[dbo].[Trust_OP_Future_Historic_Charlston_Score]
from #Avg_Charlston_Score

Drop table if exists [BH_INFORMATION].[dbo].[Trust_OP_Future_Max_NEWS]

Drop table if exists #hist_max_NEWS
-- highest NEWS score of any inpatient spell that has occured within the last 24 months
Select
	hip.[CDS OPA ID],
	max(vital.[EWS Total]) as Max_NEWS_Last_24_Months
into [BH_INFORMATION].[dbo].[Trust_OP_Future_Max_NEWS]
from #historic_IP hip
	Left join BH_INFORMATION.dbo.Vw_SBH_IP_ED_Vital_Signs_TBL vital on vital.Encounter_ID  = hip.Encounter_ID
group by hip.[CDS OPA ID];


--select * from [BH_INFORMATION].[dbo].[WX_OP_Training_Historic_Max_NEWS]
--select count(*) from [BH_INFORMATION].[dbo].[WX_OP_Future_Historic_IP]

--select top 10 * from #historic_IP

drop table if exists #frailmax;
drop table if exists [BH_INFORMATION].[dbo].Trust_OP_Future_Max_Frail;

--highest fraility score
Select
	hip.[CDS OPA ID] as CDS_OPA_ID,
	MAX(CASE 
		WHEN TRY_CONVERT(INT, left([EVENT_RESULT_TXT],1)) IS NOT NULL
			THEN TRY_CONVERT(INT, left([EVENT_RESULT_TXT],1))
			ELSE NULL END) as Rockwood_Int_Max
into [BH_INFORMATION].[dbo].[Trust_OP_Future_Max_Frail]
from #historic_IP hip
	Left join [BH_DATAWAREHOUSE].[dbo].[PI_CDE_CLINICAL_EVENT] ce WITH (NOLOCK) on ce.ENCNTR_ID = hip.Encounter_ID
		and ce.[event_cd] = '487783845'
Where  
	EXISTS (Select 1
	from #historic_IP
	where #historic_IP.Encounter_ID = ce.ENCNTR_ID)
	and ce.[event_tag_txt] in ('1. Very fit', 
								'2. Well', 
								'3. Managing well', 
								'4. Vulnerable', 
								'5. Mildly frail', 
								'6. Moderately frail', 
								'7. Severely frail',
								'8. Very severely frail', 
								'9. Terminally ill')
group by hip.[CDS OPA ID];

--- RUNNNING HERE

drop table if exists #frail_last;

--latest fraility score
SELECT
	hip.CDS_OPA_ID,
	ce.[CLIN_SIGNIFICANCE_DT_TM],
	TRY_CONVERT(INT, Left([EVENT_RESULT_TXT],1))	as Rockwood_Score,
	ROW_NUMBER() OVER(PARTITION BY Encounter_ID 
		ORDER BY ce.[CLIN_SIGNIFICANCE_DT_TM] DESC) as rNum
into #frail_last
from [BH_INFORMATION].[dbo].[Trust_OP_Future_Historic_IP] hip
	Left join [BH_DATAWAREHOUSE].[dbo].[PI_CDE_CLINICAL_EVENT] ce WITH (NOLOCK) on ce.ENCNTR_ID = hip.Encounter_ID
		and ce.[event_cd] = '487783845'
Where  ce.[event_tag_txt] in ('1. Very fit', '2. Well', '3. Managing well', '4. Vulnerable', '5. Mildly frail'
										, '6. Moderately frail', '7. Severely frail','8. Very severely frail', '9. Terminally ill')

Drop table if exists [BH_INFORMATION].[dbo].[Trust_OP_Future_Historic_Last_Frail]
Select *
into [BH_INFORMATION].[dbo].[Trust_OP_Future_Historic_Last_Frail]
from #frail_last



/*********** STEP 2 *************/
--/***************HISTORIC INPATIENT DATA**********/

Drop table if exists #Future_OP_Set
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
      , [Episode Id]
      , [Fin Number]
      , [Visit Id]
      , opa.[CDS Record Type]
      , opa.[Activity Date]
      , [Age on Appointment]
      , opa.[Gender]
      , opa.[Site for Reporting]
      , opa.[Site Physical]
      , opa.[Site Responsible]
      , opa.[Site Original]
      , opa.[Division]
      , opa.[Sub-Division 1]
      , opa.[Specialty] as Spec
      , [Administrative Category]
      , [Appointment Type]
      , [Appointment Location Text]
      , [Appointment Location]
      , [First Attendance]
      , [Attendance Mode]
      , [Communication Method]
      , [Slot Type]
      , [Slot Template]
      , [Slot Template Calculated]
      , [Slot Start DateTime]
      , [Slot Duration Mins]
      , [Slot Status]
      , [Appointment Status]
      , [Resource]
      , [Resource Type]
      , [Attended or Did Not Attend Code]
      , [Attended or Did Not Attend]
      , [Attendance Outcome]
      , opa.[Consultant Code]
      , opa.[Consultant]
      , [Lead Clinician Type]
      , opa.[Main Specialty]
      , opa.[Treatment Function]
      , opa.[Local Sub Specialty Code]
      , opa.[Local Sub Specialty]
      , [Booking Date]
      , [Booking Staff]
      , [Days from Booking to Appointment]
      , [Weeks from Booking to Appointment]
      , [Last DNA Cancel DateTime]
      , opa.[Resident CCG]
      , opa.[GP Code]
      , opa.[GP Practice Code]
      , opa.[Responsible CCG]
      , [Overseas Visitor Status Code]
      , [Referral Received Datetime]
      , [Referral Source]
      , [Referral Priority Code]
      , [Referral Priority]
      , [UBRN]
      , [Referral Service Type Request]
      , [Days Wait from Referral]
      , opa.[Referring Consultant Code]
      , opa.[Provider Org Code]
      , opa.[Provider Org]
      , [RTT Status Code]
      , opa.[RTT Status]
      , [RTT Status Group]
      , opa.[Patient Pathway Id]
      , opa.[Patient Pathway Org Code]
      , opa.[Commissioner Org]
      , opa.[Commissioner Serial No]
      --,[NHS Service Agreement No]
      , [Created By]
      , [Last Updated By]
      , [SUS Is Valid]
      , opa.[Record Update Date]


	, '>>>>>>>> IP DATA >>>>>>>>>>>>'			    as '>>>>>>>> IP DATA >>>>>>>>>>>>',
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
FROM [BH_INFORMATION].[dbo].[Trust_Future_Appointments]   								app
	left join [BH_REPORTING].[main].[OPA_Daily]											opa on opa.[CDS OPA ID] = app.CDS_OPA_ID
	left join [BH_INFORMATION].[dbo].[Trust_OP_Future_Historic_IP]							ld on ld.CDS_OPA_ID = app.CDS_OPA_ID
		and ld.n = 1
	Left Join [BH_INFORMATION].[dbo].[Trust_OP_Future_Historic_Charlston_Score] 	h_c ON h_c.[CDS OPA ID] = app.[CDS OPA ID]
	left join [BH_INFORMATION].[dbo].[Trust_OP_Future_Max_NEWS]			high_NEWS ON high_NEWS.[CDS OPA ID] = app.CDS_OPA_ID
	Left join [BH_INFORMATION].[dbo].[Trust_OP_Future_Max_Frail]			max_Frail ON max_Frail.CDS_OPA_ID = app.CDS_OPA_ID;

--Select top 1000 Latest_IP_Enc_id from #Current_Training_Set

CREATE INDEX IX_Current_Training_Set_Person_Id			ON #Current_Training_Set ([Person_Id]);
CREATE INDEX IX_Current_Training_Set_CDS_OPA_ID			ON #Current_Training_Set (CDS_OPA_ID);
CREATE INDEX IX_Current_Training_Set_Activity_Date		ON #Current_Training_Set (Activity_Date);
CREATE INDEX IX_Current_Training_Set_MRN				ON #Current_Training_Set (MRN);
CREATE INDEX IX_Current_Training_Set_Latest_IP_Enc_id	ON #Current_Training_Set (Latest_IP_Enc_id);

Select min(Activity_Date), max(Activity_Date)
from #Current_Training_Set
Select count(*)
from #Current_Training_Set

Drop table if exists [BH_INFORMATION].[dbo].[Trust_OP_Future_OP_Scores];

With
	GAP
	as
	(
		Select
			opa.[CDS OPA ID],
			opa.[activity date],
			DATEDIFF(day,opa.[Activity Date], 
		getdate()) as Days_Between_Appointment_and_Today,
			1/SQRT(DATEDIFF(day,opa.[Activity Date], getdate())) as Score
		from [BH_REPORTING].[main].[OPA_Daily] opa
		Where EXISTS (Select [Person Id]
			from #Current_Training_Set ts
			where ts.[Person Id] = opa.[Person Id])
			and opa.[Activity Date] < getdate()-1
			and opa.[Activity Date] >= DATEADD(year,-5,getdate())
			and opa.[Attended or Did Not Attend Code] in (2,3,4,5,6,7)
			and opa.[Site For Reporting] = 'Whipps Cross'
	)
Select
	ts.OPA_Id,
	count(opa.[Attended or Did Not Attend Code])									as Total_Appointments_Last_Five_Years,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] = 2 THEN 1 else 0 end) 		as Patient_Canx_Last_Five_Years,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] = 4 THEN 1 else 0 end) 		as Hosp_Canx_Last_Five_Years,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] in (5,6) THEN 1 else 0 end) as Attend_Last_Five_Years,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] in (3,7) THEN 1 else 0 end) as DNA_Last_Five_Years,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] = 2 
		THEN Score  
		else 0 end)														as Patient_Canx_Score,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] = 4 
		THEN Score  
		else 0 end)														as Hosp_Canx_Score,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code]  in (5,6) 
		THEN Score  
		else 0 end)														as Attend_Score,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] in (3,7) 
		THEN Score  
		else 0 end)														as DNA_Score
into [BH_INFORMATION].[dbo].[Trust_OP_Future_OP_Scores]
from #Current_Training_Set ts
	Left Join [BH_REPORTING].[main].[OPA_Daily] opa on opa.[Person Id] = ts.[Person ID]
		and opa.[Activity Date] < ts.Activity_Date
		and opa.[Activity Date] >= DATEADD(year,-5,ts.Activity_Date)
	Left Join GAP on GAP.[CDS OPA ID] = opa.[CDS OPA ID]
Group by ts.OPA_Id


Drop table if exists [BH_INFORMATION].[dbo].[Trust_OP_Future_Ambulance_Scores]

Select
	ts.[CDS OPA ID] as OPA_Id,
	sum(1/SQRT(DATEDIFF(day,ae.[Arrival Date], getdate()))) as Ambulance_Score
into [BH_INFORMATION].[dbo].[Trust_OP_Future_Ambulance_Scores]
from #Current_Training_Set ts
	Left Join [BH_REPORTING].[main].[AE_Daily] ae on ae.[Person ID] = ts.[Person_ID]
		and ae.[Arrival Date] >= DATEADD(year,-5,ts.Activity_Date)
		and ae.[Arrival Mode CDS] = 'Ambulance'
Group by ts.[CDS OPA ID]




Drop table if exists [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage]

-- Tip 8: build the empty table first (TOP 0), then INSERT ... WITH (TABLOCK) instead of
-- SELECT INTO, to minimise logging on this large table.
Select top 0
	ts.*,
	Ambulance_Score,
	Patient_Canx_Score,
	Hosp_Canx_Score,
	DNA_Score,
	Attend_Score,
	Attend_Last_Five_Years,
	DNA_Last_Five_Years,
	Hosp_Canx_Last_Five_Years,
	Patient_Canx_Last_Five_Years,
	op_score.Total_Appointments_Last_Five_Years
into [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage]
from #Current_Training_Set ts
	Left Join [BH_INFORMATION].[dbo].[Trust_OP_Future_OP_Scores] op_score on op_score.OPA_Id = ts.OPA_Id
	Left Join [BH_INFORMATION].[dbo].[Trust_OP_Future_Ambulance_Scores] amb_score on amb_score.OPA_Id = ts.OPA_Id

INSERT INTO [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] WITH (TABLOCK)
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
	op_score.Total_Appointments_Last_Five_Years
from #Current_Training_Set ts
	Left Join [BH_INFORMATION].[dbo].[Trust_OP_Future_OP_Scores] op_score on op_score.OPA_Id = ts.OPA_Id
	Left Join [BH_INFORMATION].[dbo].[Trust_OP_Future_Ambulance_Scores] amb_score on amb_score.OPA_Id = ts.OPA_Id



Drop table if exists [BH_INFORMATION].[dbo].[WX_OP_Future_Distance_Scores]

Select
	ts.[CDS OPA ID] as CDS_OPA_ID,
	REPLACE(CONVERT(varchar, 
		TRIM(cds.[Usual_Address_PostCode])),' ','') as Usual_Post_Code,
	ROUND(SQRT(SQUARE(gg.[OSEAST1m] - ccw.[OSEAST1m])
		+SQUARE(gg.[OSNRTH1M] - ccw.[OSNRTH1M]))/100,0)*100 as Distance_To_Apppointment
into [BH_INFORMATION].[dbo].[WX_OP_Future_Distance_Scores]
FROM #Current_Training_Set ts
	Left Join [BH_DATAWAREHOUSE].[dbo].[CDS_OP_ALL] cds on cds.[CDS_OPA_ID] = ts.[CDS OPA ID]
	left join [BH_REFERENCE].[dbo].[Lkp_Grid_All] gg
	on REPLACE(CONVERT(varchar, TRIM(cds.[Usual_Address_PostCode])),' ','') = REPLACE(CONVERT(varchar, TRIM(gg.PostCode_Varchar)),' ','')
	left join [BH_INFORMATION].[LIVE\TopuriaJ].[Clinic_Coordinates] ccw on ccw.Site_CD = CASE WHEN cds.Locn_Site_Cd = 'R8T1Q' THEN 'R1HKH'
																								ELSE cds.Locn_Site_Cd end



-- select top 100 * from [BH_INFORMATION].[dbo].[WX_OP_Future_Set_Stage] 
-- Where Latest_IP_Enc_id IS NOT NULL

/**************** Stage 2 of Outpatient dataset *****************/


/*

Use data created by stage 1 [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] to add in 
other service usage such at A&E, LoS, Problem lists, Imaging and blood results

Store into [BH_INFORMATION].[dbo].[WX_Outpatient_Training_Dataset]
*/


--Select * from [BH_INFORMATION].[dbo].[WX_OP_Training_Set]

Drop table if exists #Patient_History

--AE Attends last 12 months
Select
	ts.CDS_OPA_ID,
	count(ae.[Arrival DateTime])			as AE_Attended_All_Types_12mths,
	count(ae.[DTA DateTime])				as AE_Decisions_to_Admit_12mths,
	AVG(ae.[Time In Department (Mins)])		as Avg_AE_Time_12Mths,
	STDev(ae.[Time In Department (Mins)])	as Std_AE_Time_12Mths,
	sum(ae.[Time In Department (Mins)])		as AE_Total_Time_12Mths
into #Patient_History
from [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] ts
	left join [BH_REPORTING].[main].[AE_Daily]						ae on ae.[Person ID] = ts.[Person ID]
		and ae.[Arrival Date] between DATEADD(month, -12,ts.Activity_Date) and DATEADD(day,-1,ts.Activity_Date)
group by ts.CDS_OPA_ID;

Drop table if exists [BH_INFORMATION].[dbo].[Trust_OP_Future_Patient_History]
Select *
into [BH_INFORMATION].[dbo].[Trust_OP_Future_Patient_History]
from #Patient_History

--Select * from [BH_INFORMATION].[dbo].[WX_OP_Training_Patient_History]


-- IP admissions last 12 months

Drop table if exists #LoS_History

Select
	ts.CDS_OPA_ID,
	count(ip.[Activity Date])			as Total_Admissions,
	sum([Spell LOS])					as Total_Bed_Days_12mths,
	avg(CAST([Spell LOS] as float))		as Avg_LoS_Last_12mths,
	stdev([Spell LOS])					as StDev_LoS_12mths
into #LoS_History
from [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] ts
	left join [BH_REPORTING].[main].[APC_Daily]				ip on ip.[Person ID] = ts.[Person ID]
		and ip.[Admission Date] between DATEADD(month, -12,ts.Activity_Date) and DATEADD(day,-1,ts.Activity_Date)
		and ip.[Last Episode Flag] = 'Y'
group by ts.CDS_OPA_ID;

Drop table if exists [BH_INFORMATION].[dbo].[Trust_OP_Future_LoS_History]
Select *
into [BH_INFORMATION].[dbo].[Trust_OP_Future_LoS_History]
from #LoS_History

--Select * from [BH_INFORMATION].[dbo].[WX_OP_Training_LoS_History]


-- Extract patient problem list
Drop table if exists  #Patient_Problems
Drop table if exists  #Distinct_Problems

SELECT DISTINCT
	ts.CDS_OPA_ID,
	ts.[Person_Id],
	TRIM([Problem]) as p
into #Distinct_Problems
FROM [BH_DATAWAREHOUSE].[dbo].[PC_PROBLEMS] prob
	Left Join [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] ts on ts.[Person ID] = prob.Person_Id
Where 
	prob.Status_Date <= ts.Activity_Date
	and prob.Status_Lifecycle <> 'Canceled'
	and prob.Status_Lifecycle = 'Active'


SELECT
	CDS_OPA_ID
	, string_agg(p,', ') as Problem_List
into #Patient_Problems
FROM #Distinct_Problems
Group by  CDS_OPA_ID;

Drop table if exists [BH_INFORMATION].[dbo].[Trust_OP_Future_Problems]

Select *
into [BH_INFORMATION].[dbo].[Trust_OP_Future_Problems]
from #Patient_Problems


-- Extract imaging activity
Drop table if exists #imaging

SELECT [MRNNumber],
	ts.[CDS OPA ID] as OPA_ID,
	im.ExamName,
	count(im.Activity_Type) as im_counter
into #imaging
FROM [BH_IMAGING].[dbo].[Vw_BartsActivity] im
	Left Join [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] ts on ts.MRN  = im.MRNNumber
Where im.Status = 'Completed'
	and im.ExamName in ('CT Chest/Abdomen/Pelvis + Contrast',
		'CT Chest/Abdomen/Pelvis','CT Neck/Chest/Abdomen/Pelvis',
		'CT Neck/Chest/Abdomen/Pelvis + Contrast','CT Chest/Abdomen + Contrast',
		'CT Chest and abdomen','CT Abdomen and pelvis',
		'CT Abdomen and pelvis with contrast','CT Neck/Chest/Abdomen',
		'CT Neck/Chest/Abdomen + Contrast','CT Angiogram aorta','CT Chest',
		'CT Chest with contrast','CT Chest low dose','CT Chest high resolution',
		'US Cardiac Echo Transthoracic','US Cardiac Echo Complex Congenital',
		'US Cardiac Echo Stress','CT Angiogram pulmonary','CT Angiogram lower limb Both',
		'CT Abdomen','CT Pelvis','CT Abdomen with contrast','CT Guided Biopsy Abdomen',
		'CT Guided Drainage Abdomen','US Cardiac Echo Transoesophageal','CT Guided Biopsy Pelvis',
		'CT Pelvis with contrast'
		)
	and im.ExamStartDate > DATEADD(year, -1,ts.Activity_Date)
	and ts.MRN IS NOT NULL
--and im.MRNNumber = '2665692'
group by MRNNumber, im.ExamName,ts.[CDS OPA ID];

Drop table if exists #imaging_pivot;

SELECT
	OPA_ID,
	[CT Chest/Abdomen/Pelvis + Contrast],
	[CT Chest/Abdomen/Pelvis], [CT Neck/Chest/Abdomen/Pelvis],
	[CT Neck/Chest/Abdomen/Pelvis + Contrast], [CT Chest/Abdomen + Contrast],
	[CT Chest and abdomen], [CT Abdomen and pelvis],
	[CT Abdomen and pelvis with contrast], [CT Neck/Chest/Abdomen],
	[CT Neck/Chest/Abdomen + Contrast], [CT Angiogram aorta], [CT Chest],
	[CT Chest with contrast], [CT Chest low dose], [CT Chest high resolution],
	[US Cardiac Echo Transthoracic], [US Cardiac Echo Complex Congenital],
	[US Cardiac Echo Stress], [CT Angiogram pulmonary], [CT Angiogram lower limb Both],
	[CT Abdomen], [CT Pelvis], [CT Abdomen with contrast], [CT Guided Biopsy Abdomen],
	[CT Guided Drainage Abdomen], [US Cardiac Echo Transoesophageal], [CT Guided Biopsy Pelvis],
	[CT Pelvis with contrast]
into #imaging_pivot
FROM
	#imaging

PIVOT
(
    SUM(im_counter)
    FOR ExamName IN ([CT Chest/Abdomen/Pelvis + Contrast],
		[CT Chest/Abdomen/Pelvis],
		[CT Neck/Chest/Abdomen/Pelvis],
		[CT Neck/Chest/Abdomen/Pelvis + Contrast],
		[CT Chest/Abdomen + Contrast],
		[CT Chest and abdomen],[CT Abdomen and pelvis],
		[CT Abdomen and pelvis with contrast],[CT Neck/Chest/Abdomen],
		[CT Neck/Chest/Abdomen + Contrast],[CT Angiogram aorta],[CT Chest],
		[CT Chest with contrast],[CT Chest low dose],[CT Chest high resolution],
		[US Cardiac Echo Transthoracic],[US Cardiac Echo Complex Congenital],
		[US Cardiac Echo Stress],[CT Angiogram pulmonary],[CT Angiogram lower limb Both],
		[CT Abdomen],[CT Pelvis],[CT Abdomen with contrast],[CT Guided Biopsy Abdomen],
		[CT Guided Drainage Abdomen],[US Cardiac Echo Transoesophageal],[CT Guided Biopsy Pelvis],
		[CT Pelvis with contrast])
) AS PivotTable

Drop table if exists [BH_INFORMATION].[dbo].[Trust_OP_Future_Imaging]
Select *
into [BH_INFORMATION].[dbo].[Trust_OP_Future_Imaging]
from #imaging_pivot


/******** Step 3 ****************/


/*********************************/

-- Main Load

DROP TABLE IF EXISTS [BH_INFORMATION].[dbo].[Trust_Outpatient_Future_Dataset];

--Select top 10 * from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT 

DROP TABLE IF EXISTS #Relevant_Clinical_Events

SELECT
	ENCNTR_ID,
	EVENT_CD,
	EVENT_PERFORMED_DT_TM,
	EVENT_RESULT_TXT,
	EVENT_RESULT_NBR,
	EVENT_END_DT_TM
INTO #Relevant_Clinical_Events
FROM BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT pce
WHERE pce.EVENT_CD IN (
		'219483877',
		'219483968',
		'6374207',
		'6375378',
		'6374572',
		'6373335',
		'6371884',
		'6373053',
		'219485268',
		'6374132',
		'6374209',
		'71834754',
		'71834943',
		'6372304')
	AND EXISTS (
    SELECT 1
	FROM [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs
	WHERE cs.Latest_IP_Enc_id = pce.ENCNTR_ID
);

CREATE INDEX IX_Relevant_Clinical_Events ON #Relevant_Clinical_Events (ENCNTR_ID, EVENT_CD, EVENT_PERFORMED_DT_TM);



-- Tip 4/2: the original script ran ~25 CTEs against the same base tables inside one mega query.
-- The optimiser treats each CTE reference as a fresh subquery, so PI_CDE_CLINICAL_EVENT and
-- Medication_Orders were each scanned many times over. Materialise each result into an indexed
-- temp table instead, so every intermediate result is computed once and joined cheaply below.

Drop table if exists #Weight_Measured
Select ENCNTR_ID,
	EVENT_PERFORMED_DT_TM,
	ROW_NUMBER() OVER(Partition by ENCNTR_ID ORDER BY EVENT_PERFORMED_DT_TM DESC) as n,
	EVENT_RESULT_TXT
into #Weight_Measured
from #Relevant_Clinical_Events
	INNER JOIN [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs on cs.Latest_IP_Enc_id = ENCNTR_ID
Where EVENT_CD = '71834943'
CREATE INDEX IX_Weight_Measured ON #Weight_Measured (ENCNTR_ID, n);

Drop table if exists #Height_Measured
Select ENCNTR_ID,
	EVENT_PERFORMED_DT_TM,
	ROW_NUMBER() OVER(Partition by ENCNTR_ID ORDER BY EVENT_PERFORMED_DT_TM DESC) as n,
	EVENT_RESULT_TXT
into #Height_Measured
from #Relevant_Clinical_Events
	INNER JOIN [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs on cs.Latest_IP_Enc_id = ENCNTR_ID
Where EVENT_CD = '71834754'
CREATE INDEX IX_Height_Measured ON #Height_Measured (ENCNTR_ID, n);

Drop table if exists #Red_Blood_Count
Select ENCNTR_ID,
	count(EVENT_PERFORMED_DT_TM) as n_red_blood
into #Red_Blood_Count
from #Relevant_Clinical_Events
	INNER JOIN [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs on cs.Latest_IP_Enc_id = ENCNTR_ID
Where EVENT_CD = '6372304'
group by ENCNTR_ID
CREATE INDEX IX_Red_Blood_Count ON #Red_Blood_Count (ENCNTR_ID);

Drop table if exists #C_reactive
Select ENCNTR_ID,
	EVENT_END_DT_TM,
	EVENT_RESULT_TXT,
	ROW_NUMBER() OVER(Partition by ENCNTR_ID ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
into #C_reactive
from #Relevant_Clinical_Events
	INNER JOIN [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs on cs.Latest_IP_Enc_id = ENCNTR_ID
Where EVENT_CD = '6374209'
	and EVENT_RESULT_TXT IS NOT NULL
CREATE INDEX IX_C_reactive ON #C_reactive (ENCNTR_ID, n);

Drop table if exists #Haemo
Select ENCNTR_ID,
	EVENT_END_DT_TM,
	EVENT_RESULT_TXT,
	ROW_NUMBER() OVER(Partition by ENCNTR_ID ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
into #Haemo
from #Relevant_Clinical_Events
	INNER JOIN [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs on cs.Latest_IP_Enc_id = ENCNTR_ID
Where EVENT_CD = '6374132'
	and EVENT_RESULT_TXT IS NOT NULL
CREATE INDEX IX_Haemo ON #Haemo (ENCNTR_ID, n);

Drop table if exists #Lactate
Select ENCNTR_ID,
	EVENT_END_DT_TM,
	EVENT_RESULT_TXT,
	ROW_NUMBER() OVER(Partition by ENCNTR_ID ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
into #Lactate
from #Relevant_Clinical_Events
	INNER JOIN [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs on cs.Latest_IP_Enc_id = ENCNTR_ID
Where EVENT_CD = '219485268'
	and EVENT_RESULT_TXT IS NOT NULL
CREATE INDEX IX_Lactate ON #Lactate (ENCNTR_ID, n);

Drop table if exists #White
Select ENCNTR_ID,
	EVENT_END_DT_TM,
	EVENT_RESULT_TXT,
	ROW_NUMBER() OVER(Partition by ENCNTR_ID ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
into #White
from #Relevant_Clinical_Events
	INNER JOIN [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs on cs.Latest_IP_Enc_id = ENCNTR_ID
Where EVENT_CD = '6373053'
	and EVENT_RESULT_TXT IS NOT NULL
CREATE INDEX IX_White ON #White (ENCNTR_ID, n);

Drop table if exists #Alanine
Select ENCNTR_ID,
	EVENT_END_DT_TM,
	EVENT_RESULT_TXT,
	ROW_NUMBER() OVER(Partition by ENCNTR_ID ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
into #Alanine
from #Relevant_Clinical_Events
	INNER JOIN [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs on cs.Latest_IP_Enc_id = ENCNTR_ID
Where EVENT_CD = '6371884'
	and EVENT_RESULT_NBR IS NOT NULL
CREATE INDEX IX_Alanine ON #Alanine (ENCNTR_ID, n);

Drop table if exists #Trop
Select ENCNTR_ID,
	EVENT_END_DT_TM,
	EVENT_RESULT_TXT,
	ROW_NUMBER() OVER(Partition by ENCNTR_ID ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
into #Trop
from #Relevant_Clinical_Events
	INNER JOIN [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs on cs.Latest_IP_Enc_id = ENCNTR_ID
Where EVENT_CD = '6373335'
	and EVENT_RESULT_TXT IS NOT NULL
CREATE INDEX IX_Trop ON #Trop (ENCNTR_ID, n);

Drop table if exists #Urea
Select ENCNTR_ID,
	EVENT_END_DT_TM,
	EVENT_RESULT_TXT,
	ROW_NUMBER() OVER(Partition by ENCNTR_ID ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
into #Urea
from #Relevant_Clinical_Events
	INNER JOIN [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs on cs.Latest_IP_Enc_id = ENCNTR_ID
Where EVENT_CD = '6374572'
	and EVENT_RESULT_TXT IS NOT NULL
CREATE INDEX IX_Urea ON #Urea (ENCNTR_ID, n);

Drop table if exists #Creatinine
Select ENCNTR_ID,
	EVENT_END_DT_TM,
	EVENT_RESULT_TXT,
	ROW_NUMBER() OVER(Partition by ENCNTR_ID ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
into #Creatinine
from #Relevant_Clinical_Events
	INNER JOIN [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs on cs.Latest_IP_Enc_id = ENCNTR_ID
Where EVENT_CD = '6375378'
	and EVENT_RESULT_TXT IS NOT NULL
CREATE INDEX IX_Creatinine ON #Creatinine (ENCNTR_ID, n);

Drop table if exists #eGFR
Select ENCNTR_ID,
	EVENT_END_DT_TM,
	EVENT_RESULT_TXT,
	ROW_NUMBER() OVER(Partition by ENCNTR_ID ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
into #eGFR
from #Relevant_Clinical_Events
	INNER JOIN [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs on cs.Latest_IP_Enc_id = ENCNTR_ID
Where EVENT_CD = '6374207'
	and EVENT_RESULT_TXT IS NOT NULL
CREATE INDEX IX_eGFR ON #eGFR (ENCNTR_ID, n);

Drop table if exists #POCT_02
Select ENCNTR_ID,
	EVENT_END_DT_TM,
	EVENT_RESULT_TXT,
	ROW_NUMBER() OVER(Partition by ENCNTR_ID ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
into #POCT_02
from #Relevant_Clinical_Events
	INNER JOIN [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs on cs.Latest_IP_Enc_id = ENCNTR_ID
Where EVENT_CD = '219483968'
	and EVENT_RESULT_TXT IS NOT NULL
CREATE INDEX IX_POCT_02 ON #POCT_02 (ENCNTR_ID, n);

Drop table if exists #POCT_C02
Select ENCNTR_ID,
	EVENT_END_DT_TM,
	EVENT_RESULT_TXT,
	ROW_NUMBER() OVER(Partition by ENCNTR_ID ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
into #POCT_C02
from #Relevant_Clinical_Events
	INNER JOIN [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs on cs.Latest_IP_Enc_id = ENCNTR_ID
Where EVENT_CD = '219483877'
	and EVENT_RESULT_TXT IS NOT NULL
CREATE INDEX IX_POCT_C02 ON #POCT_C02 (ENCNTR_ID, n);

-- HbA1c/VB12/Folate/D2/T4 use different EVENT_CDs not covered by #Relevant_Clinical_Events
-- (it was keyed to Latest_IP_Enc_id; these are keyed by Person_Id over a date window) and were
-- each running their own full scan of PI_CDE_CLINICAL_EVENT. Pull the union of those codes for
-- relevant patients once, then derive each result from that smaller, indexed set.
Drop table if exists #Relevant_Clinical_Events_ByPerson
Select
	ev.PERSON_ID,
	ev.ENCNTR_ID,
	ev.EVENT_CD,
	ev.EVENT_PERFORMED_DT_TM,
	ev.EVENT_RESULT_TXT,
	ev.EVENT_RESULT_NBR,
	ev.EVENT_END_DT_TM
into #Relevant_Clinical_Events_ByPerson
from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT ev
Where ev.EVENT_CD IN ('65282299','6372238','6372975','6373555','6372317')
	AND EXISTS (
		Select 1
	from [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] op
	where op.Person_Id = ev.Person_Id
	)
CREATE INDEX IX_Relevant_Clinical_Events_ByPerson ON #Relevant_Clinical_Events_ByPerson (PERSON_ID, EVENT_CD, EVENT_PERFORMED_DT_TM);

Drop table if exists #HbA1c
Select
	op.OPA_Id,
	apc.[Admission Date],
	op.PERSON_ID,
	EVENT_END_DT_TM,
	EVENT_PERFORMED_DT_TM,
	EVENT_RESULT_TXT,
	ROW_NUMBER() OVER(Partition by op.OPA_Id ORDER BY EVENT_PERFORMED_DT_TM DESC) as n
into #HbA1c
from #Relevant_Clinical_Events_ByPerson ev
	INNER Join [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] op on op.Latest_IP_Enc_id = ev.ENCNTR_ID
	Left Join [BH_REPORTING].[main].[APC_Daily] apc on apc.[Person ID] = ev.PERSON_ID
		and apc.[Last Episode Indicator] = 1
		and CAST(apc.[Discharge Date] as DATE) > DATEADD(month,-24,op.[Activity Date])
		and CAST(apc.[Discharge Date] as DATE) < op.[Activity Date]
Where ev.EVENT_CD = '65282299'
	and EVENT_RESULT_TXT IS NOT NULL
	and EVENT_END_DT_TM between DATEADD(Month,-6,apc.[Admission Date]) and COALESCE(apc.[Discharge Date], getdate())
CREATE INDEX IX_HbA1c ON #HbA1c (OPA_Id, n);

Drop table if exists #VB12
Select
	apc.[Encounter ID],
	ev.PERSON_ID,
	EVENT_END_DT_TM,
	EVENT_RESULT_TXT,
	ROW_NUMBER() OVER(Partition by apc.[Encounter Id] ORDER BY EVENT_PERFORMED_DT_TM DESC) as n
into #VB12
from #Relevant_Clinical_Events_ByPerson ev
	Left Join [BH_REPORTING].[main].[APC_Daily] apc on apc.[Person ID] = ev.PERSON_ID
		and apc.[Last Episode Indicator] = 1
Where ev.EVENT_CD = '6372238'
	and EVENT_RESULT_NBR > 0
	and EVENT_END_DT_TM between DATEADD(Month,-6,apc.[Admission Date]) and COALESCE(apc.[Discharge Date], getdate())
CREATE INDEX IX_VB12 ON #VB12 ([Encounter ID], n);

Drop table if exists #Folate
Select
	apc.[Encounter ID],
	ev.PERSON_ID,
	EVENT_END_DT_TM,
	EVENT_RESULT_TXT,
	ROW_NUMBER() OVER(Partition by apc.[Encounter Id] ORDER BY EVENT_PERFORMED_DT_TM DESC) as n
into #Folate
from #Relevant_Clinical_Events_ByPerson ev
	Left Join [BH_REPORTING].[main].[APC_Daily] apc on apc.[Person ID] = ev.PERSON_ID
		and apc.[Last Episode Indicator] = 1
Where ev.EVENT_CD = '6372975'
	and EVENT_RESULT_NBR > 0
	and EVENT_END_DT_TM between DATEADD(Month,-6,apc.[Admission Date]) and COALESCE(apc.[Discharge Date], getdate())
CREATE INDEX IX_Folate ON #Folate ([Encounter ID], n);

Drop table if exists #D2
Select
	apc.[Encounter ID],
	ev.PERSON_ID,
	EVENT_END_DT_TM,
	EVENT_RESULT_TXT,
	ROW_NUMBER() OVER(Partition by apc.[Encounter Id] ORDER BY EVENT_PERFORMED_DT_TM DESC) as n
into #D2
from #Relevant_Clinical_Events_ByPerson ev
	Left Join [BH_REPORTING].[main].[APC_Daily] apc on apc.[Person ID] = ev.PERSON_ID
		and apc.[Last Episode Indicator] = 1
Where ev.EVENT_CD = '6373555'
	and EVENT_RESULT_NBR > 0
	and EVENT_END_DT_TM between DATEADD(Month,-6,apc.[Admission Date]) and COALESCE(apc.[Discharge Date], getdate())
CREATE INDEX IX_D2 ON #D2 ([Encounter ID], n);

Drop table if exists #T4
Select
	apc.[Encounter ID],
	ev.PERSON_ID,
	EVENT_END_DT_TM,
	EVENT_RESULT_TXT,
	ROW_NUMBER() OVER(Partition by apc.[Encounter Id] ORDER BY EVENT_PERFORMED_DT_TM DESC) as n
into #T4
from #Relevant_Clinical_Events_ByPerson ev
	Left Join [BH_REPORTING].[main].[APC_Daily] apc on apc.[Person ID] = ev.PERSON_ID
		and apc.[Last Episode Indicator] = 1
Where ev.EVENT_CD = '6372317'
	and EVENT_RESULT_NBR > 0
	and EVENT_END_DT_TM between DATEADD(Month,-3,apc.[Admission Date]) and COALESCE(apc.[Discharge Date], getdate())
CREATE INDEX IX_T4 ON #T4 ([Encounter ID], n);

-- Tip 1/2: the original ran 4 separate scans of Medication_Orders, each filtering a long literal
-- IN list (Antibiotics/Analgesics/Diuretics/Prescribed). Pull the union of relevant drug names
-- into #Relevant_Med_Orders once (single scan against the stage table), then build each result
-- from that small indexed set. (The 'Aspirin' CTE was unused in the final output and dropped.)
Drop table if exists #Relevant_Med_Orders

Select
	mo.[Encounter Id],
	mo.[Order],
	mo.[Order Catalog],
	CAST(mo.[Route of Administration] as varchar(100)) as [Route of Administration],
	mo.[Order DateTime]
into #Relevant_Med_Orders
from [BH_REPORTING].[EPMA].[Medication_Orders] mo
	INNER JOIN [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs on cs.Latest_IP_Enc_id = mo.[Encounter Id]
Where mo.[Order Catalog] in ('trimethoprim','avibactam-ceftazidime','vancomycin',
				'moxifloxacin','levofloxacin','amphotericin B liposomal','cefalexin',
				'pyrazinamide','ceftriaxone','tenofovir','rifaximin','gentamicin','micafungin',
				'thalidomide','azithromycin','ethambutol','amoxicillin','piperacillin-tazobactam',
				'linezolid','albendazole','hydroxychloroquine','temocillin','fluconazole','meropenem',
				'phenoxymethylpenicillin potassium','erythromycin','nystatin','teicoplanin','dolutegravir',
				'co-trimoxazole','co-amoxiclav','artesunate','methenamine','rifampicin','pivmecillinam',
				'amphotericin B','clarithromycin','posaconazole','emtricitabine-tenofovir','darunavir',
				'caspofungin','itraconazole','flucloxacillin','amantadine','voriconazole','colistin',
				'clindamycin','aciclovir','isoniazid','cefotaxime','cefuroxime','amikacin','entecavir',
				'daptomycin','Fidaxomicin','quinine','doxycycline','raltegravir','imipenem-cilastatin',
				'oseltamivir','metronidazole','ciprofloxacin','nitrofurantoin','ceftazidime','valganciclovir',
				'ganciclovir','benzylpenicillin sodium','benzylpenicillin','clindamycin ')
	or mo.[Order] in ('acetaminophe','aspirin','ibuprofen','naproxen','diclofenac',
				'ketorolac','celecoxib','meloxicam','salicylates','codeine','tramadol',
				'morphine','oxycodone','hydrocodone','fentanyl','hydromorphone','methadone',
				'choline salicylate','magnesium salicylate','paracetamol',
				'furosemide','bumetanide','torsemide','hydrochlorothiazide',
				'bendroflumethiazide','chlorothiazide','metolazone',
				'spironolactone','amiloride','triamterene','acetazolamide',
				'brinzolamide','dorzolamide','mannitol','glycerin',
				'clopidogrel','ticagrelor','atorvastatin','apixaban','rivaroxaban','dabigatran')
CREATE INDEX IX_Relevant_Med_Orders ON #Relevant_Med_Orders ([Encounter Id], [Order], [Order Catalog], [Route of Administration]);

Drop table if exists #Antibiotics
Select
	[Encounter Id],
	[Route of Administration],
	min([Order DateTime]) as Ordered_DateTm,
	count([Order]) as n
into #Antibiotics
from #Relevant_Med_Orders
Where [Order Catalog] in ('trimethoprim','avibactam-ceftazidime','vancomycin',
				'moxifloxacin','levofloxacin','amphotericin B liposomal','cefalexin',
				'pyrazinamide','ceftriaxone','tenofovir','rifaximin','gentamicin','micafungin',
				'thalidomide','azithromycin','ethambutol','amoxicillin','piperacillin-tazobactam',
				'linezolid','albendazole','hydroxychloroquine','temocillin','fluconazole','meropenem',
				'phenoxymethylpenicillin potassium','erythromycin','nystatin','teicoplanin','dolutegravir',
				'co-trimoxazole','co-amoxiclav','artesunate','methenamine','rifampicin','pivmecillinam',
				'amphotericin B','clarithromycin','posaconazole','emtricitabine-tenofovir','darunavir',
				'caspofungin','itraconazole','flucloxacillin','amantadine','voriconazole','colistin',
				'clindamycin','aciclovir','isoniazid','cefotaxime','cefuroxime','amikacin','entecavir',
				'daptomycin','Fidaxomicin','quinine','doxycycline','raltegravir','imipenem-cilastatin',
				'oseltamivir','metronidazole','ciprofloxacin','nitrofurantoin','ceftazidime','valganciclovir',
				'ganciclovir','benzylpenicillin sodium','benzylpenicillin','clindamycin ')
Group by [Encounter Id], [Route of Administration]
CREATE INDEX IX_Antibiotics ON #Antibiotics ([Encounter Id], [Route of Administration]);

Drop table if exists #Analgesics
Select
	[Encounter Id],
	[Route of Administration],
	min([Order DateTime]) as Ordered_DateTm,
	count([Order]) as n
into #Analgesics
from #Relevant_Med_Orders
Where [Order] in ('acetaminophe','aspirin','ibuprofen','naproxen','diclofenac',
		'ketorolac','celecoxib','meloxicam','salicylates','codeine','tramadol',
		'morphine','oxycodone','hydrocodone','fentanyl','hydromorphone','methadone',
		'choline salicylate','magnesium salicylate','paracetamol')
	and [Route of Administration] IS NOT NULL
group by [Encounter Id], [Route of Administration]
CREATE INDEX IX_Analgesics ON #Analgesics ([Encounter Id], [Route of Administration]);

Drop table if exists #Diuretics
Select
	[Encounter Id],
	min([Order DateTime]) as Ordered_DateTm,
	count([Order]) as n
into #Diuretics
from #Relevant_Med_Orders
Where [Order] in ('furosemide','bumetanide','torsemide','hydrochlorothiazide',
		'bendroflumethiazide','chlorothiazide','metolazone',
		'spironolactone','amiloride','triamterene','acetazolamide',
		'brinzolamide','dorzolamide','mannitol','glycerin')
group by [Encounter Id]
CREATE INDEX IX_Diuretics ON #Diuretics ([Encounter Id]);

Drop table if exists #Prescribed
SELECT
	[Encounter Id],
	SUM(CASE WHEN [Order] = 'aspirin' THEN 1 ELSE 0 END) AS 'aspirin',
	SUM(CASE WHEN [Order] = 'clopidogrel' THEN 1 ELSE 0 END) AS 'clopidogrel',
	SUM(CASE WHEN [Order] = 'ticagrelor' THEN 1 ELSE 0 END) AS 'ticagrelor',
	SUM(CASE WHEN [Order] = 'atorvastatin' THEN 1 ELSE 0 END) AS 'atorvastatin',
	SUM(CASE WHEN [Order] = 'apixaban' THEN 1 ELSE 0 END) AS 'apixaban',
	SUM(CASE WHEN [Order] = 'rivaroxaban' THEN 1 ELSE 0 END) AS 'rivaroxaban',
	SUM(CASE WHEN [Order] = 'dabigatran' THEN 1 ELSE 0 END) AS 'dabigatran'
into #Prescribed
FROM #Relevant_Med_Orders
Where [Order] in ('aspirin','clopidogrel','ticagrelor','atorvastatin','apixaban','rivaroxaban','dabigatran')
Group by [Encounter Id]
CREATE INDEX IX_Prescribed ON #Prescribed ([Encounter Id]);

Drop table if exists #Max_Vitals
SELECT a.Encounter_ID,
	max(a.[Temperature Tympanic])	as Max_Temp,
	max(a.[Oxygen Flow Rate])		as Max_O2_Flow
into #Max_Vitals
FROM [BH_INFORMATION].[dbo].[Vw_SBH_IP_ED_Vital_Signs_TBL] a
	INNER JOIN [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] cs on cs.Latest_IP_Enc_id = a.Encounter_ID
Where [EWS Status Complete Ct] = 1
group by a.Encounter_ID
CREATE INDEX IX_Max_Vitals ON #Max_Vitals (Encounter_ID);

Drop table if exists #Pathway
Select ts.Latest_IP_Enc_id,
	ctr.[Discharge Date],
	ctr.[Pathway when discharged],
	ctr.[Total days the patient DID NOT meet the criteria to reside and not discharged] as Delay_Days,
	ROW_NUMBER() OVER(Partition by ts.Latest_IP_Enc_id ORDER BY ctr.[Discharge Date] DESC) as n
into #Pathway
from [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] ts
	left Join [BH_INFORMATION].[dbo].[CRITERIA_TO_RESIDE_ADS_LATEST_METRICS] ctr
	on ctr.MRN = ts.MRN
		and ctr.[Discharge Date] < ts.[Activity Date]
Where [Pathway when discharged] <> ''
CREATE INDEX IX_Pathway ON #Pathway (Latest_IP_Enc_id, n);

Drop table if exists #Avg_Delay
Select ctr.MRN,
	Avg([Total days the patient DID NOT meet the criteria to reside and not discharged]) as Avg_Delay
into #Avg_Delay
from [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] ts
	left Join [BH_INFORMATION].[dbo].[CRITERIA_TO_RESIDE_ADS_LATEST_METRICS] ctr
	on ctr.MRN = ts.MRN
		and ctr.[Discharge Date] < ts.[Activity Date]
Group by ctr.MRN
CREATE INDEX IX_Avg_Delay ON #Avg_Delay (MRN);

Select
	ts.OPA_ID as CDS_OPA_ID,
	ts.[Person ID],
	ts.[Encounter_Id],
	ts.MRN,
	'>>>> DEMOGRAPHICS >>>>>' as '>>>> DEMOGRAPHICS >>>>>',
	ts.[Age on Appointment],
	ts.Gender,
	COALESCE(pmi.[Ethnic Category],
		[Ethnicity Raw – Discovery])	as Ethnicity,
	COALESCE(pmi.[Language],
		pmi.[Language – Discovery])					as Language_Spoken,
	pmi.[Religion],
	pmi.[Safeguarding Alert],
	pmi.[In Care Home],
	pmi.[Is Homeless],
	pmi.[Local Authority Code],
	pmi.[Resident CCG Code],
	pmi.[Date of Death - Traced],
	pmi.[Date of Death – Discovery],
	pmi.[NOK Relation],
	pmi.[NOK PostCode],
	pmi.[NOK Mobile Telephone],
	pmi.[Mobile Telephone],
	grid.[IMD Decile],
	wm.EVENT_RESULT_TXT								as Latest_Measured_Weight_This_Spell,
	hm.EVENT_RESULT_TXT								as Latest_Measured_Height_This_Spell,


	'>>>> OUTPATIENT DETAILS >>>>>>'				as '>>>> OUTPATIENT DETAILS >>>>>>',

	[Activity_Date]
      , [Appointment_Date]
      , [Reporting_Site]
      , [Physical_Site]
      , [Physical_Site_not_Reporting_Site]
      , ts.[Specialty]
      , [Attendance Id]
      , [Episode Id]
      , [Fin Number]
      , [Visit Id]
      , ts.[CDS Record Type]
      , ts.[Activity Date]
      , ts.[Site for Reporting]
      , ts.[Site Physical]
      , ts.[Site Responsible]
      , ts.[Site Original]
      , ts.[Division]
      , ts.[Sub-Division 1]
      , [Spec]
      , [Administrative Category]
      , [Appointment Type]
      , [Appointment Location Text]
      , [Appointment Location]
      , [First Attendance]
      , [Attendance Mode]
      , [Communication Method]
      , [Slot Type]
      , [Slot Template]
      , [Slot Template Calculated]
      , [Slot Start DateTime]
      , [Slot Duration Mins]
      , [Slot Status]
      , [Resource]
      , [Resource Type]
      , [Attended or Did Not Attend Code]
      , [Attended or Did Not Attend]
      , [Attendance Outcome]
      , ts.[Consultant Code]
      , ts.[Consultant]
      , [Lead Clinician Type]
      , ts.[Main Specialty]
      , ts.[Treatment Function]
      , ts.[Local Sub Specialty Code]
      , ts.[Local Sub Specialty]
      , [Booking Date]
      , [Booking Staff]
      , [Days from Booking to Appointment]
      , [Weeks from Booking to Appointment]
      , [Last DNA Cancel DateTime]
      , ts.[Resident CCG]
      , ts.[GP Code]
      , ts.[GP Practice Code]
      , ts.[Responsible CCG]
      , [Overseas Visitor Status Code]
      , [Referral Received Datetime]
      , [Referral Source]
      , [Referral Priority Code]
      , [Referral Priority]
      , [UBRN]
      , [Referral Service Type Request]
      , [Days Wait from Referral]
      , ts.[Referring Consultant Code]
      , ts.[Provider Org Code]
      , ts.[Provider Org]
      , ts.[RTT Status Code]
      , ts.[RTT Status]
      , [RTT Status Group]
      , ts.[Patient Pathway Id]
      , ts.[Patient Pathway Org Code]
      , ts.[Commissioner Org]
      , ts.[Commissioner Serial No]
     -- ,[NHS Service Agreement No]
      , [Created By]
      , [Last Updated By]
      , [SUS Is Valid]
      , ts.[Record Update Date]

	, '>>>>>>>> Outpatient Scores >>>>>>>>>>>>' as '>>>>>>>> Outpatient Scores >>>>>>>>>>>>',

	Ambulance_Score,
	Patient_Canx_Score,
	Hosp_Canx_Score,
	DNA_Score,
	Attend_Score,
	Attend_Last_Five_Years,
	DNA_Last_Five_Years,
	Hosp_Canx_Last_Five_Years,
	Patient_Canx_Last_Five_Years,
	Total_Appointments_Last_Five_Years,
	ds.Distance_To_Apppointment,
	ds.Usual_Post_Code
	
	, '>>>> Last Admission - Service Factors >>>>>'					as '>>>> Last Admission - Service Factors >>>>>',
	ae.[Arrival Mode CDS],
	ae.[Time To Initial Assessment (Mins)],
	ae.[Time To Treatment (Mins)],
	ae.[Time In Department (Mins)],
	ae.[Last Location],
	ae.[Presenting Complaint],
	ae.[Chief Complaint],
	ae.[Mental Health Status],
	ae.[Alcohol Drug Involvement 1],
	rb.n_red_blood									as Number_of_Red_Blood_Cell_Counts,
	ip.[Deceased Date],


	'>>>> SERVICE USEAGE >>>>>'						as '>>>> SERVICE USAGE >>>>>',

	ph.AE_Attended_All_Types_12mths,
	ph.AE_Decisions_to_Admit_12mths,
	ph.AE_Total_Time_12Mths,
	ph.Avg_AE_Time_12Mths,
	ph.Std_AE_Time_12Mths,
	lh.Total_Admissions,
	lh.Total_Bed_Days_12mths,
	lh.Avg_LoS_Last_12mths,
	lh.StDev_LoS_12mths,
	pp.Problem_List,

	'>>>>>>>> IP DATA >>>>>>>>'						as '>>>>>>>> IP DATA >>>>>>>>',

	ts.[Latest_IP_Enc_id]
      , [Latest_Discharge_Date]
      , [Days_Between_Discharge_and_Appointment]
      , [Latest_Discharge_Destination]
      , [Latest_Discharge_CDS_APC_ID]
      , [Admin_Type]
      , [Ward]
      , [Last_IP_HRG]
      , [Last_IP_Proc]
      , [Avg_Charlston_Score_Last_24_Months]
      , [Patient_Died]
      , [IP_Diag_1]
      , [IP_Spec]
      , [IP_LoS]
      , [Max_NEWS_Last_24_Months]
      , [Highest_Rockwood_Last_24_Months],

	'>>>> Blood Results >>>>>>'						as '>>>>>> BLOOD RESULTS >>>>>',
	cr.EVENT_RESULT_TXT								as First_C_reactive_protein,
	Haemo.EVENT_RESULT_TXT							as First_Haemoglobin_Result,
	Lactate.EVENT_RESULT_TXT						as First_Lactate_Result,
	White.EVENT_RESULT_TXT							as First_White_Blood_Count,
	Alanine.EVENT_RESULT_TXT						as First_Alanine_Aminotransferase,
	Trop.EVENT_RESULT_TXT							as First_Troponin_Result,
	Urea.EVENT_RESULT_TXT							as First_Urea_Result,
	Creatinine.EVENT_RESULT_TXT						as First_Creatinine_Result,
	eGFR.EVENT_RESULT_TXT							as First_Estimated_GFR,
	Folate.EVENT_RESULT_TXT							as Latest_Folate_Result,
	D2.EVENT_RESULT_TXT								as Latest_Vitamin_D_Result,
	T4.EVENT_RESULT_TXT								as Latest_T4_Result,
	POCT_02.EVENT_RESULT_TXT						as First_POCT_02_Result,
	POCT_C02.EVENT_RESULT_TXT						as First_POCT_C02_Result,

	'>>>>>>> DRUG CHART >>>>>>>>'					as '>>>>>>>> DRUG CHART >>>>>>',

	CASE WHEN oa.n > 0 THEN 1 else 0 end			as Oral_Antibiotics ,
	oa.Ordered_DateTm								as Oral_Antibiotics_Order_DateTm,

	CASE WHEN ia.n > 0 THEN 1 else 0 end			as IV_Antibiotics ,
	ia.Ordered_DateTm								as IV_Antibiotics_Order_DateTm,

	CASE WHEN oanalgesics.n > 0 THEN 1 else 0 end	as Oral_Analgesicis,
	oanalgesics.Ordered_DateTm								as Oral_Analgesicis_Order_DateTm,
	CASE WHEN ia.n > 0 THEN 1 else 0 end			as IV_Analgesicis ,
	ianalgesics.Ordered_DateTm						as IV_Analgesicis_Order_DateTm,

	CASE WHEN Diuretics.n > 0 THEN 1 else 0 end		as Diuretics,
	Diuretics.Ordered_DateTm						as Diuretics_Order_DateTm,

	pres.apixaban,
	pres.aspirin,
	pres.atorvastatin,
	pres.clopidogrel,
	pres.dabigatran,
	pres.rivaroxaban,
	pres.ticagrelor,

	'>>>>>>>>>> Imaging >>>>>>>>>'	as '>>>>>>>>>> Imaging >>>>>>>>>',

	im.*,

	'>>>>>> Cultures >>>>>>>>'		as '>>>>>>>> Cultures >>>>>>>',
	lbc.Final_Result				as Latest_Blood_Culture_Result,
	lbc.EVENT_END_DT_TM				as Date_of_Latest_Blood_Culture,
	luc.Final_Result				as Latest_Urea_Culture_Result,
	lbc.EVENT_END_DT_TM				as Date_of_Latest_Urea_Culture,

	'>>>>>> Social Care >>>>>>'		as '>>>>>> Social Care >>>>>>',

	pw.[Pathway when discharged]	as Latest_Discharge_Pathway,
	pw.Delay_Days					as Latest_Discharge_Delay_Days,
	ad.Avg_Delay,
	1								as Counter_Flag
into #Outpatient_Future_Dataset
from [BH_INFORMATION].[dbo].[Trust_OP_Future_Set_Stage] ts
	Left Join [BH_REPORTING].[main].[PMI]								pmi on pmi.[Person Id]			= ts.[Person ID]
	left Join [BH_REFERENCE].[dbo].[LKP_Postcode_IMD_2019_Deciles]		grid on grid.[Postcode Varchar]	= pmi.PostCode
	left Join #Weight_Measured											wm on wm.ENCNTR_ID				= ts.Latest_IP_Enc_id
		and wm.n = 1
	left Join #Height_Measured											hm on hm.ENCNTR_ID				= ts.Latest_IP_Enc_id
		and hm.n = 1
	left join [BH_REPORTING].[main].[AE_Daily]							ae on ae.[Encounter ID]		= ts.Latest_IP_Enc_id
	Left join #Red_Blood_Count											rb on rb.ENCNTR_ID				= ts.Latest_IP_Enc_id
	Left join [BH_REPORTING].[main].[APC_Daily]							ip on ip.[Encounter ID]		= ts.Latest_IP_Enc_id
		and ip.[Last Episode Flag] = 'Y'
	Left Join [BH_INFORMATION].[dbo].[Trust_OP_Future_Patient_History]		ph on ph.CDS_OPA_ID			= ts.[CDS OPA ID]
	Left Join [BH_INFORMATION].[dbo].[Trust_OP_Future_LoS_History]			lh on lh.CDS_OPA_ID			= ts.CDS_OPA_ID
	Left Join [BH_INFORMATION].[dbo].[Trust_OP_Future_Problems] 			pp on pp.CDS_OPA_ID			= ts.[CDS OPA ID]
	Left Join [BH_INFORMATION].[dbo].[WX_OP_Future_Distance_Scores]	 	ds on ds.CDS_OPA_ID				= ts.[CDS OPA ID]
	Left Join #C_reactive												cr on cr.ENCNTR_ID				= ts.Latest_IP_Enc_id
		and cr.n = 1
	Left Join #Haemo Haemo on Haemo.ENCNTR_ID			= ts.Latest_IP_Enc_id
		and Haemo.n = 1
	Left Join #Lactate Lactate on Lactate.ENCNTR_ID		= ts.Latest_IP_Enc_id
		and Lactate.n = 1
	Left Join #White White on White.ENCNTR_ID			= ts.Latest_IP_Enc_id
		and White.n = 1
	Left Join #Alanine Alanine on Alanine.ENCNTR_ID		= ts.Latest_IP_Enc_id
		and Alanine.n = 1
	Left Join #Trop Trop on Trop.ENCNTR_ID			= ts.Latest_IP_Enc_id
		and Trop.n = 1
	Left Join #Urea Urea on Urea.ENCNTR_ID			= ts.Latest_IP_Enc_id
		and Urea.n = 1
	Left Join #Creatinine Creatinine on Creatinine.ENCNTR_ID		= ts.Latest_IP_Enc_id
		and Creatinine.n = 1
	Left Join #eGFR eGFR on eGFR.ENCNTR_ID			= ts.Latest_IP_Enc_id
		and eGFR.n = 1
	Left Join #VB12 VB12 on VB12.[Encounter ID]		= ts.Latest_IP_Enc_id
		and VB12.n = 1
	Left Join #Folate Folate on Folate.[Encounter ID]	= ts.Latest_IP_Enc_id
		and Folate.n = 1
	Left Join #D2 D2 on D2.[Encounter ID]		= ts.Latest_IP_Enc_id
		and D2.n = 1
	Left Join #T4 T4 on T4.[Encounter ID]		= ts.Latest_IP_Enc_id
		and T4.n = 1
	Left Join #POCT_02 POCT_02 on POCT_02.ENCNTR_ID		= ts.Latest_IP_Enc_id
		and POCT_02.n = 1
	Left Join #POCT_C02 POCT_C02 on POCT_C02.ENCNTR_ID		= ts.latest_IP_Enc_id
		and POCT_C02.n = 1
	Left Join #Antibiotics													oa on oa.[Encounter Id] = ts.Latest_IP_Enc_id
		and oa.[Route of Administration] = 'oral'
	Left Join #Antibiotics													ia on ia.[Encounter Id] = ts.Latest_IP_Enc_id
		and ia.[Route of Administration] = 'intraVENOUS'
	Left Join #Analgesics													oanalgesics on oanalgesics.[Encounter Id] = ts.Latest_IP_Enc_id
		and oanalgesics.[Route of Administration] = 'oral'
	Left Join #Analgesics													ianalgesics on ianalgesics.[Encounter Id] = ts.Latest_IP_Enc_id
		and ianalgesics.[Route of Administration] = 'intraVENOUS'
	Left Join #Diuretics Diuretics on Diuretics.[Encounter Id] = ts.Latest_IP_Enc_id
	Left Join #Prescribed													pres on pres.[Encounter Id] 		= ts.Latest_IP_Enc_id
	Left Join [BH_INFORMATION].[dbo].[Trust_OP_Future_Imaging]					im on im.OPA_ID 				= ts.CDS_OPA_ID
	Left Join #Max_Vitals													mv on mv.Encounter_ID 			= ts.Latest_IP_Enc_id
	Left Join [BH_INFORMATION].[dbo].[WX_IP_Training_Latest_Blood_Culture]	lbc on lbc.[Encounter ID] 		= ts.Latest_IP_Enc_id --needs creating for the future dataset
	Left Join [BH_INFORMATION].[dbo].[WX_IP_Training_Latest_Urea_Culture]	luc on luc.[Encounter ID]		= ts.Latest_IP_Enc_id --needs creating for the future dataset
	Left Join #Pathway														pw on pw.Latest_IP_Enc_id		= ts.Latest_IP_Enc_id
		and pw.n=1
	Left Join #Avg_Delay														ad on ad.MRN = ts.MRN
--Where ts.[Encounter ID] = '221281510'

-- Tip 8: copy the computed result into the permanent table via TOP 0 + INSERT WITH (TABLOCK)
-- rather than SELECT INTO, to minimise logging on this wide, high-row-count table.
SELECT TOP 0
	*
INTO [BH_INFORMATION].[dbo].[Trust_Outpatient_Future_Dataset]
FROM #Outpatient_Future_Dataset;

INSERT INTO [BH_INFORMATION].[dbo].[Trust_Outpatient_Future_Dataset] WITH (TABLOCK)
SELECT *
FROM #Outpatient_Future_Dataset;


--Select top 10 * from [BH_INFORMATION].[dbo].[WX_OP_Future_Imaging]	
-- select top 10 * from [BH_REPORTING].[main].[PMI]
-- Select  count(*) from  [BH_INFORMATION].[dbo].[WX_Outpatient_Future_Dataset]

-- Select min([Activity_Date]), max([Activity_Date]) from [BH_INFORMATION].[dbo].[WX_Outpatient_Future_Dataset]
-- Select min([Activity_Date]), max([Activity_Date]) from [BH_INFORMATION].[dbo].[WX_OP_Future_Set_Stage]

-- Select Problem_List from [BH_INFORMATION].[dbo].[WX_Outpatient_Future_Dataset] 
-- Where Problem_List is not null
--select Reporting_Site, count(*) from [BH_INFORMATION].[dbo].[Trust_Outpatient_Future_Dataset] Group by Reporting_Site



--Select top 100 * from [BH_INFORMATION].[dbo].[WX_Outpatient_Future_Dataset] where Latest_IP_Enc_id is not null 

--Select top 100 * from [BH_INFORMATION].[dbo].[WX_Outpatient_Future_Dataset]
--Select top 10 * from [BH_REPORTING].[main].[PMI]
--Date of Death - Traced
--NULL


--Select top 10 * from [BH_INFORMATION].[dbo].[WX_Outpatient_Future_Dataset]


