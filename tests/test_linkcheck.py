import csv
from pathlib import Path
import tempfile
import unittest

from apm_notifier.linkcheck import CLOSED, OPEN, UNSURE, api_url, judge_page, run

FILL = "<p>" + "About the team and the work you will do here. " * 10 + "</p>"
TITLE = "Product Management Intern (Payments)"


class JudgePage(unittest.TestCase):
    def test_live_posting(self):
        html = f"<h1>Product Management Intern, Payments</h1>{FILL}<a href='#'>Apply Now</a>"
        self.assertEqual(judge_page(html, TITLE)[0], OPEN)

    def test_dead_posting(self):
        self.assertEqual(judge_page("<h2>Job not found.</h2><a>Search again</a>", TITLE)[0], CLOSED)

    def test_title_with_closed_notice_and_no_apply(self):
        html = f"<h1>{TITLE}</h1>{FILL}<p>No longer accepting applications</p>"
        self.assertEqual(judge_page(html, TITLE)[0], CLOSED)

    def test_contradiction_is_unsure(self):
        html = f"<h1>{TITLE}</h1>{FILL}<button>Apply</button><p>Remove a role that is no longer available.</p>"
        self.assertEqual(judge_page(html, TITLE)[0], UNSURE)

    def test_redirect_to_job_list_is_not_open(self):
        html = f"<h1>All jobs</h1>{FILL}<a>Apply</a>"
        self.assertEqual(judge_page(html, TITLE)[0], UNSURE)

    def test_blank_and_blocked_pages_are_unsure(self):
        self.assertEqual(judge_page("<div></div>", TITLE)[0], UNSURE)
        self.assertEqual(judge_page("<title>Just a moment...</title>", TITLE)[0], UNSURE)

    def test_hidden_script_text_is_ignored(self):
        html = f"<h1>{TITLE}</h1>{FILL}<a>Apply</a><script>var x='page not found'</script>"
        self.assertEqual(judge_page(html, TITLE)[0], OPEN)


    def test_block_phrase_inside_script_is_not_a_bot_check(self):
        html = f"<h1>{TITLE}</h1>{FILL}<a>Apply</a><script>msg='Access Denied'</script>"
        self.assertEqual(judge_page(html, TITLE)[0], OPEN)
        self.assertEqual(judge_page(f"<h1>Access Denied</h1>{FILL}", TITLE)[0], UNSURE)

    def test_bracketed_notes_in_saved_title(self):
        html = f"<h1>Strategy and Product Internship, May-August</h1>{FILL}<a>Apply</a>"
        self.assertEqual(judge_page(html, "Strategy and Product Internship (NYC, May-Aug)")[0], OPEN)


class ApiUrl(unittest.TestCase):
    def test_known_boards(self):
        self.assertEqual(api_url("https://job-boards.greenhouse.io/appian/jobs/8041243"),
                         "https://boards-api.greenhouse.io/v1/boards/appian/jobs/8041243")
        self.assertEqual(api_url("https://x.wd5.myworkdayjobs.com/en-US/Site/job/City/Role_R1"),
                         "https://x.wd5.myworkdayjobs.com/wday/cxs/x/Site/job/City/Role_R1")
        self.assertEqual(api_url("https://example.com/jobs/1"), "")


class Run(unittest.TestCase):
    def _run(self, answers):
        class Fake:
            def check(self, url, title):
                return answers[url], "test"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "w.csv").write_text("company,title,url,expect\nA,Dead,https://a/1,CLOSED\nB,Live,https://b/1,\n")
            summary = run(root / "w.csv", root / "none.csv", root, 1, checker=Fake())
            with (root / "link_status.csv").open() as handle:
                return summary, {r["url"]: r for r in csv.DictReader(handle)}

    def test_trusted_run(self):
        summary, rows = self._run({"https://a/1": CLOSED, "https://b/1": OPEN})
        self.assertTrue(summary["trusted"])
        self.assertTrue(rows["https://b/1"]["last_open"])

    def test_known_dead_link_called_open_breaks_trust(self):
        summary, _ = self._run({"https://a/1": OPEN, "https://b/1": OPEN})
        self.assertFalse(summary["trusted"])


if __name__ == "__main__":
    unittest.main()
