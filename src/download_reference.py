"""Download the published national figures and the NHS region boundaries."""
import requests
from bs4 import BeautifulSoup

from settings import REFERENCE_FOLDER

NHS_PAGE = (
    "https://www.england.nhs.uk/statistics/statistical-work-areas/"
    "ae-waiting-times-and-activity/"
)
BOUNDARY_URL = (
    "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/"
    "NHS_England_Regions_January_2024_EN_BSC/FeatureServer/0/query"
)


def find_national_file():
    """Return the address of the monthly national time series."""
    response = requests.get(NHS_PAGE, timeout=30)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup.find_all("a", href=True):
        if tag.get_text(strip=True).startswith("Monthly A&E Time Series"):
            return tag["href"]

    raise ValueError("The monthly time series link was not found")


def save(url, file_name, params=None):
    """Download one file into data/reference."""
    response = requests.get(url, params=params, timeout=60)
    response.raise_for_status()
    (REFERENCE_FOLDER / file_name).write_bytes(response.content)
    print("Saved", file_name)


def main():
    REFERENCE_FOLDER.mkdir(parents=True, exist_ok=True)
    save(find_national_file(), "national_time_series.xls")
    save(
        BOUNDARY_URL,
        "nhs_regions.geojson",
        params={"where": "1=1", "outFields": "*", "outSR": 4326, "f": "geojson"},
    )


if __name__ == "__main__":
    main()
