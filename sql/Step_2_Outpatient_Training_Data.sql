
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
from [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] ts
	left join [BH_REPORTING].[main].[AE_Daily]						ae		on ae.[Person ID] = ts.[Person ID]
		and ae.[Arrival Date] between DATEADD(month, -12,ts.Activity_Date) and DATEADD(day,-1,ts.Activity_Date)
group by ts.CDS_OPA_ID;

Drop table if exists [BH_INFORMATION].[dbo].[WX_OP_Training_Patient_History] 
Select * into [BH_INFORMATION].[dbo].[WX_OP_Training_Patient_History] from #Patient_History 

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
from [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] ts
	left join [BH_REPORTING].[main].[APC_Daily]				ip		on ip.[Person ID] = ts.[Person ID]
		and ip.[Admission Date] between DATEADD(month, -12,ts.Activity_Date) and DATEADD(day,-1,ts.Activity_Date)
		and ip.[Last Episode Flag] = 'Y'
group by ts.CDS_OPA_ID;

Drop table if exists [BH_INFORMATION].[dbo].[WX_OP_Training_LoS_History]
Select * into [BH_INFORMATION].[dbo].[WX_OP_Training_LoS_History] from #LoS_History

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
	Left Join [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] ts on ts.[Person ID] = prob.Person_Id
Where 
	prob.Status_Date <= ts.Activity_Date
	and prob.Status_Lifecycle <> 'Canceled'
	and prob.Status_Lifecycle = 'Active'


SELECT  
      CDS_OPA_ID
	  ,string_agg(p,', ') as Problem_List
into #Patient_Problems
FROM #Distinct_Problems
Group by  CDS_OPA_ID;

Drop table if exists [BH_INFORMATION].[dbo].[WX_OP_Training_Problems]
Select * into [BH_INFORMATION].[dbo].[WX_OP_Training_Problems] from #Patient_Problems 


-- Extract imaging activity
Drop table if exists #imaging

SELECT [MRNNumber],
		ts.[CDS OPA ID] as OPA_ID, 
		im.ExamName,
		count(im.Activity_Type) as im_counter
into #imaging
FROM [BH_IMAGING].[dbo].[Vw_BartsActivity] im
	Left Join [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] ts on ts.MRN  = im.MRNNumber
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
		[CT Chest/Abdomen/Pelvis],[CT Neck/Chest/Abdomen/Pelvis],
		[CT Neck/Chest/Abdomen/Pelvis + Contrast],[CT Chest/Abdomen + Contrast],
		[CT Chest and abdomen],[CT Abdomen and pelvis],
		[CT Abdomen and pelvis with contrast],[CT Neck/Chest/Abdomen],
		[CT Neck/Chest/Abdomen + Contrast],[CT Angiogram aorta],[CT Chest],
		[CT Chest with contrast],[CT Chest low dose],[CT Chest high resolution],
		[US Cardiac Echo Transthoracic],[US Cardiac Echo Complex Congenital],
		[US Cardiac Echo Stress],[CT Angiogram pulmonary],[CT Angiogram lower limb Both],
		[CT Abdomen],[CT Pelvis],[CT Abdomen with contrast],[CT Guided Biopsy Abdomen],
		[CT Guided Drainage Abdomen],[US Cardiac Echo Transoesophageal],[CT Guided Biopsy Pelvis],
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

Drop table if exists [BH_INFORMATION].[dbo].[WX_OP_Training_Imaging]
Select * into [BH_INFORMATION].[dbo].[WX_OP_Training_Imaging] from #imaging_pivot 


/******** Step 3 ****************/
-- Main Load

DROP TABLE IF EXISTS [BH_INFORMATION].[dbo].[WX_Outpatient_Training_Dataset];

--Select top 10 * from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT 


With Weight_Measured as (	
	Select ENCNTR_ID,
		EVENT_PERFORMED_DT_TM,
		ROW_NUMBER() 
			OVER(Partition by ENCNTR_ID 
				ORDER BY EVENT_PERFORMED_DT_TM DESC) as n,
		EVENT_RESULT_TXT
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT 
		INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  ENCNTR_ID
	Where 
	--ENCNTR_ID = '228882523'
	EVENT_CD = '71834943'
	),
