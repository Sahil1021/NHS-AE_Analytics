"""Load every CSV row, unchanged, into MongoDB."""
import pandas as pd

from settings import RAW_FOLDER, get_raw_collection


def read_rows(path, source_url):
    """Turn one CSV file into a list of documents, one per row."""
    # dtype=str and keep_default_na=False keep every value exactly as written
    table = pd.read_csv(path, dtype=str, keep_default_na=False)

    documents = []
    for row_number, row in enumerate(table.to_dict("records"), start=1):
        documents.append(
            {
                "_id": f"{path.stem}_{row_number}",
                "month": path.stem,
                "row_number": row_number,
                "source_file": source_url.split("/")[-1],
                "row": row,
            }
        )
    return documents


def load_month(collection, month, documents):
    """Replace one month, so running again never creates duplicates."""
    collection.delete_many({"month": month})
    collection.insert_many(documents)


def main():
    collection = get_raw_collection()
    file_list = pd.read_csv(RAW_FOLDER.parent / "file_list.csv")

    total = 0
    for file in file_list.to_dict("records"):
        documents = read_rows(RAW_FOLDER / (file["month"] + ".csv"), file["url"])
        load_month(collection, file["month"], documents)
        total = total + len(documents)

    stored = collection.count_documents({})
    print(total, "rows read,", stored, "documents in MongoDB")
    if stored != total:
        raise ValueError("MongoDB does not hold the same number of rows as the files")


if __name__ == "__main__":
    main()
