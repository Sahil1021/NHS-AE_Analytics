# DAX measures

```dax
Attendances = SUM(fact_ae[attendances_type1]) + SUM(fact_ae[attendances_type2]) + SUM(fact_ae[attendances_type3])
```
```dax
Breaches = SUM(fact_ae[breaches_type1]) + SUM(fact_ae[breaches_type2]) + SUM(fact_ae[breaches_type3])
```
```dax
Performance = DIVIDE([Attendances] - [Breaches], [Attendances])
```
```dax
Type 1 Attendances = SUM(fact_ae[attendances_type1])
```
```dax
Type 1 Breaches = SUM(fact_ae[breaches_type1])
```
```dax
Type 1 Performance = DIVIDE([Type 1 Attendances] - [Type 1 Breaches], [Type 1 Attendances])
```
```dax
Admissions via A&E = SUM(fact_ae[admissions_type1]) + SUM(fact_ae[admissions_type2]) + SUM(fact_ae[admissions_type3])
```
```dax
Waits Over 12 Hours = SUM(fact_ae[waits_over_12_hours])
```
```dax
Latest Month Performance =
VAR LatestMonth = MAX(dim_month[month_id])
RETURN CALCULATE([Performance], ALL(dim_month), dim_month[month_id] = LatestMonth)
```
```dax
Change On Last Year =
VAR LatestMonth = MAX(dim_month[month_id])
VAR LastYear = CALCULATE([Performance], ALL(dim_month), dim_month[month_id] = LatestMonth - 100)
RETURN IF(NOT ISBLANK(LastYear), [Latest Month Performance] - LastYear)
```
```dax
Forecast Breaches = SUM(forecast_breaches[breaches])
```