Height_Measured as (	
	Select ENCNTR_ID,
		EVENT_PERFORMED_DT_TM,
		ROW_NUMBER() 
			OVER(Partition by ENCNTR_ID 
				ORDER BY EVENT_PERFORMED_DT_TM DESC) as n,
		EVENT_RESULT_TXT
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT
		INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  ENCNTR_ID
	Where 
		--ENCNTR_ID = '228882523'
		EVENT_CD = '71834754'
		),

Red_Blood_Count as (
	Select ENCNTR_ID,
		count(EVENT_PERFORMED_DT_TM) as n_red_blood
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT
	 INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  ENCNTR_ID
	Where 
		--ENCNTR_ID = '228882523'
		EVENT_CD = '71834754'
	group by ENCNTR_ID
	),

C_reactive as (
	Select ENCNTR_ID,
		EVENT_END_DT_TM,
		EVENT_RESULT_TXT,
		ROW_NUMBER() 
			OVER(Partition by ENCNTR_ID 
				ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT
	INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  ENCNTR_ID
	Where --ENCNTR_ID = '228882523'
		EVENT_CD = '6374209'
		and EVENT_RESULT_TXT IS NOT NULL
	),

Haemo as (
	Select ENCNTR_ID,
		EVENT_END_DT_TM,
		EVENT_RESULT_TXT,
		ROW_NUMBER() 
			OVER(Partition by ENCNTR_ID 
				ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT
	INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  ENCNTR_ID
	Where 
	--ENCNTR_ID = '228882523'
		EVENT_CD = '6374132'
		and EVENT_RESULT_TXT IS NOT NULL
	),

Lactate as (
	Select ENCNTR_ID,
		EVENT_END_DT_TM,
		EVENT_RESULT_TXT,
		ROW_NUMBER() 
			OVER(Partition by ENCNTR_ID 
				ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT
	INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  ENCNTR_ID
	Where 
		--ENCNTR_ID = '228882523'
		EVENT_CD = '219485268'
		and EVENT_RESULT_TXT IS NOT NULL
	),


White as (
	Select ENCNTR_ID,
		EVENT_END_DT_TM,
		EVENT_RESULT_TXT,
		ROW_NUMBER() 
			OVER(Partition by ENCNTR_ID 
				ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT
	INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  ENCNTR_ID
	Where 
		--ENCNTR_ID = '228882523'
		EVENT_CD = '6373053'
		and EVENT_RESULT_TXT IS NOT NULL
	),

Alanine as (
	Select ENCNTR_ID,
		EVENT_END_DT_TM,
		EVENT_RESULT_TXT,
		ROW_NUMBER() 
			OVER(Partition by ENCNTR_ID 
				ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT
	INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  ENCNTR_ID
	Where 
		--ENCNTR_ID = '228882523'
		EVENT_CD = '6371884'
		and EVENT_RESULT_NBR IS NOT NULL
	),

Trop as (
	Select ENCNTR_ID,
		EVENT_END_DT_TM,
		EVENT_RESULT_TXT,
		ROW_NUMBER() 
			OVER(Partition by ENCNTR_ID 
				ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT
	INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  ENCNTR_ID
	Where --ENCNTR_ID = '228882523'
		EVENT_CD = '6373335'
		and EVENT_RESULT_TXT IS NOT NULL
	),

Urea as (
	Select ENCNTR_ID,
		EVENT_END_DT_TM,
		EVENT_RESULT_TXT,
		ROW_NUMBER() 
			OVER(Partition by ENCNTR_ID 
				ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT
	INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  ENCNTR_ID
	Where --ENCNTR_ID = '228882523'
		EVENT_CD = '6374572'
		and EVENT_RESULT_TXT IS NOT NULL
	),

Creatinine as (
	Select ENCNTR_ID,
		EVENT_END_DT_TM,
		EVENT_RESULT_TXT,
		ROW_NUMBER() 
			OVER(Partition by ENCNTR_ID 
				ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT
	INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  ENCNTR_ID
	Where --ENCNTR_ID = '228882523'
		EVENT_CD = '6375378'
		and EVENT_RESULT_TXT IS NOT NULL
	),


eGFR as (
	Select ENCNTR_ID,
		EVENT_END_DT_TM,
		EVENT_RESULT_TXT,
		ROW_NUMBER() 
			OVER(Partition by ENCNTR_ID 
				ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT
	INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  ENCNTR_ID
	Where --ENCNTR_ID = '228882523'
		EVENT_CD = '6374207'
		and EVENT_RESULT_TXT IS NOT NULL
	),

HbA1c as (
	Select 
		op.OPA_Id,
		apc.[Admission Date],
		op.PERSON_ID,
		EVENT_END_DT_TM,
		EVENT_PERFORMED_DT_TM,
		EVENT_RESULT_TXT,
		ROW_NUMBER() 
			OVER(Partition by op.OPA_Id
				ORDER BY EVENT_PERFORMED_DT_TM DESC) as n
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT ev
		Left Join [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] op	on op.Latest_IP_Enc_id = ev.ENCNTR_ID
		Left Join  [BH_REPORTING].[main].[APC_Daily] apc			on apc.[Person ID] = ev.PERSON_ID
			and apc.[Last Episode Indicator] = 1
			--and CAST(apc.[Discharge Date] as DATE) < getdate()
			and CAST(apc.[Discharge Date] as DATE) < DATEADD(month,-24,op.[Activity Date])
	Where --PERSON_ID = '47013595'
		EXISTS (Select 1 from [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] op where op.Person_Id = ev.Person_Id) 
		and EVENT_CD = '65282299' 
		and EVENT_RESULT_TXT IS NOT NULL
		and EVENT_END_DT_TM between DATEADD(Month,-6,apc.[Admission Date]) and COALESCE(apc.[Discharge Date], getdate())
	),

VB12 as (
	Select 
		apc.[Encounter ID],
		PERSON_ID,
		EVENT_END_DT_TM,
		EVENT_RESULT_TXT,
		ROW_NUMBER() 
			OVER(Partition by apc.[Encounter Id]
				ORDER BY EVENT_PERFORMED_DT_TM DESC) as n
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT ev
		Left Join  [BH_REPORTING].[main].[APC_Daily] apc on apc.[Person ID] = ev.PERSON_ID
			and apc.[Last Episode Indicator] = 1
	Where 
		EVENT_CD = '6372238' 
		and EVENT_RESULT_NBR > 0
		and EVENT_END_DT_TM between DATEADD(Month,-6,apc.[Admission Date]) and COALESCE(apc.[Discharge Date], getdate())
	),

Folate as (
	Select 
		apc.[Encounter ID],
		PERSON_ID,
		EVENT_END_DT_TM,
		EVENT_RESULT_TXT,
		ROW_NUMBER() 
			OVER(Partition by apc.[Encounter Id]
				ORDER BY EVENT_PERFORMED_DT_TM DESC) as n
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT ev
		Left Join  [BH_REPORTING].[main].[APC_Daily] apc on apc.[Person ID] = ev.PERSON_ID
			and apc.[Last Episode Indicator] = 1
	Where 
		EVENT_CD = '6372975' 
		and EVENT_RESULT_NBR > 0
		and EVENT_END_DT_TM between DATEADD(Month,-6,apc.[Admission Date]) and COALESCE(apc.[Discharge Date], getdate())
	),

D2 as (
	Select 
		apc.[Encounter ID],
		PERSON_ID,
		EVENT_END_DT_TM,
		EVENT_RESULT_TXT,
		ROW_NUMBER() 
			OVER(Partition by apc.[Encounter Id]
				ORDER BY EVENT_PERFORMED_DT_TM DESC) as n
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT ev
		Left Join  [BH_REPORTING].[main].[APC_Daily] apc on apc.[Person ID] = ev.PERSON_ID
			and apc.[Last Episode Indicator] = 1
	Where 
		--PERSON_ID = '47013595'
		EVENT_CD = '6373555' 
		and EVENT_RESULT_NBR > 0
		and EVENT_END_DT_TM between DATEADD(Month,-6,apc.[Admission Date]) and COALESCE(apc.[Discharge Date], getdate())
	),

T4 as (
	Select 
		apc.[Encounter ID],
		PERSON_ID,
		EVENT_END_DT_TM,
		EVENT_RESULT_TXT,
		ROW_NUMBER() 
			OVER(Partition by apc.[Encounter Id]
				ORDER BY EVENT_PERFORMED_DT_TM DESC) as n
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT ev
		Left Join  [BH_REPORTING].[main].[APC_Daily] apc on apc.[Person ID] = ev.PERSON_ID
			and apc.[Last Episode Indicator] = 1
	Where --PERSON_ID = '47013595'
		EVENT_CD = '6372317' 
		and EVENT_RESULT_NBR > 0
		and EVENT_END_DT_TM between DATEADD(Month,-3,apc.[Admission Date]) and COALESCE(apc.[Discharge Date], getdate())
	),


POCT_02 as (
	Select ENCNTR_ID,
		EVENT_END_DT_TM,
		EVENT_RESULT_TXT,
		ROW_NUMBER() 
			OVER(Partition by ENCNTR_ID 
				ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT
	INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  ENCNTR_ID
	Where --ENCNTR_ID = '228882523'
		EVENT_CD = '219483968'
		and EVENT_RESULT_TXT IS NOT NULL
	),

POCT_C02 as (
	Select ENCNTR_ID,
		EVENT_END_DT_TM,
		EVENT_RESULT_TXT,
		ROW_NUMBER() 
			OVER(Partition by ENCNTR_ID 
				ORDER BY EVENT_PERFORMED_DT_TM ASC) as n
	from BH_DATAWAREHOUSE.dbo.PI_CDE_CLINICAL_EVENT
	INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  ENCNTR_ID
	Where --ENCNTR_ID = '228882523'
		EVENT_CD = '219483877'
		and EVENT_RESULT_TXT IS NOT NULL
	),

Antibiotics as (
	Select
		mo.[Encounter Id],
		[Route of Administration],
		min([Order DateTime]) as Ordered_DateTm,
		count([Order]) as n
	from [BH_REPORTING].[EPMA].[Medication_Orders] mo
	INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  mo.[Encounter Id]
	Where 
		--[Encounter Id] = '228882523'
		[Order Catalog] in ('trimethoprim','avibactam-ceftazidime','vancomycin',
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
									'ganciclovir','benzylpenicillin sodium','aciclovir','amikacin','amoxicillin','benzylpenicillin',
									'ceftriaxone','cefuroxime','ciprofloxacin','clarithromycin','clindamycin ','co-amoxiclav',
									'flucloxacillin','gentamicin','levofloxacin','meropenem','metronidazole',
									'piperacillin-tazobactam','teicoplanin','vancomycin','cefotaxime')
	Group by mo.[Encounter Id], [Route of Administration] 
		), 

Aspirin as (
	Select
		mo.[Encounter Id],
		count([Order]) as n
	from [BH_REPORTING].[EPMA].[Medication_Orders] mo
	INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  mo.[Encounter Id]
	Where [Order] = 'aspirin'
		--and [Encounter Id] = '228882523'
	Group by mo.[Encounter Id]
		),


Analgesics as (
	Select
		mo.[Encounter Id],
		[Route of Administration],
		min([Order DateTime]) as Ordered_DateTm,
		count([Order]) as n
	from [BH_REPORTING].[EPMA].[Medication_Orders] mo
	INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  mo.[Encounter Id]
	Where 
		--	
		[Order] in ('acetaminophe','aspirin','ibuprofen','naproxen','diclofenac',
			'ketorolac','celecoxib','meloxicam','salicylates','codeine','tramadol',
			'morphine','oxycodone','hydrocodone','fentanyl','hydromorphone','methadone',
			'choline salicylate','magnesium salicylate','paracetamol')
		and mo.[Encounter Id] = '221281510'	
		and [Route of Administration] IS NOT NULL
	group by mo.[Encounter Id], [Route of Administration]
	),

Diuretics as (
	Select
		mo.[Encounter Id],
		min([Order DateTime]) as Ordered_DateTm,
		count([Order]) as n
	from [BH_REPORTING].[EPMA].[Medication_Orders] mo
	INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  mo.[Encounter Id]
	Where 
		--[Encounter Id] = '228882523'		
		[Order] in ('furosemide','bumetanide','torsemide','hydrochlorothiazide',
			'bendroflumethiazide','chlorothiazide','metolazone',
			'spironolactone','amiloride','triamterene','acetazolamide',
			'brinzolamide','dorzolamide','mannitol','glycerin')
	group by mo.[Encounter Id]
	),

Prescribed as (
	SELECT 
	mo.[Encounter Id],
	SUM(CASE WHEN [Order] = 'aspirin' THEN 1 ELSE 0 END) AS 'aspirin',
	SUM(CASE WHEN [Order] = 'clopidogrel' THEN 1 ELSE 0 END) AS 'clopidogrel',
	SUM(CASE WHEN [Order] = 'ticagrelor' THEN 1 ELSE 0 END) AS 'ticagrelor',
	SUM(CASE WHEN [Order] = 'atorvastatin' THEN 1 ELSE 0 END) AS 'atorvastatin',
	SUM(CASE WHEN [Order] = 'apixaban' THEN 1 ELSE 0 END) AS 'apixaban',
	SUM(CASE WHEN [Order] = 'rivaroxaban' THEN 1 ELSE 0 END) AS 'rivaroxaban',
	SUM(CASE WHEN [Order] = 'dabigatran' THEN 1 ELSE 0 END) AS 'dabigatran'
  FROM [BH_REPORTING].[EPMA].[Medication_Orders] mo
  INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  mo.[Encounter Id]
  Where [order] in ('aspirin','clopidogrel',
					'ticagrelor','atorvastatin',
					'apixaban','rivaroxaban','dabigatran')
	--and [Encounter Id] = '228882523'
  Group by mo.[Encounter Id]
  ),

Max_Vitals as (
	SELECT a.Encounter_ID,
		 max(a.[Temperature Tympanic])	as Max_Temp,
		max(a.[Oxygen Flow Rate])		as Max_O2_Flow 
	FROM [BH_INFORMATION].[dbo].[Vw_SBH_IP_ED_Vital_Signs_TBL] a
	INNER JOIN [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] cs on cs.Latest_IP_Enc_id =  a.Encounter_ID
	Where --a.Encounter_ID = '228882523'
		[EWS Status Complete Ct] = 1
	group by a.Encounter_ID
	),

Pathway as (
	Select	ts.Latest_IP_Enc_id,
			ctr.[Discharge Date],
			ctr.[Pathway when discharged],
			ctr.[Total days the patient DID NOT meet the criteria to reside and not discharged] as Delay_Days,
			ROW_NUMBER() 
				OVER(Partition by ts.Latest_IP_Enc_id
					ORDER BY ctr.[Discharge Date] DESC) as n
	from [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] ts
	left Join [BH_INFORMATION].[dbo].[CRITERIA_TO_RESIDE_ADS_LATEST_METRICS] ctr	
		on ctr.MRN = ts.MRN
			and ctr.[Discharge Date] < ts.[Activity Date]
Where [Pathway when discharged] <> ''),

Avg_Delay as (
	Select ctr.MRN,
		Avg([Total days the patient DID NOT meet the criteria to reside and not discharged]) as Avg_Delay
	from [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] ts
	left Join [BH_INFORMATION].[dbo].[CRITERIA_TO_RESIDE_ADS_LATEST_METRICS] ctr	
		on ctr.MRN = ts.MRN
			and ctr.[Discharge Date] < ts.[Activity Date]
	Group by ctr.MRN)

Select 
	ts.OPA_ID,
	ts.[Person ID],
	ts.[Encounter_Id],
	ts.MRN,
	'>>>> DEMOGRAPHICS >>>>>' as '>>>> DEMOGRAPHICS >>>>>',
	ts.[Age on Appointment],
	ts.Gender,
	COALESCE(pmi.[Ethnic Category],
		[Ethnicity Data Dictionary – Discovery])	as Ethnicity,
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
	grid.[IMD Decile],
	wm.EVENT_RESULT_TXT								as Latest_Measured_Weight_This_Spell, 
	hm.EVENT_RESULT_TXT								as Latest_Measured_Height_This_Spell, 

	
	'>>>> OUTPATIENT DETAILS >>>>>>'				as '>>>> OUTPATIENT DETAILS >>>>>>',
	
	 [Activity_Date]
      ,[Appointment_Date]
      ,[Reporting_Site]
      ,[Physical_Site]
      ,[Physical_Site_not_Reporting_Site]
      ,ts.[Specialty]
      ,[Attendance Id]
      ,[Episode Id]
      ,[Fin Number]
      ,[Visit Id]
      ,ts.[CDS Record Type]
      ,ts.[Activity Date]
      ,ts.[Site for Reporting]
      ,ts.[Site Physical]
      ,ts.[Site Responsible]
      ,ts.[Site Original]
      ,ts.[Division]
      ,ts.[Sub-Division 1]
      ,[Spec]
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
      ,[Resource]
      ,[Resource Type]
      ,[Attended or Did Not Attend Code]
      ,[Attended or Did Not Attend]
      ,[Attendance Outcome]
      ,ts.[Consultant Code]
      ,ts.[Consultant]
      ,[Lead Clinician Type]
      ,ts.[Main Specialty]
      ,ts.[Treatment Function]
      ,ts.[Local Sub Specialty Code]
      ,ts.[Local Sub Specialty]
      ,[Booking Date]
      ,[Booking Staff]
      ,[Days from Booking to Appointment]
      ,[Weeks from Booking to Appointment]
      ,[Last DNA Cancel DateTime]
      ,ts.[Resident CCG]
      ,ts.[GP Code]
      ,ts.[GP Practice Code]
      ,ts.[Responsible CCG]
      ,[Overseas Visitor Status Code]
      ,[Referral Received Datetime]
      ,[Referral Source]
      ,[Referral Priority Code]
      ,[Referral Priority]
      ,[UBRN]
      ,[Referral Service Type Request]
      ,[Days Wait from Referral]
      ,ts.[Referring Consultant Code]
      ,ts.[Provider Org Code]
      ,ts.[Provider Org]
      ,ts.[RTT Status Code]
      ,ts.[RTT Status]
      ,[RTT Status Group]
      ,ts.[Patient Pathway Id]
      ,ts.[Patient Pathway Org Code]
      ,ts.[Commissioner Org]
      ,ts.[Commissioner Serial No]
      ,[NHS Service Agreement No]
      ,[Created By]
      ,[Last Updated By]
      ,[SUS Is Valid]
      ,ts.[Record Update Date]

	,'>>>>>>>> Outpatient Scores >>>>>>>>>>>>' as '>>>>>>>> Outpatient Scores >>>>>>>>>>>>',

	Ambulance_Score,
	Patient_Canx_Score,
	Hosp_Canx_Score,
	DNA_Score,
	Attend_Score,
	Attend_Last_Five_Years,
	DNA_Last_Five_Years,
	Hosp_Canx_Last_Five_Years,
	Patient_Canx_Last_Five_Years,
	Total_Appointments_Last_Five_Years
	
	,'>>>> Last Admission - Service Factors >>>>>'					as '>>>> Last Admission - Service Factors >>>>>',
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
      ,[Latest_Discharge_Date]
      ,[Days_Between_Discharge_and_Appointment]
      ,[Latest_Discharge_Destination]
      ,[Latest_Discharge_CDS_APC_ID]
      ,[Admin_Type]
      ,[Ward]
      ,[Last_IP_HRG]
      ,[Last_IP_Proc]
      ,[Avg_Charlston_Score_Last_24_Months]
      ,[Patient_Died]
      ,[IP_Diag_1]
      ,[IP_Spec]
      ,[IP_LoS]
      ,[Max_NEWS_Last_24_Months]
      ,[Highest_Rockwood_Last_24_Months],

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

	'>>>>>>>>>> Imaging >>>>>>>>>'					as '>>>>>>>>>> Imaging >>>>>>>>>',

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
into [BH_INFORMATION].[dbo].[WX_Outpatient_Training_Dataset]
from [BH_INFORMATION].[dbo].[WX_OP_Training_Set_Stage] ts
	Left Join [BH_REPORTING].[main].[PMI]								pmi			on pmi.[Person Id]			= ts.[Person ID]
	left Join [BH_REFERENCE].[dbo].[LKP_Postcode_IMD_2019_Deciles]		grid		on grid.[Postcode Varchar]	= pmi.PostCode
	left Join Weight_Measured											wm			on wm.ENCNTR_ID				= ts.Latest_IP_Enc_id
																						and wm.n = 1
	left Join Height_Measured											hm			on hm.ENCNTR_ID				= ts.Latest_IP_Enc_id
																						and hm.n = 1
	left join [BH_REPORTING].[main].[AE_Daily]							ae			on ae.[Encounter ID]		= ts.Latest_IP_Enc_id
	Left join Red_Blood_Count											rb			on rb.ENCNTR_ID				= ts.Latest_IP_Enc_id
	Left join [BH_REPORTING].[main].[APC_Daily]							ip			on ip.[Encounter ID]		= ts.Latest_IP_Enc_id
																						and ip.[Last Episode Flag] = 'Y'
	Left Join [BH_INFORMATION].[dbo].[WX_OP_Training_Patient_History]	ph			on ph.CDS_OPA_ID			= ts.[CDS OPA ID]
	Left Join [BH_INFORMATION].[dbo].[WX_OP_Training_LoS_History]		lh			on lh.CDS_OPA_ID			= ts.CDS_OPA_ID
	Left Join [BH_INFORMATION].[dbo].[WX_OP_Training_Problems] 			pp			on pp.CDS_OPA_ID			= ts.[CDS OPA ID]
	Left Join C_reactive												cr			on cr.ENCNTR_ID				= ts.Latest_IP_Enc_id
																						and cr.n = 1
	Left Join Haemo																	on Haemo.ENCNTR_ID			= ts.Latest_IP_Enc_id
																						and Haemo.n = 1
	Left Join Lactate																on Lactate.ENCNTR_ID		= ts.Latest_IP_Enc_id
																						and Lactate.n = 1
	Left Join White																	on White.ENCNTR_ID			= ts.Latest_IP_Enc_id
																						and White.n = 1
	Left Join Alanine																on Alanine.ENCNTR_ID		= ts.Latest_IP_Enc_id
																						and Alanine.n = 1
	Left Join Trop																	on Trop.ENCNTR_ID			= ts.Latest_IP_Enc_id
																						and Trop.n = 1
	Left Join Urea																	on Urea.ENCNTR_ID			= ts.Latest_IP_Enc_id
																						and Urea.n = 1	
	Left Join Creatinine															on Creatinine.ENCNTR_ID		= ts.Latest_IP_Enc_id
																						and Creatinine.n = 1
	Left Join eGFR																	on eGFR.ENCNTR_ID			= ts.Latest_IP_Enc_id
																						and eGFR.n = 1
	Left Join VB12																	on VB12.[Encounter ID]		= ts.Latest_IP_Enc_id
																						and VB12.n = 1
	Left Join Folate																on Folate.[Encounter ID]	= ts.Latest_IP_Enc_id
																						and Folate.n = 1
	Left Join D2																	on D2.[Encounter ID]		= ts.Latest_IP_Enc_id
																						and D2.n = 1
	Left Join T4																	on T4.[Encounter ID]		= ts.Latest_IP_Enc_id
																						and T4.n = 1
	Left Join POCT_02																on POCT_02.ENCNTR_ID		= ts.Latest_IP_Enc_id
																						and POCT_02.n = 1
	Left Join POCT_C02																on POCT_C02.ENCNTR_ID		= ts.latest_IP_Enc_id
																						and POCT_C02.n = 1
	Left Join Antibiotics													oa		on oa.[Encounter Id] = ts.Latest_IP_Enc_id
																						and oa.[Route of Administration] = 'oral' 
	Left Join Antibiotics													ia		on ia.[Encounter Id] = ts.Latest_IP_Enc_id
																						and ia.[Route of Administration] = 'intraVENOUS' 
	Left Join Analgesics													oanalgesics	on oanalgesics.[Encounter Id] = ts.Latest_IP_Enc_id
																						and oanalgesics.[Route of Administration] = 'oral' 
	Left Join Analgesics													ianalgesics	on ianalgesics.[Encounter Id] = ts.Latest_IP_Enc_id
																						and ianalgesics.[Route of Administration] = 'intraVENOUS' 
	Left Join Diuretics																on Diuretics.[Encounter Id] = ts.Latest_IP_Enc_id
	Left Join Prescribed													pres	on pres.[Encounter Id] = ts.Latest_IP_Enc_id
	Left Join [BH_INFORMATION].[dbo].[WX_IP_Training_Imaging]				im		on im.Admission_Encounter_Id = ts.Latest_IP_Enc_id
	Left Join Max_Vitals													mv		on mv.Encounter_ID = ts.Latest_IP_Enc_id
	Left Join [BH_INFORMATION].[dbo].[WX_IP_Training_Latest_Blood_Culture]	lbc		on lbc.[Encounter ID] = ts.Latest_IP_Enc_id
	Left Join [BH_INFORMATION].[dbo].[WX_IP_Training_Latest_Urea_Culture]	luc		on luc.[Encounter ID]	= ts.Latest_IP_Enc_id
	Left Join Pathway														pw		on pw.Latest_IP_Enc_id = ts.Latest_IP_Enc_id
																				and pw.n=1
	Left Join Avg_Delay														ad		on ad.MRN = ts.MRN
--Where ts.[Encounter ID] = '221281510'




--Select top 200 * from [BH_INFORMATION].[dbo].[WX_Outpatient_Training_Dataset] Order by DNA_Score desc
--Select * from [BH_INFORMATION].[dbo].[WX_OP_Training_Patient_History]
--Select * from [BH_INFORMATION].[dbo].[WX_OP_Training_LoS_History]


--Select * from [BH_INFORMATION].[dbo].[WX_Outpatient_Training_Dataset]