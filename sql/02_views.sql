-- Performance is the share of patients seen within 4 hours.
-- NULLIF stops a divide by zero when a provider has no attendances.

-- Building block: totals for all A&E types on every fact row.
CREATE OR REPLACE VIEW v_fact_totals AS
SELECT
    f.month_id, m.month_start, f.provider_id, f.region_id,
    f.attendances_type1, f.breaches_type1,
    f.attendances_type1 + f.attendances_type2 + f.attendances_type3 AS attendances_all,
    f.breaches_type1 + f.breaches_type2 + f.breaches_type3          AS breaches_all,
    f.admissions_type1 + f.admissions_type2 + f.admissions_type3    AS admissions_via_ae,
    f.waits_over_12_hours
FROM fact_ae AS f
JOIN dim_month AS m ON m.month_id = f.month_id;

-- England by month, with the change since the same month a year earlier.
CREATE OR REPLACE VIEW v_national_month AS
WITH monthly AS (
    SELECT
        month_start,
        SUM(attendances_all)     AS attendances_all,
        SUM(breaches_all)        AS breaches_all,
        SUM(attendances_type1)   AS attendances_type1,
        SUM(breaches_type1)      AS breaches_type1,
        SUM(admissions_via_ae)   AS admissions_via_ae,
        SUM(waits_over_12_hours) AS waits_over_12_hours
    FROM v_fact_totals
    GROUP BY month_start
),
rates AS (
    SELECT
        *,
        100.0 * (1 - breaches_all::NUMERIC   / NULLIF(attendances_all, 0))   AS performance_all,
        100.0 * (1 - breaches_type1::NUMERIC / NULLIF(attendances_type1, 0)) AS performance_type1
    FROM monthly
)
SELECT
    *,
    performance_all   - LAG(performance_all, 12)   OVER (ORDER BY month_start) AS change_all_points,
    performance_type1 - LAG(performance_type1, 12) OVER (ORDER BY month_start) AS change_type1_points
FROM rates;

-- Each region by month, with yearly change and a rank within the month.
CREATE OR REPLACE VIEW v_region_month AS
WITH monthly AS (
    SELECT
        t.month_start, r.region_name,
        SUM(t.attendances_all)   AS attendances_all,
        SUM(t.breaches_all)      AS breaches_all,
        SUM(t.attendances_type1) AS attendances_type1,
        SUM(t.breaches_type1)    AS breaches_type1,
        SUM(t.admissions_via_ae) AS admissions_via_ae
    FROM v_fact_totals AS t
    JOIN dim_region AS r ON r.region_id = t.region_id
    GROUP BY t.month_start, r.region_name
),
rates AS (
    SELECT
        *,
        100.0 * (1 - breaches_all::NUMERIC   / NULLIF(attendances_all, 0))   AS performance_all,
        100.0 * (1 - breaches_type1::NUMERIC / NULLIF(attendances_type1, 0)) AS performance_type1
    FROM monthly
)
SELECT
    *,
    performance_all - LAG(performance_all, 12)
        OVER (PARTITION BY region_name ORDER BY month_start) AS change_all_points,
    performance_type1 - LAG(performance_type1, 12)
        OVER (PARTITION BY region_name ORDER BY month_start) AS change_type1_points,
    RANK() OVER (PARTITION BY month_start ORDER BY performance_all DESC)   AS rank_all,
    RANK() OVER (PARTITION BY month_start ORDER BY performance_type1 DESC) AS rank_type1
FROM rates;

-- Each provider by month. Some providers miss months, so the yearly change
-- joins on the exact month a year earlier instead of counting back 12 rows.
CREATE OR REPLACE VIEW v_provider_month AS
WITH rates AS (
    SELECT
        t.month_start, t.provider_id, p.provider_code, p.provider_name, p.is_nhs_trust,
        r.region_name,
        t.attendances_all, t.breaches_all, t.attendances_type1, t.breaches_type1,
        100.0 * (1 - t.breaches_all::NUMERIC   / NULLIF(t.attendances_all, 0))   AS performance_all,
        100.0 * (1 - t.breaches_type1::NUMERIC / NULLIF(t.attendances_type1, 0)) AS performance_type1
    FROM v_fact_totals AS t
    JOIN dim_provider AS p ON p.provider_id = t.provider_id
    JOIN dim_region   AS r ON r.region_id = t.region_id
)
SELECT
    now.*,
    now.performance_all   - before.performance_all   AS change_all_points,
    now.performance_type1 - before.performance_type1 AS change_type1_points
FROM rates AS now
LEFT JOIN rates AS before
    ON  before.provider_id = now.provider_id
    AND before.month_start = now.month_start - INTERVAL '1 year';

-- Major (Type 1) A&E providers ranked over the latest 12 months.
CREATE OR REPLACE VIEW v_provider_ranking AS
WITH latest_year AS (
    SELECT
        p.provider_code, p.provider_name, r.region_name,
        COUNT(*)                 AS months_reported,
        SUM(t.attendances_type1) AS attendances_type1,
        SUM(t.breaches_type1)    AS breaches_type1,
        100.0 * (1 - SUM(t.breaches_type1)::NUMERIC / SUM(t.attendances_type1)) AS performance_type1
    FROM v_fact_totals AS t
    JOIN dim_provider AS p ON p.provider_id = t.provider_id
    JOIN dim_region   AS r ON r.region_id = t.region_id
    WHERE t.attendances_type1 > 0
      AND t.month_start > (SELECT MAX(month_start) FROM dim_month) - INTERVAL '12 months'
    GROUP BY p.provider_code, p.provider_name, r.region_name
)
SELECT
    *,
    RANK() OVER (ORDER BY performance_type1 DESC)                          AS rank_in_england,
    RANK() OVER (PARTITION BY region_name ORDER BY performance_type1 DESC) AS rank_in_region
FROM latest_year;
