import re
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

BASE_URL = (
    "https://www.england.nhs.uk/statistics/statistical-work-areas/"
    "ae-waiting-times-and-activity/ae-attendances-and-emergency-admissions-"
)
YEARS = ["2023-24", "2024-25", "2025-26", "2026-27"]
FIRST_MONTH = "2023-12"
LAST_MONTH = "2026-11"

DATA_FOLDER = Path(__file__).resolve().parent.parent / "data"
RAW_FOLDER = DATA_FOLDER / "raw"


def get_csv_links(page_url):
    """Return the text and address of every CSV link on one NHS page."""
    response = requests.get(page_url, timeout=30)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    links = []
    for tag in soup.find_all("a", href=True):
        if tag["href"].lower().endswith(".csv"):
            links.append({"text": tag.get_text(strip=True), "url": tag["href"]})

    return links


def get_month(link_text):
    """Turn text like 'Monthly A&E August 2026 (CSV)' into '2026-08'."""
    match = re.search(r"([A-Za-z]+)\s+(20\d{2})", link_text)
    if match is None:
        raise ValueError("No month found in: " + link_text)

    month_name = match.group(1)
    year = match.group(2)
    date = datetime.strptime(month_name + " " + year, "%B %Y")

    return date.strftime("%Y-%m")


def find_files():
    """Return one row per month in our window: month, link text and address."""
    files = []
    for year in YEARS:
        for link in get_csv_links(BASE_URL + year + "/"):
            month = get_month(link["text"])
            if FIRST_MONTH <= month <= LAST_MONTH:
                files.append({"month": month, "text": link["text"], "url": link["url"]})

    return pd.DataFrame(files).sort_values("month")


def check_months(files):
    """Stop if any month is missing or appears more than once."""
    expected = pd.period_range(FIRST_MONTH, LAST_MONTH, freq="M").astype(str)
    missing = sorted(set(expected) - set(files["month"]))
    repeated = sorted(files.loc[files["month"].duplicated(), "month"])

    if missing or repeated:
        raise ValueError(f"Missing months: {missing}. Repeated months: {repeated}")


def download_file(url, month):
    """Save one CSV as data/raw/<month>.csv, unchanged."""
    response = requests.get(url, timeout=30)
    response.raise_for_status()

    path = RAW_FOLDER / (month + ".csv")
    path.write_bytes(response.content)

    return path


def check_file(path, month):
    """Stop if the month written inside the file is not the month we expected."""
    first_period = pd.read_csv(path)["Period"].iloc[0]
    expected = datetime.strptime(month, "%Y-%m").strftime("MSitAE-%B-%Y").upper()

    if first_period.strip().upper() != expected:
        raise ValueError(f"{path.name} contains {first_period}, expected {expected}")


def main():
    RAW_FOLDER.mkdir(parents=True, exist_ok=True)

    files = find_files()
    check_months(files)

    for file in files.to_dict("records"):
        path = download_file(file["url"], file["month"])
        check_file(path, file["month"])
        print("Saved", path.name, "from", file["text"])

    files.to_csv(DATA_FOLDER / "file_list.csv", index=False)
    print(len(files), "files downloaded, from", FIRST_MONTH, "to", LAST_MONTH)


if __name__ == "__main__":
    main()
