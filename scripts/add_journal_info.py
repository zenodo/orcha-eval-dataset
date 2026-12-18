"""Add ISSNs and journal information from Crossref to the metadata JSON files."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from urllib.parse import quote

import requests

METADATA_DIR = Path(__file__).resolve().parent.parent / "metadata"

JOURNAL_FIELDS = {
    "container-title": "title",
    "volume": "volume",
    "issue": "issue",
    "page": "pages",
    "article-number": "article_number",
}

# A page or page range under 1000, like "8" or "10-15". Some publishers put the
# article number, such as "012125" or "P05021", in Crossref's page field instead.
PAGES = re.compile(r"[1-9]\d{0,2}(-[1-9]\d{0,2})?")


def fetch_fields(session: requests.Session, doi: str) -> dict:
    url = "https://api.crossref.org/works/" + quote(doi, safe="")
    for attempt in range(5):
        response = session.get(url)
        if response.status_code != 429:  # rate limited
            break
        time.sleep(int(response.headers.get("Retry-After", 0)) or 2**attempt)
    if response.status_code == 404:  # not a Crossref DOI, e.g. Zenodo or arXiv
        return {}
    response.raise_for_status()
    work = response.json()["message"]

    fields = {}
    if work.get("issn-type"):
        fields["issn"] = work["issn-type"]
    if work.get("type") == "journal-article":
        journal = {key: work[k] for k, key in JOURNAL_FIELDS.items() if work.get(k)}
        pages = journal.pop("pages", "")
        if PAGES.fullmatch(pages):
            journal["pages"] = pages
        elif pages and "article_number" not in journal:
            journal["article_number"] = pages
        if "title" in journal:
            journal["title"] = journal["title"][0]
            fields["journal"] = journal
    return fields


def main() -> None:
    session = requests.Session()
    session.headers["User-Agent"] = "orcha-eval-dataset/0.1"

    for metadata_path in sorted(METADATA_DIR.glob("*.json")):
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if not metadata.get("doi"):  # don't fetch fields for records with no doi
            continue
        print(f"Fetching journal information for {metadata_path.stem}")
        fields = fetch_fields(session, metadata["doi"])
        if not fields:
            continue

        # Remove issn/journal values from a previous run, if any.
        for key in fields:
            metadata.pop(key, None)

        # Copy everything over, inserting the new fields right after "doi".
        result = {}
        for key, value in metadata.items():
            result[key] = value
            if key == "doi":
                result.update(fields)
        metadata_path.write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
