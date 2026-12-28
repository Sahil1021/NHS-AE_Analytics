"""Read the raw rows from MongoDB and turn them into one clean table."""
import pandas as pd

from settings import get_raw_collection

# In the files the main columns leave out booked appointments,
# so each clean column adds the two together.
ATTENDANCES = "A&E attendances "
BOOKED_ATTENDANCES = "A&E attendances Booked Appointments "
BREACHES = "Attendances over 4hrs "
BOOKED_BREACHES = "Attendances over 4hrs Booked Appointments "

SIMPLE_COLUMNS = {
    "Patients who have waited 4-12 hs from DTA to admission": "waits_4_to_12_hours",
    "Patients who have waited 12+ hrs from DTA to admission": "waits_over_12_hours",
    "Emergency admissions via A&E - Type 1": "admissions_type1",
    "Emergency admissions via A&E - Type 2": "admissions_type2",
    "Emergency admissions via A&E - Other A&E department": "admissions_type3",
    "Other emergency admissions": "admissions_other",
}


def read_raw():
    """Return all raw rows from MongoDB as a table, with their month."""
    rows = []
    for document in get_raw_collection().find().sort("_id"):
        row = document["row"]
        row["month"] = document["month"]
        rows.append(row)
    return pd.DataFrame(rows)


def remove_totals(raw):
    """Drop the England total row found in every file."""
    is_total = raw["Org Code"].str.strip().str.upper() == "TOTAL"
    return raw[~is_total]


def to_number(column):
    """Turn text into whole numbers. Anything that is not a number stops the script."""
    return pd.to_numeric(column.str.strip()).astype("int64")


def clean_rows(raw):
    """Return one tidy row per provider and month."""
    raw = remove_totals(raw)

    clean = pd.DataFrame()
    clean["month_start"] = pd.to_datetime(raw["month"] + "-01")
    clean["provider_code"] = raw["Org Code"].str.strip().str.upper()
    clean["provider_name"] = raw["Org name"].str.strip()
    clean["region_name"] = (
        raw["Parent Org"].str.strip().str.replace("NHS ENGLAND ", "").str.title()
    )
    clean["region_name"] = clean["region_name"].replace(
        {
            "East Of England": "East of England",
            "North East And Yorkshire": "North East and Yorkshire",
        }
    )

    departments = {
        "type1": ("Type 1", "Type 1"),
        "type2": ("Type 2", "Type 2"),
        "type3": ("Other A&E Department", "Other Department"),
    }
    for name, (attended, other) in departments.items():
        clean["attendances_" + name] = to_number(raw[ATTENDANCES + attended]) + to_number(
            raw[BOOKED_ATTENDANCES + other]
        )
        clean["breaches_" + name] = to_number(raw[BREACHES + other]) + to_number(
            raw[BOOKED_BREACHES + other]
        )

    for old_name, new_name in SIMPLE_COLUMNS.items():
        clean[new_name] = to_number(raw[old_name])

    return clean.reset_index(drop=True)


def make_providers(clean):
    """Return one row per provider code, using its most recent name."""
    latest = clean.sort_values("month_start").drop_duplicates("provider_code", keep="last")
    providers = latest[["provider_code", "provider_name"]].copy()

    # NHS trusts have three-character codes starting with R
    providers["is_nhs_trust"] = providers["provider_code"].str.fullmatch("R[A-Z0-9]{2}")
    return providers.sort_values("provider_code")


def main():
    clean = clean_rows(read_raw())
    providers = make_providers(clean)
    print(len(clean), "clean rows")
    print(len(providers), "providers, of which", providers["is_nhs_trust"].sum(), "NHS trusts")


if __name__ == "__main__":
    main()
