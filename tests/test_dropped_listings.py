import csv
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from apm_notifier.linkcheck import LOOKS_CLOSED, UNSURE, OPEN, dropped_listings, job_key, keep_closed_sign, run

NOW = datetime.now(timezone.utc)
FIELDS = ["company", "title", "posting_url", "source", "last_seen", "status"]


def write_matches(folder: str, rows: list[tuple[str, str, float]]) -> Path:
    path = Path(folder) / "matches.csv"
    with path.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(FIELDS)
        for url, source, hours in rows:
            writer.writerow(["Co", "PM Intern", url, source, (NOW - timedelta(hours=hours)).isoformat(), "open"])
    return path


class DroppedListings(unittest.TestCase):
    def test_only_simplify_roles_that_disappeared(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write_matches(folder, [("https://a/1", "Simplify Summer", 1), ("https://a/2", "Simplify Summer", 72),
                                          ("https://a/3", "Acme", 72)])
            self.assertEqual(list(dropped_listings(path, NOW)), ["https://a/2"])

    def test_silent_if_simplify_was_not_read(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write_matches(folder, [("https://a/1", "Simplify Summer", 60), ("https://a/2", "Simplify Summer", 90)])
            self.assertEqual(dropped_listings(path, NOW), {})

    def test_run_writes_the_hint_on_unsure_links_only(self):
        class Checker:
            def check(self, url, title):
                return (OPEN, "apply button") if url.endswith("2") else (UNSURE, "site showed a bot check")

        with tempfile.TemporaryDirectory() as folder:
            path = write_matches(folder, [("https://a/1", "Simplify Summer", 1), ("https://a/2", "Simplify Summer", 72),
                                          ("https://a/3", "Simplify Summer", 72)])
            run(Path(folder) / "none.csv", path, Path(folder), 1, checker=Checker())
            with (Path(folder) / "link_status.csv").open() as handle:
                rows = {r["url"][-1]: r["evidence"] for r in csv.DictReader(handle)}
            self.assertEqual(["Simplify stopped" in rows[key] for key in "123"], [False, False, True])

    def test_same_job_on_two_sites(self):
        self.assertEqual(job_key("https://qualcomm.eightfold.ai/careers/job/446720741706"),
                         job_key("https://careers.qualcomm.com/careers/job/446720741706?hl=en"))
        self.assertNotEqual(job_key("https://a.com/jobs/12"), job_key("https://b.com/jobs/12"))

    def test_blocked_page_keeps_an_earlier_closed_sign(self):
        before = {"evidence": f"{LOOKS_CLOSED}: page is gone"}
        self.assertEqual(keep_closed_sign(UNSURE, "site showed a bot check", before), (UNSURE, before["evidence"]))
        self.assertEqual(keep_closed_sign(OPEN, "apply button", before), (OPEN, "apply button"))


if __name__ == "__main__":
    unittest.main()
