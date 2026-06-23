SELECT sum(counter_flag)
  FROM [BH_INFORMATION].[dbo].[WX_Outpatient_Training_Dataset]

Select  
	opa_id,
	REPLACE(CONVERT(varchar, TRIM(cds.[Usual_Address_PostCode])),' ','') as Usual_Post_Code,
	ROUND(SQRT(SQUARE(gg.[OSEAST1m] - ccw.[OSEAST1m])+SQUARE(gg.[OSNRTH1M] - ccw.[OSNRTH1M]))/100,0)*100 as Distance_To_Apppointment
FROM [BH_INFORMATION].[dbo].[WX_Outpatient_Training_Dataset] opt
Left Join [BH_DATAWAREHOUSE].[dbo].[CDS_OP_ALL] cds						on cds.[CDS_OPA_ID] = opt.opa_id
left join [BH_REFERENCE].[dbo].[Lkp_Grid_All] gg		
	on REPLACE(CONVERT(varchar, TRIM(cds.[Usual_Address_PostCode])),' ','') = REPLACE(CONVERT(varchar, TRIM(gg.PostCode_Varchar)),' ','') 
left join [BH_INFORMATION].[LIVE\TopuriaJ].[Clinic_Coordinates] ccw		on ccw.Site_CD = CASE WHEN cds.Locn_Site_Cd = 'R8T1Q' THEN 'R1HKH'
																								ELSE cds.Locn_Site_Cd end