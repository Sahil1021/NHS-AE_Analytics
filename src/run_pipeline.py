"""Run every step of the project in order."""
import clean
import download
import download_reference
import forecast
import load_postgres
import load_raw
import make_map

STEPS = [
    ("Download monthly files", download),
    ("Download reference files", download_reference),
    ("Load raw rows into MongoDB", load_raw),
    ("Check cleaning", clean),
    ("Load PostgreSQL", load_postgres),
    ("Draw map", make_map),
    ("Forecast breaches", forecast),
]

if __name__ == "__main__":
    for name, step in STEPS:
        print("\n==", name)
        step.main()
