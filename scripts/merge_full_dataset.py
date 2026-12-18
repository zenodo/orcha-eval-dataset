"""Merge the full evaluation dataset into this repository.

The argument is the folder you downloaded the CERNBox dataset to, which holds
Files/ and Metadata/ (e.g. full-dataset).

For each CERNBox metadata file:

- If the record is already in this repository, its metadata file is replaced
  with the CERNBox version. Its PDF is not copied, and its file_paths entry
  is left unchanged, so records we download from arXiv instead of hosting
  (for copyright reasons) are not added to the repository.
- Otherwise, the PDF is copied into files/ under a new record ID such as
  ART_100034__, and its metadata is written to metadata/.

    uv run python3 scripts/merge_full_dataset.py full-dataset
    uv run python3 scripts/add_journal_info.py
    uv run python3 scripts/build_manifest.py
"""

import json
import shutil
import sys
from pathlib import Path

from orcha_eval_dataset.manifest import load_manifest, sha256

ROOT = Path(__file__).resolve().parent.parent

PREFIXES = {
    "Articles": "ART",
    "Book": "BOK",
    "Book_chapter": "BKC",
    "Conference_papers": "CFP",
    "Experiment_note": "EXN",
    "Poster": "PST",
    "Preprint": "PRP",
    "Reports": "RPT",
    "Slides": "SLD",
    "Thesis": "THS",
}


def write_metadata(record_id: str, metadata: dict, file_path: str) -> None:
    metadata["file_paths"] = [file_path]
    (ROOT / "metadata" / f"{record_id}.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main() -> None:
    source = Path(sys.argv[1])
    records = load_manifest(ROOT / "manifest.json")["records"]
    by_hash = {r["document"]["sha256"]: rid for rid, r in records.items()}
    next_id = {prefix: 100000 for prefix in PREFIXES.values()}
    for rid in records:
        next_id[rid[:3]] = max(next_id[rid[:3]], int(rid[4:10]) + 1)

    for meta_path in sorted((source / "Metadata").glob("*.json")):
        metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        record_id = meta_path.stem
        if record_id not in records:
            # file_paths is files/<category>/<name>; the folder is Files/.
            document = source / "Files" / metadata["file_paths"][0][len("files/") :]
            if not document.exists():
                print(f"Skipping {meta_path.name}: {document} not found")
                continue
            record_id = by_hash.get(sha256(document))
            if record_id is None:  # a new document
                category = document.parent.name
                prefix = PREFIXES[category]
                record_id = f"{prefix}_{next_id[prefix]}__"
                next_id[prefix] += 1
                file_path = f"files/{category}/{record_id}{document.name}"
                shutil.copy2(document, ROOT / file_path)
                write_metadata(record_id, metadata, file_path)
                print(f"Added {record_id} from {document.name}")
                continue
        write_metadata(record_id, metadata, records[record_id]["document"]["path"])


if __name__ == "__main__":
    main()
