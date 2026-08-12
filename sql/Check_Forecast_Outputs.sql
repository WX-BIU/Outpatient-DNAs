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
from [BH_INFORMATION].[dbo].[vw_Combined_Future_OP_Forecast]
Group by Reporting_Site


SELECT [Reporting_Site]
      ,count([MRN]) as n
      ,min([Activity_Date]) as Min_Date
	  ,max([Activity_Date]) as Max_Date
FROM [BH_INFORMATION].[dbo].[vw_Combined_Future_OP_Forecast]
Group by [Reporting_Site]


SELECT [Reporting_Site]
      ,count([MRN]) as n
      ,min([Activity_Date]) as Min_Date
	  ,max([Activity_Date]) as Max_Date
FROM [BH_INFORMATION].[dbo].[Newham_Future_OP_Forecast]
Group by [Reporting_Site]


SELECT [Reporting_Site]
      ,count([MRN]) as n
      ,min([Activity_Date]) as Min_Date
	  ,max([Activity_Date]) as Max_Date
FROM [BH_INFORMATION].[dbo].[Royal London_Future_OP_Forecast]
Group by [Reporting_Site]


SELECT [Reporting_Site]
      ,count([MRN]) as n
      ,min([Activity_Date]) as Min_Date
	  ,max([Activity_Date]) as Max_Date
FROM [BH_INFORMATION].[dbo].[Whipps Cross_Future_OP_Forecast]
Group by [Reporting_Site]

SELECT [Reporting_Site]
      ,count([MRN]) as n
      ,min([Activity_Date]) as Min_Date
	  ,max([Activity_Date]) as Max_Date
FROM [BH_INFORMATION].[dbo].[St Barts_Future_OP_Forecast]
Group by [Reporting_Site]


Select * from [BH_INFORMATION].[dbo].[Whipps Cross_Future_OP_Forecast] where MRN = @example_mrn

SELECT top 10  * FROM [BH_INFORMATION].[dbo].[OP_Future_Dataset] where MRN = @example_mrn



