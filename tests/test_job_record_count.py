import json
import unittest

from apm_notifier.config import Source
from apm_notifier.extract import job_record_urls

SOURCE = Source("acme", "Acme", ("https://acme.com/jobs",), "")


class JobRecordCount(unittest.TestCase):
    def test_counts_postings_of_any_title_but_not_menu_links(self) -> None:
        page = """<html><a href="/about">About us</a><a href="/jobs/123456/welder">Welder</a>
        <a href="/jobs/123457/nurse">Night Nurse</a></html>"""
        self.assertEqual(len(job_record_urls(page, "text/html", SOURCE, "https://acme.com/jobs")), 2)

    def test_unreadable_page_counts_zero(self) -> None:
        page = "<html><a href='/about'>About us</a><p>Enable JavaScript to continue</p></html>"
        self.assertEqual(job_record_urls(page, "text/html", SOURCE, "https://acme.com/jobs"), set())

    def test_json_board(self) -> None:
        body = json.dumps({"jobs": [{"title": "Night Nurse", "url": "https://acme.com/jobs/99887766"}]})
        self.assertEqual(len(job_record_urls(body, "application/json", SOURCE, "https://acme.com/api")), 1)


if __name__ == "__main__":
    unittest.main()
