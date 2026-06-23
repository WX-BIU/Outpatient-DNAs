/******** Function to calculate Outpatient attendance scores ******/

/***** Included in stage 1 of the main OP load */


Select ts.OPA_Id,
	count(opa.[Attended or Did Not Attend Code])						as Total_Appointments_Last_Five_Years,

	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] = 2 THEN 1 else 0 end) as Patient_Canx_Last_Five_Years,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] = 4 THEN 1 else 0 end) as Hosp_Canx_Last_Five_Years,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] in (5,6) THEN 1 else 0 end) as Attend_Last_Five_Years,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] in (3,7) THEN 1 else 0 end) as DNA_Last_Five_Years,

	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] = 2 
		THEN 1/SQRT(DATEDIFF(day,opa.[Activity Date], getdate())) 
		else 0 end)														as Patient_Canx_Score,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] = 4 
		THEN 1/SQRT(DATEDIFF(day,opa.[Activity Date], getdate())) 
		else 0 end)														as Hosp_Canx_Score,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code]  in (5,6) 
		THEN 1/SQRT(DATEDIFF(day,opa.[Activity Date], getdate())) 
		else 0 end)														as Attend_Score,
	SUM(CASE WHEN opa.[Attended or Did Not Attend Code] in (3,7) 
		THEN 1/SQRT(DATEDIFF(day,opa.[Activity Date], getdate())) 
		else 0 end)														as DNA_Score
from [BH_INFORMATION].[dbo].[WX_Outpatient_Training_Dataset] ts
Left Join [BH_REPORTING].[main].[OPA_Daily] opa on opa.[Person Id] = ts.[Person ID]
	and opa.[Activity Date] < ts.Activity_Date
	and opa.[Activity Date] >= DATEADD(year,-5,ts.Activity_Date)
Group by ts.OPA_Id

Select ts.OPA_Id,
		sum(1/SQRT(DATEDIFF(day,ae.[Arrival Date], getdate()))) as Ambulance_Score
from [BH_INFORMATION].[dbo].[WX_Outpatient_Training_Dataset] ts
Left Join [BH_REPORTING].[main].[AE_Daily] ae on ae.[Person ID] = ts.[Person ID]
	and ae.[Arrival Date] >= DATEADD(year,-5,ts.Activity_Date)
	and ae.[Arrival Mode CDS] = 'Ambulance'
Group by ts.OPA_Id




