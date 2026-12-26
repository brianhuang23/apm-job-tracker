from __future__ import annotations

import csv
import json
from pathlib import Path
import re
import sqlite3

from .filtering import INTERN_MARKER


EXPORT_COLUMNS = (
    "company",
    "title",
    "normalized_title_category",
    "location",
    "remote_status",
    "term_start",
    "term_length",
    "posting_url",
    "apply_url",
    "req_id",
    "posted_date",
    "close_date",
    "source",
    "description_hash",
    "decision",
    "reasons",
    "matched_quotes",
    "priority_location",
    "company_priority",
    "first_seen",
    "last_seen",
    "status",
)


def _record(row: sqlite3.Row, include_description: bool) -> dict[str, object]:
    record: dict[str, object] = {column: row[column] for column in EXPORT_COLUMNS}
    record["reasons"] = json.loads(row["reasons"] or "[]")
    record["matched_quotes"] = json.loads(row["matched_quotes"] or "[]")
    record["priority_location"] = bool(row["priority_location"])
    if include_description:
        record["description_text"] = row["description_text"]
    return record


def export_matches(rows: tuple[sqlite3.Row, ...], directory: Path, stem: str = "job_matches") -> tuple[Path, Path]:
    """Write the open ACCEPT/REVIEW postings to CSV (one line per posting) and JSON (with descriptions)."""
    directory.mkdir(parents=True, exist_ok=True)
    csv_path = directory / f"{stem}.csv"
    json_path = directory / f"{stem}.json"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=EXPORT_COLUMNS)
        writer.writeheader()
        for row in rows:
            record = _record(row, include_description=False)
            record["reasons"] = " | ".join(record["reasons"])  # type: ignore[arg-type]
            record["matched_quotes"] = " | ".join(record["matched_quotes"])  # type: ignore[arg-type]
            writer.writerow(record)
    json_path.write_text(
        json.dumps([_record(row, include_description=True) for row in rows], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return csv_path, json_path


HEALTH_COLUMNS = (
    "source_id",
    "source_name",
    "last_checked_at",
    "last_success_at",
    "consecutive_failures",
    "consecutive_empty_runs",
    "last_raw_count",
    "last_accept_review_count",
    "last_error",
)


def export_health(rows: tuple[sqlite3.Row, ...], directory: Path, stem: str = "source_health") -> Path:
    """Write one line per source, so a broken scraper is not mistaken for a company with no openings."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{stem}.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEALTH_COLUMNS)
        writer.writeheader()
        for row in sorted(rows, key=lambda item: str(item["source_name"]).casefold()):
            record = {column: row[column] for column in HEALTH_COLUMNS}
            record["last_error"] = " ".join(str(record["last_error"] or "").split())[:300]
            writer.writerow(record)
    return path


def export_unread(rows: list[tuple[str, str, str, str]], directory: Path, stem: str = "not_read") -> Path:
    """Write every listing whose description could not be read this run, so none is skipped silently."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{stem}.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("source", "company", "title", "url"))
        writer.writerows(sorted(rows))
    return path


REJECT_COLUMNS = ("company", "title", "location", "reasons", "evidence", "posting_url", "first_seen", "last_seen", "status")
REJECT_TITLE = re.compile(r"\b(?:product|program|apm|pm|tpm|strategy)\b", re.IGNORECASE)


def export_rejects(rows: tuple[sqlite3.Row, ...], directory: Path, stem: str = "rejected_interns") -> Path:
    """Write rejected product and program internships with the reason, so a wrong rejection can be spotted."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{stem}.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=REJECT_COLUMNS)
        writer.writeheader()
        for row in rows:
            if not (INTERN_MARKER.search(row["title"]) and REJECT_TITLE.search(row["title"])):
                continue
            record = {column: row[column] for column in REJECT_COLUMNS if column != "evidence"}
            record["evidence"] = " | ".join(json.loads(row["matched_quotes"] or "[]"))[:400]
            record["reasons"] = " | ".join(json.loads(row["reasons"] or "[]"))
            writer.writerow(record)
    return path
