-- Star schema: one fact table in the middle, three dimension tables around it.

DROP TABLE IF EXISTS fact_ae, dim_month, dim_provider, dim_region CASCADE;

CREATE TABLE dim_month (
    month_id       INTEGER PRIMARY KEY,          -- for example 202611
    month_start    DATE NOT NULL UNIQUE,
    calendar_year  INTEGER NOT NULL,
    month_number   INTEGER NOT NULL CHECK (month_number BETWEEN 1 AND 12),
    month_name     TEXT NOT NULL,
    month_label    TEXT NOT NULL,                -- for example Nov 2026
    financial_year TEXT NOT NULL                 -- April to March, for example 2026-27
);

CREATE TABLE dim_region (
    region_id   INTEGER PRIMARY KEY,
    region_name TEXT NOT NULL UNIQUE
);

CREATE TABLE dim_provider (
    provider_id   INTEGER PRIMARY KEY,
    provider_code TEXT NOT NULL UNIQUE,
    provider_name TEXT NOT NULL,
    is_nhs_trust  BOOLEAN NOT NULL
);

CREATE TABLE fact_ae (
    month_id            INTEGER NOT NULL REFERENCES dim_month,
    provider_id         INTEGER NOT NULL REFERENCES dim_provider,
    region_id           INTEGER NOT NULL REFERENCES dim_region,
    attendances_type1   INTEGER NOT NULL,
    breaches_type1      INTEGER NOT NULL,
    attendances_type2   INTEGER NOT NULL,
    breaches_type2      INTEGER NOT NULL,
    attendances_type3   INTEGER NOT NULL,
    breaches_type3      INTEGER NOT NULL,
    waits_4_to_12_hours INTEGER NOT NULL,
    waits_over_12_hours INTEGER NOT NULL,
    admissions_type1    INTEGER NOT NULL,
    admissions_type2    INTEGER NOT NULL,
    admissions_type3    INTEGER NOT NULL,
    admissions_other    INTEGER NOT NULL,
    PRIMARY KEY (month_id, provider_id)
);
