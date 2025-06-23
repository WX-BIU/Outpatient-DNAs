/******* Training Counts *****************/
Select count(*) from [BH_INFORMATION].[dbo].[OP_Training_Appointments]
Select count(*) from [BH_INFORMATION].[dbo].[OP_Training_Historic_IP]
Select count(*) from [BH_INFORMATION].[dbo].[OP_Training_Historic_Charlston_Score]
Select count(*) from [BH_INFORMATION].[dbo].[OP_Training_Max_NEWS]
Select count(*) from [BH_INFORMATION].[dbo].[OP_Training_Appointments]
Select count(*) from [BH_INFORMATION].[dbo].[WX_OP_Training_OP_Scores]
Select count(*) from [BH_INFORMATION].[dbo].[WX_OP_Training_Ambulance_Scores]
Select count(*) from [BH_INFORMATION].[dbo].[OP_Training_Set_Stage]
Select count(*) from [BH_INFORMATION].[dbo].[OP_Training_Distance_Scores]


Select 
	Reporting_Site,
	count(*) as n,
	sum(DNA_Forecast) as DNA,
	CAST(sum(DNA_Forecast) as Float) / CAST(count(*) as Float) as Forecast_Rate
from Trust_Future_OP_Forecast
Group by Reporting_Site
