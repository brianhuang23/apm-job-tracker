"""Check whether saved job links are still live.

Every link ends as OPEN, CLOSED or UNSURE. OPEN and CLOSED each need positive evidence;
anything blocked, blank or contradictory is UNSURE. Bot checks are never worked around.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from http.client import HTTPException
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from .fetch import BLOCK_MARKERS, DEFAULT_HEADERS, HttpClient, trusted_ssl_context, decompress

OPEN, CLOSED, UNSURE = "OPEN", "CLOSED", "UNSURE"
LOOKS_CLOSED = "looks closed, waiting for a second check"
# A role the scraper read on the company's own board this recently is live, even if its page blocks us.
SIGHTING_HOURS = 24
# Simplify usually drops a role once it closes, so a role missing from it this long is worth opening by hand.
DROPPED_HOURS = 36
FIELDS = ["url", "company", "title", "result", "evidence", "checked_at", "last_open"]
CLOSED_PHRASES = (
    "job not found", "page not found", "sorry, not found", "position not found",
    "no longer accepting applications", "not currently accepting applications",
    "no longer available", "no longer open", "no longer active", "no longer posted",
    "position has been filled", "job has expired", "posting has expired",
    "job has been closed", "position is closed", "job posting is closed",
    "page you are looking for doesn't exist", "page you requested could not be found",
    "job may have been taken down", "applications are closed",
)
STOP_WORDS = {"the", "and", "for", "with", "intern", "internship", "summer", "2027", "2028", "us", "usa"}


class _Page(HTMLParser):
    """Visible text plus the labels of links and buttons."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.text: list[str] = []
        self.controls: list[str] = []
        self._skip = 0
        self._control: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "template"}:
            self._skip += 1
        elif tag in {"a", "button"}:
            self._control = []
        elif tag == "input" and dict(attrs).get("type") == "submit":
            self.controls.append(dict(attrs).get("value") or "")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "template"}:
            self._skip = max(0, self._skip - 1)
        elif tag in {"a", "button"} and self._control is not None:
            self.controls.append(" ".join(self._control))
            self._control = None

    def handle_data(self, data):
        if self._skip or not data.strip():
            return
        self.text.append(data.strip())
        if self._control is not None:
            self._control.append(data.strip())


