"""Tests of the cleaning rules on small made-up rows. No database needed."""
import pandas as pd
import pytest

from clean import (
    ATTENDANCES, BOOKED_ATTENDANCES, BOOKED_BREACHES, BREACHES, SIMPLE_COLUMNS,
    clean_rows, make_providers,
)


def make_row(code, name="TEST TRUST", region="NHS ENGLAND LONDON", month="2026-01"):
    row = {"Org Code": code, "Org name": name, "Parent Org": region, "month": month}
    for department in ["Type 1", "Type 2", "Other Department"]:
        attended = department.replace("Other Department", "Other A&E Department")
        row[ATTENDANCES + attended] = "100"
        row[BOOKED_ATTENDANCES + department] = "10"
        row[BREACHES + department] = "20"
        row[BOOKED_BREACHES + department] = "2"
    for column in SIMPLE_COLUMNS:
        row[column] = "5"
    return row


def test_total_rows_are_removed_however_they_are_written():
    raw = pd.DataFrame([make_row("RAA"), make_row("TOTAL"), make_row("Total ")])
    assert list(clean_rows(raw)["provider_code"]) == ["RAA"]


def test_booked_appointments_are_added():
    clean = clean_rows(pd.DataFrame([make_row("RAA")]))
    assert clean.loc[0, "attendances_type1"] == 110
    assert clean.loc[0, "breaches_type3"] == 22


def test_region_spaces_are_trimmed():
    raw = pd.DataFrame(
        [make_row("RAA", region="NHS ENGLAND EAST OF ENGLAND "),
         make_row("RBB", region="NHS ENGLAND EAST OF ENGLAND")]
    )
    assert clean_rows(raw)["region_name"].unique().tolist() == ["East of England"]


def test_text_in_a_number_column_stops_the_script():
    row = make_row("RAA")
    row["Other emergency admissions"] = "unknown"
    with pytest.raises(ValueError):
        clean_rows(pd.DataFrame([row]))


def test_latest_provider_name_is_kept_and_trusts_are_marked():
    raw = pd.DataFrame(
        [make_row("RAA", name="NEW NAME", month="2026-02"),
         make_row("RAA", name="OLD NAME", month="2026-01"),
         make_row("NXY12", name="WALK IN CENTRE")]
    )
    providers = make_providers(clean_rows(raw)).set_index("provider_code")
    assert providers.loc["RAA", "provider_name"] == "NEW NAME"
    assert providers.loc["RAA", "is_nhs_trust"]
    assert not providers.loc["NXY12", "is_nhs_trust"]
