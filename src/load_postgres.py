"""Build the PostgreSQL star schema from the clean table."""
import pandas as pd
from sqlalchemy import text

from clean import clean_rows, make_providers, read_raw
from settings import SQL_FOLDER, get_engine, get_setting


def create_database():
    """Create the project database if it does not exist yet."""
    name = get_setting("PG_DB")
    engine = get_engine("postgres").execution_options(isolation_level="AUTOCOMMIT")
    with engine.connect() as connection:
        found = connection.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": name}
        ).first()
        if found is None:
            connection.execute(text(f'CREATE DATABASE "{name}"'))
            print("Created database", name)


def make_months(clean):
    """Return one row per month with its calendar details."""
    months = pd.DataFrame({"month_start": sorted(clean["month_start"].unique())})
    date = months["month_start"].dt

    months["month_id"] = date.year * 100 + date.month
    months["calendar_year"] = date.year
    months["month_number"] = date.month
    months["month_name"] = date.strftime("%B")
    months["month_label"] = date.strftime("%b %Y")

    # The NHS year starts in April, so January to March belong to the year before
    start_year = date.year - (date.month < 4).astype(int)
    months["financial_year"] = (
        start_year.astype(str) + "-" + (start_year + 1).astype(str).str[-2:]
    )
    return months


def make_regions(clean):
    """Return one row per region with an id."""
    regions = pd.DataFrame({"region_name": sorted(clean["region_name"].unique())})
    regions["region_id"] = range(1, len(regions) + 1)
    return regions


def make_fact(clean, months, providers, regions):
    """Swap names and dates for the ids of the dimension tables."""
    fact = clean.merge(months[["month_start", "month_id"]], on="month_start")
    fact = fact.merge(providers[["provider_code", "provider_id"]], on="provider_code")
    fact = fact.merge(regions, on="region_name")
    return fact.drop(columns=["month_start", "provider_code", "provider_name", "region_name"])


def run_sql_file(connection, file_name):
    """Run every statement in one SQL file."""
    connection.exec_driver_sql((SQL_FOLDER / file_name).read_text(encoding="utf-8"))


def main():
    clean = clean_rows(read_raw())

    months = make_months(clean)
    regions = make_regions(clean)
    providers = make_providers(clean)
    providers["provider_id"] = range(1, len(providers) + 1)
    fact = make_fact(clean, months, providers, regions)

    create_database()

    # One transaction: if any step fails, the old tables stay as they were
    with get_engine().begin() as connection:
        run_sql_file(connection, "01_schema.sql")
        months.to_sql("dim_month", connection, if_exists="append", index=False)
        regions.to_sql("dim_region", connection, if_exists="append", index=False)
        providers.to_sql("dim_provider", connection, if_exists="append", index=False)
        fact.to_sql("fact_ae", connection, if_exists="append", index=False, chunksize=1000)
        run_sql_file(connection, "02_views.sql")

    print(len(months), "months,", len(regions), "regions,", len(providers), "providers")
    print(len(fact), "fact rows loaded")


if __name__ == "__main__":
    main()
