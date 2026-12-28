"""Checks on the loaded data in MongoDB and PostgreSQL."""
import pandas as pd
import pytest

from download import FIRST_MONTH, LAST_MONTH
from settings import REFERENCE_FOLDER, get_engine, get_raw_collection

DEPARTMENTS = ["type1", "type2", "type3"]


@pytest.fixture(scope="module")
def fact():
    query = "SELECT f.*, m.month_start FROM fact_ae f JOIN dim_month m USING (month_id)"
    return pd.read_sql(query, get_engine(), parse_dates=["month_start"])


def test_every_month_is_present(fact):
    expected = set(pd.period_range(FIRST_MONTH, LAST_MONTH, freq="M"))
    assert set(fact["month_start"].dt.to_period("M")) == expected


def test_row_count_matches_mongodb(fact):
    # Each month has exactly one total row, which cleaning removes
    collection = get_raw_collection()
    months = len(collection.distinct("month"))
    assert len(fact) == collection.count_documents({}) - months


def test_no_duplicate_provider_and_month(fact):
    assert not fact.duplicated(["month_id", "provider_id"]).any()


def test_no_blank_or_negative_values(fact):
    assert not fact.isna().any().any()
    assert (fact.drop(columns="month_start") >= 0).all().all()


@pytest.mark.parametrize("department", DEPARTMENTS)
def test_breaches_never_exceed_attendances(fact, department):
    assert (fact["breaches_" + department] <= fact["attendances_" + department]).all()


def test_there_are_seven_regions(fact):
    assert fact["region_id"].nunique() == 7


def test_totals_match_published_national_figures(fact):
    published = pd.read_excel(
        REFERENCE_FOLDER / "national_time_series.xls",
        sheet_name="Performance", header=None, skiprows=14, engine="calamine",
    )
    # Column 1 is the month. Columns 2-4 are within 4 hours and 6-8 over 4 hours.
    published = published[pd.to_datetime(published[1], errors="coerce").notna()]
    published = published.set_index(pd.to_datetime(published[1]))

    ours = fact.groupby("month_start").sum()
    published = published.loc[ours.index]
    for position, department in enumerate(DEPARTMENTS):
        within = published[2 + position].astype(int)
        over = published[6 + position].astype(int)
        assert (ours["breaches_" + department] == over).all()
        assert (ours["attendances_" + department] == within + over).all()