def _words(value: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", value.casefold()) if len(w) > 1 and w not in STOP_WORDS}


def judge_page(html: str, title: str) -> tuple[str, str]:
    """Decide from a rendered page. Pure function, so it is easy to test."""
    page = _Page()
    page.feed(html)
    text = re.sub(r"\s+", " ", " ".join(page.text)).casefold().replace("\u2019", "'")
    # Look at what a person would see: normal pages carry these phrases inside scripts.
    if "<title>just a moment" in html[:200_000].casefold() or any(m in text for m in BLOCK_MARKERS):
        return UNSURE, "site showed a bot check"
    if len(text) < 200 and not any(p in text for p in CLOSED_PHRASES):
        return UNSURE, "page was blank or did not finish loading"
    # Saved titles often add notes in brackets that the page does not repeat.
    wanted = _words(re.sub(r"\([^)]*\)", " ", title)) or _words(title)
    found = bool(wanted) and len(wanted & _words(text)) / len(wanted) >= 0.75
    apply = any(re.match(r"\s*(easy )?apply\b", c.casefold()) for c in page.controls)
    phrase = next((p for p in CLOSED_PHRASES if p in text), "")
    if phrase and not (found and apply):
        return CLOSED, f'page says "{phrase}"'
    if phrase:
        return UNSURE, f'role and apply button shown, but page also says "{phrase}"'
    if found and apply:
        return OPEN, "role title and apply button on the page"
    if found:
        return UNSURE, "role title shown but no apply button found"
    return UNSURE, "role title not on the page; it may redirect to a job list"


def api_url(url: str) -> str:
    """The job board's own public record for one posting, where it has one."""
    parts = urlsplit(url)
    host, path = (parts.hostname or "").casefold(), [p for p in parts.path.split("/") if p]
    if host.endswith("greenhouse.io") and "jobs" in path:
        at = path.index("jobs")
        if at and len(path) > at + 1 and path[at + 1].isdigit():
            return f"https://boards-api.greenhouse.io/v1/boards/{path[at - 1]}/jobs/{path[at + 1]}"
    if host == "jobs.lever.co" and len(path) >= 2:
        return f"https://api.lever.co/v0/postings/{path[0]}/{path[1]}"
    if host == "ats.rippling.com" and "jobs" in path:
        at = path.index("jobs")
        if at and len(path) > at + 1:
            return f"https://api.rippling.com/platform/api/ats/v1/board/{path[at - 1]}/jobs/{path[at + 1]}"
    if host.endswith(".myworkdayjobs.com"):
        if path and re.fullmatch(r"[a-z]{2}-[A-Z]{2}", path[0]):
            path = path[1:]
        if len(path) >= 3 and path[1] in {"job", "details"}:
            return f"https://{host}/wday/cxs/{host.split('.')[0]}/{path[0]}/job/{'/'.join(path[2:])}"
    return ""


class LinkChecker:
    def __init__(self, timeout: int = 25) -> None:
        self.timeout = timeout
        self.client = HttpClient(timeout, attempts=1, host_interval_seconds=1.0)
        self.context = trusted_ssl_context()
        self.browser = next((p for p in (
            os.getenv("BROWSER_EXECUTABLE", ""), shutil.which("google-chrome") or "",
            shutil.which("chromium") or "", shutil.which("chromium-browser") or "",
        ) if p), "")

    def status(self, url: str) -> tuple[int, str]:
        self.client._pace(url)
        try:
            with urlopen(Request(url, headers=DEFAULT_HEADERS), timeout=self.timeout, context=self.context) as r:
                return r.status, decompress(r.read(3_000_000)).decode("utf-8", "replace")
        except HTTPError as error:
            return error.code, ""
        except (TimeoutError, URLError, OSError, HTTPException):
            return 0, ""

    def render(self, url: str) -> str:
        if not self.browser:
            return ""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            try:
                return subprocess.run(
                    [self.browser, "--headless=new", "--disable-gpu", "--disable-dev-shm-usage",
                     "--no-sandbox", f"--user-data-dir={profile}", "--virtual-time-budget=15000",
                     "--dump-dom", url],
                    capture_output=True, text=True, errors="replace", timeout=self.timeout + 20, check=False,
                ).stdout
            except (OSError, subprocess.TimeoutExpired):
                return ""

    def check(self, url: str, title: str) -> tuple[str, str]:
        record = api_url(url)
        if record:
            code, body = self.status(record)
            if code in {404, 410}:
                return CLOSED, f"job board's own record is gone ({code})"
            if code == 200:
                try:
                    data = json.loads(body)
                except json.JSONDecodeError:
                    data = {}
                info = data.get("jobPostingInfo", data) if isinstance(data, dict) else {}
                if info.get("canApply") is False:
                    return CLOSED, "job board says it cannot be applied to"
                if info.get("title") or info.get("text") or (info.get("uuid") and info.get("name")):
                    return OPEN, "job board's own record is live"
        if not self.client.allowed_by_robots(url):
            return UNSURE, "site asks automated tools not to open this page"
        code, _ = self.status(url)
        if code in {404, 410}:
            return CLOSED, f"page returns {code}"
        html = self.render(url)
        if not html:
            return UNSURE, f"could not load the page (HTTP {code or 'no answer'})"
        return judge_page(html, title)


def load_links(watch: Path, matches: Path, previous: Path) -> tuple[list[dict], dict[str, dict]]:
    """Saved links first, then the scraper's own finds."""
    def read(path: Path) -> list[dict]:
        if not path.is_file():
            return []
        with path.open(encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))

    before = {row["url"]: row for row in read(previous)}
    links: dict[str, dict] = {}
    for row in read(watch):
        links.setdefault(row["url"], {"url": row["url"], "company": row["company"],
                                      "title": row["title"], "expect": row.get("expect", "")})
    for row in read(matches):
        url = row.get("posting_url", "")
        if url.startswith("https://"):
            links.setdefault(url, {"url": url, "company": row["company"], "title": row["title"], "expect": ""})
    # Oldest checks first, so a run that hits its time limit still rotates through all links.
    ordered = sorted(links.values(), key=lambda r: (not r["expect"], before.get(r["url"], {}).get("checked_at", "")))
    return ordered, before


def confirm_closed(result: str, evidence: str, before: dict, now: datetime) -> tuple[str, str]:
    """A live job page can fail to load once, so a recently open role needs two closed checks in a row."""
    if result != CLOSED or not before.get("last_open") or before.get("result") == CLOSED:
        return result, evidence
    if before.get("evidence", "").startswith(LOOKS_CLOSED):
        return result, evidence
    if now - datetime.fromisoformat(before["last_open"]) > timedelta(days=7):
        return result, evidence
    return UNSURE, f"{LOOKS_CLOSED}: {evidence}"


def board_sightings(matches: Path, now: datetime) -> dict[str, str]:
    """Links the scraper just read on a company's own board. Simplify is a list, not a company board."""
    if not matches.is_file():
        return {}
    seen: dict[str, str] = {}
    with matches.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("status") != "open" or not row.get("source") or row["source"].startswith("Simplify"):
                continue
            try:
                last = datetime.fromisoformat(row.get("last_seen", ""))
            except ValueError:
                continue
            if last.tzinfo and now - last <= timedelta(hours=SIGHTING_HOURS):
                seen[row["posting_url"]] = row["last_seen"]
    return seen


def apply_sighting(result: str, evidence: str, last_seen: str) -> tuple[str, str]:
    """Settle a blocked page with the scraper's own reading. Never overrides a sign that the role closed."""
    if result != UNSURE or not last_seen or evidence.startswith(LOOKS_CLOSED) or "page also says" in evidence:
        return result, evidence
    return OPEN, f"listed on the company's own board, read {last_seen[:16]} UTC ({evidence})"


def keep_closed_sign(result: str, evidence: str, before: dict) -> tuple[str, str]:
    """A blocked page says nothing, so it must not erase an earlier sign that the role closed."""
    if result == UNSURE and before.get("evidence", "").startswith(LOOKS_CLOSED) \
            and not evidence.startswith(LOOKS_CLOSED) and "role and apply button shown" not in evidence:
        return UNSURE, before["evidence"]
    return result, evidence


def job_key(url: str) -> str:
    """One job can have links on two sites; a long job number in the path ties them together."""
    path = url.split("?")[0].split("#")[0].rstrip("/")
    numbers = re.findall(r"(?<!\d)\d{8,}(?!\d)", path)
    return numbers[-1] if numbers else path


def dropped_listings(matches: Path, now: datetime) -> dict[str, str]:
    """Jobs Simplify has stopped listing (see job_key), with the day it last did. Empty if Simplify itself was not read lately."""
    if not matches.is_file():
        return {}
    last: dict[str, datetime] = {}
    with matches.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            try:
                seen = datetime.fromisoformat(row.get("last_seen", ""))
            except ValueError:
                continue
            if row.get("source", "").startswith("Simplify") and seen.tzinfo:
                url = job_key(row["posting_url"])
                last[url] = max(seen, last.get(url, seen))
    limit = timedelta(hours=DROPPED_HOURS)
    if not last or now - max(last.values()) > limit:
        return {}
    return {url: f"{seen:%Y-%m-%d}" for url, seen in last.items() if now - seen > limit}


def run(watch: Path, matches: Path, out: Path, minutes: float, workers: int = 4, checker=None) -> dict:
    checker = checker or LinkChecker()
    links, before = load_links(watch, matches, out / "link_status.csv")
    sightings = board_sightings(matches, datetime.now(timezone.utc))
    dropped = dropped_listings(matches, datetime.now(timezone.utc))
    stop_at = time.monotonic() + minutes * 60

    def one(link: dict) -> dict | None:
        if time.monotonic() > stop_at:
            return before.get(link["url"])
        try:
            result, evidence = checker.check(link["url"], link["title"])
        except Exception as error:  # One odd page must not lose the whole run.
            result, evidence = UNSURE, f"check failed: {type(error).__name__}"
        checked = datetime.now(timezone.utc)
        result, evidence = confirm_closed(result, evidence, before.get(link["url"], {}), checked)
        result, evidence = keep_closed_sign(result, evidence, before.get(link["url"], {}))
        result, evidence = apply_sighting(result, evidence, sightings.get(link["url"], ""))
        gone = dropped.get(job_key(link["url"]))
        if result == UNSURE and gone and "Simplify stopped listing it" not in evidence:
            evidence += f"; Simplify stopped listing it after {gone}"
        now = checked.isoformat(timespec="seconds")
        return {"url": link["url"], "company": link["company"], "title": link["title"], "result": result,
                "evidence": evidence, "checked_at": now,
                "last_open": now if result == OPEN else before.get(link["url"], {}).get("last_open", "")}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = [row for row in pool.map(one, links) if row]
    by_url = {row["url"]: row for row in rows}
    # Links a person confirmed dead. Calling any of them open means the method is broken.
    wrong = [r["url"] for r in links if r["expect"] == CLOSED and by_url.get(r["url"], {}).get("result") == OPEN]
    summary = {
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "trusted": not wrong and any(r["result"] == OPEN for r in rows),
        "known_dead_links_called_open": wrong,
        "links": len(links), "not_reached": len(links) - len(rows),
        **{name.lower(): sum(r["result"] == name for r in rows) for name in (OPEN, CLOSED, UNSURE)},
    }
    out.mkdir(parents=True, exist_ok=True)
    with (out / "link_status.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, FIELDS)
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: (r["company"].casefold(), r["title"], r["url"])))
    (out / "link_check_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", type=Path, default=Path("config/watch_links.csv"))
    parser.add_argument("--matches", type=Path, default=Path("results/job_matches.csv"))
    parser.add_argument("--out", type=Path, default=Path("results"))
    parser.add_argument("--minutes", type=float, default=30)
    args = parser.parse_args()
    print(json.dumps(run(args.watch, args.matches, args.out, args.minutes), indent=2))


if __name__ == "__main__":
    main()
